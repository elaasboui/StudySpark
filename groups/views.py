from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.contrib import messages
from django.db import IntegrityError
from django.http import JsonResponse
from django.conf import settings
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from .models import Group, GroupMembership, GroupThread, GroupPost, GroupFeedPost, GroupFeedReaction, GroupDocument
from .forms import (
    GroupForm,
    GroupMembershipForm,
    GroupThreadForm,
    GroupPostForm,
    GroupFeedPostForm,
    GroupFeedCommentForm,
    GroupDocumentForm,
)
from .permissions import require_group_member, require_owner_or_teacher, is_member, is_owner_or_teacher
from .services import gemini_suggest, check_bad_words


def group_list(request):
    from django.db.models import Q
    groups = Group.objects.all()
    level = request.GET.get('level') or ''
    subject = request.GET.get('subject') or ''
    q = (request.GET.get('q') or '').strip()
    if level:
        if level == 'unclassified':
            groups = groups.filter(Q(level='') | Q(level__isnull=True))
        else:
            groups = groups.filter(level=level)
    if subject:
        if subject == 'unclassified':
            groups = groups.filter(Q(subject='') | Q(subject__isnull=True))
        else:
            groups = groups.filter(subject=subject)
    if q:
        groups = groups.filter(
            Q(name__icontains=q) | Q(description__icontains=q) | Q(tags__icontains=q)
        )
    
    # Get counts for stats display
    from django.db.models import Count
    subject_counts = Group.objects.exclude(subject='').exclude(subject__isnull=True).aggregate(
        count=Count('subject', distinct=True)
    )
    level_counts = Group.objects.exclude(level='').exclude(level__isnull=True).aggregate(
        count=Count('level', distinct=True)
    )
    
    return render(request, 'groups/list.html', {
        'groups': groups,
        'filter': {'level': level, 'subject': subject, 'q': q},
        'subject_count': subject_counts['count'],
        'level_count': level_counts['count'],
    })


def group_detail(request, pk):
    group = get_object_or_404(Group, pk=pk)
    # Fetch related counts for tabs
    member_count = GroupMembership.objects.filter(group=group).count()
    doc_count = group.documents.count()
    thread_count = GroupThread.objects.filter(group=group).count()
    feed_count = GroupFeedPost.objects.filter(group=group).count()
    tags_list = [t.strip() for t in (group.tags or '').split(',') if t.strip()]
    context = {
        'group': group,
        'member_count': member_count,
        'doc_count': doc_count,
        'thread_count': thread_count,
        'feed_count': feed_count,
        'is_member': is_member(request.user, group),
        'is_owner_or_teacher': is_owner_or_teacher(request.user, group),
        'tags_list': tags_list,
    }
    return render(request, 'groups/detail.html', context)


@login_required
def group_create(request):
    if request.method == 'POST':
        form = GroupForm(request.POST, request.FILES)
        if form.is_valid():
            group = form.save(commit=False)
            group.owner = request.user
            group.save()
            # Add owner as responsible teacher member
            try:
                GroupMembership.objects.create(user=request.user, group=group, role=GroupMembership.ROLE_ENSEIGNANT, is_responsible=True)
            except IntegrityError:
                # If constraint violated (shouldn't happen on new group), ignore
                pass
            messages.success(request, 'Groupe cr\u00e9\u00e9 avec succ\u00e8s.')
            return redirect(reverse('groups:detail', args=[group.pk]))
    else:
        form = GroupForm()
    return render(request, 'groups/form.html', {'form': form, 'action': 'Cr\u00e9er'})


@login_required
def ai_suggest(request):
    """Return a short AI suggestion for helping users craft content.
    GET parameters:
      - kind: 'group' | 'post' | 'question'
      - field: 'name' | 'description' | 'body' | 'content'
      - topic: free text to guide the AI
    """
    kind = request.GET.get('kind', 'post')
    field = request.GET.get('field', 'body')
    topic = (request.GET.get('topic') or '').strip()
    text = gemini_suggest(kind, field, topic)
    # Log for debugging
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"AI Suggestion - Kind: {kind}, Field: {field}, Topic: {topic}, Result: {text[:100] if text else 'None'}")
    return JsonResponse({'ok': True, 'text': text})


