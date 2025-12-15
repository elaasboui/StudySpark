from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test
from django.core.exceptions import PermissionDenied
from django.contrib.auth.views import redirect_to_login
from functools import wraps
from django.contrib import messages
from django.urls import reverse

from accounts.models import User
from groups.models import Group
from events.models import Event

from .forms_admin import AdminUserForm
from groups.forms import GroupForm
from events.forms import EventForm


def supervisor_required(user):
    # Restrict to superuser ("supervisor admin" credentials)
    return user.is_authenticated and user.is_superuser

# Decorator that redirects anonymous to login and raises 403 for authenticated non-superusers
def supervisor_guard(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not supervisor_required(request.user):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)
    return _wrapped


@supervisor_guard
def dashboard(request):
    ctx = {
        'users_count': User.objects.count(),
        'groups_count': Group.objects.count(),
        'events_count': Event.objects.count(),
    }
    return render(request, 'adminpanel/dashboard.html', ctx)


# ===== Users =====
@supervisor_guard
def user_list(request):
    q = (request.GET.get('q') or '').strip()
    users = User.objects.all()
    if q:
        users = users.filter(username__icontains=q) | users.filter(email__icontains=q)
    return render(request, 'adminpanel/users_list.html', {'users': users, 'q': q})


@supervisor_guard
def user_create(request):
    form = AdminUserForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Utilisateur créé.')
        return redirect(reverse('adminpanel:users_list'))
    return render(request, 'adminpanel/users_form.html', {'form': form, 'title': 'Créer un utilisateur'})


@supervisor_guard
def user_edit(request, pk):
    user = get_object_or_404(User, pk=pk)
    form = AdminUserForm(request.POST or None, request.FILES or None, instance=user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Utilisateur mis à jour.')
        return redirect(reverse('adminpanel:users_list'))
    return render(request, 'adminpanel/users_form.html', {'form': form, 'title': 'Modifier utilisateur'})


@supervisor_guard
def user_delete(request, pk):
    user = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        user.delete()
        messages.success(request, 'Utilisateur supprimé.')
        return redirect(reverse('adminpanel:users_list'))
    return render(request, 'adminpanel/users_confirm_delete.html', {'obj': user})


# ===== Groups =====
@supervisor_guard
def group_list(request):
    q = (request.GET.get('q') or '').strip()
    groups = Group.objects.select_related('owner')
    if q:
        groups = groups.filter(name__icontains=q)
    return render(request, 'adminpanel/groups_list.html', {'groups': groups, 'q': q})


@supervisor_guard
def group_create(request):
    form = GroupForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        g = form.save(commit=False)
        # Ensure the required owner FK is set; the form does not expose owner
        g.owner = request.user
        g.save()
        messages.success(request, 'Groupe créé.')
        return redirect(reverse('adminpanel:groups_list'))
    return render(request, 'adminpanel/groups_form.html', {'form': form, 'title': 'Créer un groupe'})


@supervisor_guard
def group_edit(request, pk):
    group = get_object_or_404(Group, pk=pk)
    form = GroupForm(request.POST or None, request.FILES or None, instance=group)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Groupe mis à jour.')
        return redirect(reverse('adminpanel:groups_list'))
    return render(request, 'adminpanel/groups_form.html', {'form': form, 'title': 'Modifier le groupe'})


@supervisor_guard
def group_delete(request, pk):
    group = get_object_or_404(Group, pk=pk)
    if request.method == 'POST':
        group.delete()
        messages.success(request, 'Groupe supprimé.')
        return redirect(reverse('adminpanel:groups_list'))
    return render(request, 'adminpanel/groups_confirm_delete.html', {'obj': group})


# ===== Events =====
@supervisor_guard
def event_list(request):
    q = (request.GET.get('q') or '').strip()
    events = Event.objects.all()
    if q:
        events = events.filter(title__icontains=q)
    return render(request, 'adminpanel/events_list.html', {'events': events, 'q': q})


@supervisor_guard
def event_create(request):
    form = EventForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Évènement créé.')
        return redirect(reverse('adminpanel:events_list'))
    return render(request, 'adminpanel/events_form.html', {'form': form, 'title': 'Créer un évènement'})


@supervisor_guard
def event_edit(request, pk):
    event = get_object_or_404(Event, pk=pk)
    form = EventForm(request.POST or None, request.FILES or None, instance=event)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Évènement mis à jour.')
        return redirect(reverse('adminpanel:events_list'))
    return render(request, 'adminpanel/events_form.html', {'form': form, 'title': "Modifier l'évènement"})


@supervisor_guard
def event_delete(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == 'POST':
        event.delete()
        messages.success(request, 'Évènement supprimé.')
        return redirect(reverse('adminpanel:events_list'))
    return render(request, 'adminpanel/events_confirm_delete.html', {'obj': event})
