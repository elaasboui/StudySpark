from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from .models import Group, GroupMembership, GroupFeedPost, GroupFeedComment, GroupFeedReaction, GroupThread, GroupPost


class GroupBaseConsumer(AsyncJsonWebsocketConsumer):
    group_id: int
    group_name: str

    async def connect(self):
        self.group_id = int(self.scope['url_route']['kwargs']['pk'])
        self.group_name = f"group_{self.group_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def broadcast(self, event):
        await self.send_json(event['payload'])

    @database_sync_to_async
    def is_member(self, user):
        if isinstance(user, AnonymousUser):
            return False
        try:
            group = Group.objects.get(pk=self.group_id)
        except Group.DoesNotExist:
            return False
        return GroupMembership.objects.filter(group=group, user=user).exists()


class GroupFeedConsumer(GroupBaseConsumer):
    async def receive_json(self, content, **kwargs):
        action = content.get('action')
        user = self.scope['user']
        # Read-only for non-members
        if action in {'create_post', 'comment', 'react'} and not await self.is_member(user):
            await self.send_json({'error': 'membership_required'})
            return

        if action == 'create_post':
            text = (content.get('content') or '').strip()
            if not text:
                await self.send_json({'error': 'empty_content'})
                return
            post_id = await self._create_post(user, text)
            await self.channel_layer.group_send(self.group_name, {
                'type': 'broadcast',
                'payload': {'type': 'post.created', 'id': post_id, 'content': text, 'author': str(user)}
            })
        elif action == 'comment':
            body = (content.get('body') or '').strip()
            pid = content.get('post_id')
            if not body or not pid:
                await self.send_json({'error': 'invalid_comment'})
                return
            cid = await self._create_comment(user, pid, body)
            await self.channel_layer.group_send(self.group_name, {
                'type': 'broadcast',
                'payload': {'type': 'comment.created', 'id': cid, 'post_id': pid, 'body': body, 'author': str(user)}
            })
        elif action == 'react':
            pid = content.get('post_id')
            value = content.get('value')
            if value not in (GroupFeedReaction.LIKE, GroupFeedReaction.DISLIKE) or not pid:
                await self.send_json({'error': 'invalid_reaction'})
                return
            await self._react(user, pid, value)
            like_count, dislike_count = await self._get_counts(pid)
            await self.channel_layer.group_send(self.group_name, {
                'type': 'broadcast',
                'payload': {'type': 'reaction.updated', 'post_id': pid, 'like_count': like_count, 'dislike_count': dislike_count}
            })

    @database_sync_to_async
    def _create_post(self, user, content):
        post = GroupFeedPost.objects.create(group_id=self.group_id, author=user, content=content)
        return post.id

    @database_sync_to_async
    def _create_comment(self, user, post_id, body):
        comment = GroupFeedComment.objects.create(post_id=post_id, user=user, body=body)
        return comment.id

    @database_sync_to_async
    def _react(self, user, post_id, value):
        GroupFeedReaction.objects.update_or_create(post_id=post_id, user=user, defaults={'value': value})

    @database_sync_to_async
    def _get_counts(self, post_id):
        like_count = GroupFeedReaction.objects.filter(post_id=post_id, value=GroupFeedReaction.LIKE).count()
        dislike_count = GroupFeedReaction.objects.filter(post_id=post_id, value=GroupFeedReaction.DISLIKE).count()
        return like_count, dislike_count


class GroupForumConsumer(GroupBaseConsumer):
    async def receive_json(self, content, **kwargs):
        action = content.get('action')
        user = self.scope['user']
        if action in {'thread', 'reply'} and not await self.is_member(user):
            await self.send_json({'error': 'membership_required'})
            return
        if action == 'thread':
            title = (content.get('title') or '').strip()
            if not title:
                await self.send_json({'error': 'empty_title'})
                return
            tid = await self._create_thread(user, title)
            await self.channel_layer.group_send(self.group_name, {
                'type': 'broadcast',
                'payload': {'type': 'thread.created', 'id': tid, 'title': title, 'author': str(user)}
            })
        elif action == 'reply':
            body = (content.get('body') or '').strip()
            thread_id = content.get('thread_id')
            if not body or not thread_id:
                await self.send_json({'error': 'invalid_reply'})
                return
            pid = await self._create_reply(user, thread_id, body)
            await self.channel_layer.group_send(self.group_name, {
                'type': 'broadcast',
                'payload': {'type': 'post.created', 'id': pid, 'thread_id': thread_id, 'body': body, 'author': str(user)}
            })

    @database_sync_to_async
    def _create_thread(self, user, title):
        t = GroupThread.objects.create(group_id=self.group_id, author=user, title=title)
        return t.id

    @database_sync_to_async
    def _create_reply(self, user, thread_id, body):
        p = GroupPost.objects.create(thread_id=thread_id, author=user, body=body)
        return p.id