@login_required
def moderate_text(request):
    """AJAX endpoint to moderate a text snippet and return clean/flag details."""
    text = ''
    if request.method == 'POST':
        # Accept form-encoded or JSON
        text = request.POST.get('text', '')
        if not text:
            try:
                import json as _json
                payload = _json.loads(request.body.decode('utf-8') or '{}')
                text = payload.get('text', '')
            except Exception:
                text = ''
    else:
        text = request.GET.get('text', '')
    clean, details = check_bad_words(text)
    return JsonResponse({'ok': True, 'clean': clean, 'details': details})


@login_required
def group_update(request, pk):
    group = get_object_or_404(Group, pk=pk, owner=request.user)
    if request.method == 'POST':
        form = GroupForm(request.POST, request.FILES, instance=group)
        if form.is_valid():
            form.save()
            messages.success(request, 'Groupe mis \u00e0 jour.')
            return redirect(reverse('groups:detail', args=[group.pk]))
    else:
        form = GroupForm(instance=group)
    return render(request, 'groups/form.html', {'form': form, 'action': 'Modifier'})


@login_required
def group_delete(request, pk):
    group = get_object_or_404(Group, pk=pk, owner=request.user)
    if request.method == 'POST':
        group.delete()
        messages.success(request, 'Groupe supprim\u00e9.')
        return redirect(reverse('groups:list'))
    return render(request, 'groups/confirm_delete.html', {'group': group})


# Members
@login_required
def group_join(request, pk):
    group = get_object_or_404(Group, pk=pk)
    if is_member(request.user, group):
        messages.info(request, "Vous êtes déjà membre de ce groupe.")
        return redirect('groups:detail', pk=group.pk)
    GroupMembership.objects.create(user=request.user, group=group, role=GroupMembership.ROLE_ELEVE)
    messages.success(request, "Vous avez rejoint le groupe.")
    return redirect('groups:detail', pk=group.pk)


@login_required
@require_owner_or_teacher
def members_manage(request, pk):
    group = get_object_or_404(Group, pk=pk)
    memberships = GroupMembership.objects.filter(group=group).select_related('user')
    form = GroupMembershipForm(group=group)
    if request.method == 'POST':
        form = GroupMembershipForm(request.POST, group=group)
        if form.is_valid():
            membership = form.save(commit=False)
            membership.group = group
            try:
                membership.save()
                messages.success(request, "Membre ajouté au groupe.")
                return redirect('groups:members', pk=group.pk)
            except IntegrityError as e:
                messages.error(request, "Contrainte non respectée: un seul enseignant responsable par groupe ou membre déjà présent.")
    return render(request, 'groups/members.html', {'group': group, 'memberships': memberships, 'form': form})


@login_required
@require_owner_or_teacher
def member_remove(request, pk, member_id):
    group = get_object_or_404(Group, pk=pk)
    membership = get_object_or_404(GroupMembership, pk=member_id, group=group)
    if request.method == 'POST':
        membership.delete()
        messages.success(request, "Membre supprimé du groupe.")
        return redirect('groups:members', pk=group.pk)
    return render(request, 'groups/confirm_member_remove.html', {'group': group, 'membership': membership})


## Documents

@login_required
@require_group_member
def documents(request, pk):
    group = get_object_or_404(Group, pk=pk)
    docs = GroupDocument.objects.filter(group=group).select_related('uploader')
    form = GroupDocumentForm()
    if request.method == 'POST':
        form = GroupDocumentForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.group = group
            doc.uploader = request.user
            doc.save()
            messages.success(request, "Document ajouté.")
            return redirect('groups:documents', pk=group.pk)
    return render(request, 'groups/documents.html', {
        'group': group,
        'documents': docs,
        'form': form,
        'is_member': is_member(request.user, group),
        'is_owner_or_teacher': is_owner_or_teacher(request.user, group),
    })


@login_required
@require_group_member
def document_delete(request, pk, doc_id):
    group = get_object_or_404(Group, pk=pk)
    doc = get_object_or_404(GroupDocument, pk=doc_id, group=group)
    if not (is_owner_or_teacher(request.user, group) or doc.uploader == request.user):
        messages.error(request, "Suppression non autorisée.")
        return redirect('groups:documents', pk=group.pk)
    if request.method == 'POST':
        doc.delete()
        messages.success(request, "Document supprimé.")
        return redirect('groups:documents', pk=group.pk)
    return render(request, 'groups/confirm_document_delete.html', {'group': group, 'document': doc})


