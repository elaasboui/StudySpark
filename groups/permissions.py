from django.shortcuts import redirect
from django.contrib import messages
from django.http import HttpRequest
from .models import Group, GroupMembership


def is_member(user, group: Group) -> bool:
    if not user.is_authenticated:
        return False
    return GroupMembership.objects.filter(user=user, group=group).exists()


def is_owner_or_teacher(user, group: Group) -> bool:
    if not user.is_authenticated:
        return False
    if user == group.owner:
        return True
    return GroupMembership.objects.filter(user=user, group=group, role=GroupMembership.ROLE_ENSEIGNANT).exists()


def require_group_member(view_func):
    """Decorator for views with 'pk' group id in URL; redirects with message if user is not a member."""
    def _wrapped(request: HttpRequest, *args, **kwargs):
        group = Group.objects.filter(pk=kwargs.get('pk')).first()
        if not group:
            messages.error(request, "Groupe introuvable.")
            return redirect('groups:list')
        if not is_member(request.user, group):
            messages.error(request, "Accès réservé aux membres du groupe.")
            return redirect('groups:detail', pk=group.pk)
        request.group = group  # attach for convenience
        return view_func(request, *args, **kwargs)
    return _wrapped


def require_owner_or_teacher(view_func):
    """Decorator for views with 'pk' group id in URL; only owner or teacher allowed."""
    def _wrapped(request: HttpRequest, *args, **kwargs):
        group = Group.objects.filter(pk=kwargs.get('pk')).first()
        if not group:
            messages.error(request, "Groupe introuvable.")
            return redirect('groups:list')
        if not is_owner_or_teacher(request.user, group):
            messages.error(request, "Action réservée au propriétaire ou à un enseignant du groupe.")
            return redirect('groups:detail', pk=group.pk)
        request.group = group
        return view_func(request, *args, **kwargs)
    return _wrapped
