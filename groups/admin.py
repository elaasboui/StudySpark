from django.contrib import admin
from .models import (
    Group,
    GroupMembership,
    GroupThread,
    GroupPost,
    GroupFeedPost,
    GroupFeedReaction,
    GroupFeedComment,
    GroupDocument,
)


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'level', 'subject', 'created_at')
    list_filter = ('level', 'subject',)
    search_fields = ('name', 'description', 'owner__username', 'tags')


@admin.register(GroupMembership)
class GroupMembershipAdmin(admin.ModelAdmin):
    list_display = ('user', 'group', 'role', 'is_responsible', 'joined_at')
    list_filter = ('role', 'is_responsible', 'group')
    search_fields = ('user__username', 'user__email', 'group__name')




@admin.register(GroupThread)
class GroupThreadAdmin(admin.ModelAdmin):
    list_display = ('title', 'group', 'author', 'created_at')
    list_filter = ('group',)
    search_fields = ('title', 'author__username', 'group__name')


@admin.register(GroupPost)
class GroupPostAdmin(admin.ModelAdmin):
    list_display = ('thread', 'author', 'created_at')
    list_filter = ('thread__group',)
    search_fields = ('thread__title', 'author__username', 'thread__group__name', 'body')


@admin.register(GroupFeedPost)
class GroupFeedPostAdmin(admin.ModelAdmin):
    list_display = ('group', 'author', 'created_at')
    list_filter = ('group',)
    search_fields = ('group__name', 'author__username', 'content')


@admin.register(GroupFeedReaction)
class GroupFeedReactionAdmin(admin.ModelAdmin):
    list_display = ('post', 'user', 'value', 'created_at')
    list_filter = ('value', 'post__group')
    search_fields = ('post__group__name', 'user__username')


@admin.register(GroupFeedComment)
class GroupFeedCommentAdmin(admin.ModelAdmin):
    list_display = ('post', 'user', 'created_at')
    list_filter = ('post__group',)
    search_fields = ('post__group__name', 'user__username', 'body')


@admin.register(GroupDocument)
class GroupDocumentAdmin(admin.ModelAdmin):
    list_display = ('group', 'uploader', 'created_at', 'file')
    list_filter = ('group',)
    search_fields = ('group__name', 'uploader__username', 'description', 'file')