# Forum
@login_required
@require_group_member
def threads(request, pk):
    group = get_object_or_404(Group, pk=pk)
    threads = GroupThread.objects.filter(group=group).select_related('author')
    form = GroupThreadForm()
    if request.method == 'POST':
        form = GroupThreadForm(request.POST)
        if form.is_valid():
            t = form.save(commit=False)
            t.group = group
            t.author = request.user
            t.save()
            messages.success(request, "Sujet créé.")
            # Broadcast new thread
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(f"group_{group.pk}", {
                'type': 'broadcast',
                'payload': {'type': 'thread.created', 'id': t.pk, 'title': t.title, 'author': request.user.username}
            })
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'ok': True, 'id': t.pk, 'title': t.title, 'author': request.user.username})
            return redirect('groups:threads', pk=group.pk)
    return render(request, 'groups/threads.html', {
        'group': group, 
        'threads': threads, 
        'form': form,
        'is_member': is_member(request.user, group),
        'is_owner_or_teacher': is_owner_or_teacher(request.user, group),
    })


@login_required
@require_group_member
def thread_detail(request, pk, thread_id):
    group = get_object_or_404(Group, pk=pk)
    thread = get_object_or_404(GroupThread, pk=thread_id, group=group)
    posts = thread.posts.select_related('author').all()
    form = GroupPostForm()
    if request.method == 'POST':
        form = GroupPostForm(request.POST)
        if form.is_valid():
            post = form.save(commit=False)
            post.thread = thread
            post.author = request.user
            post.save()
            messages.success(request, "Réponse publiée.")
            # Broadcast new reply
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(f"group_{group.pk}", {
                'type': 'broadcast',
                'payload': {'type': 'post.created', 'id': post.pk, 'thread_id': thread.pk, 'body': post.body, 'author': request.user.username, 'created_at': post.created_at.isoformat()}
            })
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'ok': True, 'id': post.pk, 'body': post.body, 'author': request.user.username, 'created_at': post.created_at.isoformat()})
            return redirect('groups:thread_detail', pk=group.pk, thread_id=thread.pk)
    can_moderate = is_owner_or_teacher(request.user, group)
    return render(request, 'groups/thread_detail.html', {
        'group': group, 
        'thread': thread, 
        'posts': posts, 
        'form': form, 
        'can_moderate': can_moderate,
        'is_member': is_member(request.user, group),
        'is_owner_or_teacher': is_owner_or_teacher(request.user, group),
    })


@login_required
@require_group_member
def post_delete(request, pk, thread_id, post_id):
    group = get_object_or_404(Group, pk=pk)
    thread = get_object_or_404(GroupThread, pk=thread_id, group=group)
    post = get_object_or_404(GroupPost, pk=post_id, thread=thread)
    if not (is_owner_or_teacher(request.user, group) or post.author == request.user):
        messages.error(request, "Suppression non autorisée.")
        return redirect('groups:thread_detail', pk=group.pk, thread_id=thread.pk)
    if request.method == 'POST':
        post.delete()
        messages.success(request, "Message supprimé.")
        return redirect('groups:thread_detail', pk=group.pk, thread_id=thread.pk)
    return render(request, 'groups/confirm_post_delete.html', {'group': group, 'thread': thread, 'post': post})


# ---- FEED ----
@login_required(redirect_field_name=None)
def feed(request, pk):
    group = get_object_or_404(Group, pk=pk)
    posts = (
        GroupFeedPost.objects.filter(group=group)
        .select_related('author')
        .prefetch_related('comments__user', 'reactions')
    )
    post_form = GroupFeedPostForm()
    comment_form = GroupFeedCommentForm()
    # Non-members can view but cannot perform POST actions
    if request.method == 'POST':
        if not is_member(request.user, group):
            messages.error(request, "Vous devez rejoindre le groupe pour publier.")
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'ok': False, 'error': 'membership_required'}, status=403)
            return redirect('groups:feed', pk=group.pk)
        post_form = GroupFeedPostForm(request.POST, request.FILES)
        if post_form.is_valid():
            p = post_form.save(commit=False)
            p.group = group
            p.author = request.user
            p.save()
            messages.success(request, "Publication créée.")
            # Broadcast
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(f"group_{group.pk}", {
                'type': 'broadcast',
                'payload': {'type': 'feed.post.created', 'id': p.pk, 'content': p.content, 'author': request.user.username, 'image': (p.image.url if p.image else None), 'created_at': p.created_at.isoformat()}
            })
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'ok': True, 'id': p.pk, 'content': p.content, 'author': request.user.username, 'image': (p.image.url if p.image else None), 'created_at': p.created_at.isoformat()})
            return redirect('groups:feed', pk=group.pk)
    return render(request, 'groups/feed.html', {
        'group': group,
        'posts': posts,
        'post_form': post_form,
        'comment_form': comment_form,
        'is_member': is_member(request.user, group),
        'is_owner_or_teacher': is_owner_or_teacher(request.user, group),
        # Expose speech settings to template (note: client-side SDK uses subscription key)
        'AZURE_SPEECH_KEY': settings.AZURE_SPEECH_KEY,
        'AZURE_SPEECH_REGION': settings.AZURE_SPEECH_REGION,
    })


@login_required
def feed_comment(request, pk, post_id):
    group = get_object_or_404(Group, pk=pk)
    post = get_object_or_404(GroupFeedPost, pk=post_id, group=group)
    if request.method == 'POST':
        if not is_member(request.user, group):
            messages.error(request, "Vous devez rejoindre le groupe pour commenter.")
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'ok': False, 'error': 'membership_required'}, status=403)
            return redirect('groups:feed', pk=group.pk)
        form = GroupFeedCommentForm(request.POST)
        if form.is_valid():
            c = form.save(commit=False)
            c.post = post
            c.user = request.user
            c.save()
            messages.success(request, "Commentaire ajouté.")
            # Broadcast
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(f"group_{group.pk}", {
                'type': 'broadcast',
                'payload': {'type': 'feed.comment.created', 'id': c.pk, 'post_id': post.pk, 'body': c.body, 'author': request.user.username, 'created_at': c.created_at.isoformat()}
            })
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'ok': True, 'id': c.pk, 'post_id': post.pk, 'body': c.body, 'author': request.user.username, 'created_at': c.created_at.isoformat()})
    return redirect('groups:feed', pk=group.pk)


@login_required
def feed_react(request, pk, post_id, value):
    group = get_object_or_404(Group, pk=pk)
    post = get_object_or_404(GroupFeedPost, pk=post_id, group=group)
    if not is_member(request.user, group):
        messages.error(request, "Vous devez rejoindre le groupe pour réagir.")
        return redirect('groups:feed', pk=group.pk)
    if value not in (GroupFeedReaction.LIKE, GroupFeedReaction.DISLIKE):
        messages.error(request, "Réaction invalide.")
        return redirect('groups:feed', pk=group.pk)
    # set or toggle reaction
    obj, created = GroupFeedReaction.objects.update_or_create(
        post=post, user=request.user,
        defaults={'value': value}
    )
    messages.success(request, "Réaction enregistrée.")
    # Broadcast
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(f"group_{group.pk}", {
        'type': 'broadcast',
        'payload': {
            'type': 'feed.reaction.updated',
            'post_id': post.pk,
            'like_count': post.like_count(),
            'dislike_count': post.dislike_count(),
        }
    })
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'post_id': post.pk, 'value': value, 'like_count': post.like_count(), 'dislike_count': post.dislike_count()})
    return redirect('groups:feed', pk=group.pk)


@login_required
def feed_post_delete(request, pk, post_id):
    group = get_object_or_404(Group, pk=pk)
    post = get_object_or_404(GroupFeedPost, pk=post_id, group=group)
    if not (is_owner_or_teacher(request.user, group) or post.author == request.user):
        messages.error(request, "Suppression non autorisée.")
        return redirect('groups:feed', pk=group.pk)
    if request.method == 'POST':
        post.delete()
        messages.success(request, "Publication supprimée.")
        return redirect('groups:feed', pk=group.pk)
    return render(request, 'groups/confirm_feed_post_delete.html', {'group': group, 'post': post})
