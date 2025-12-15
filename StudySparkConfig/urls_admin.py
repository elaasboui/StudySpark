from django.urls import path
from . import views_admin

app_name = 'adminpanel'

urlpatterns = [
    path('', views_admin.dashboard, name='dashboard'),

    # Users CRUD
    path('users/', views_admin.user_list, name='users_list'),
    path('users/create/', views_admin.user_create, name='users_create'),
    path('users/<int:pk>/edit/', views_admin.user_edit, name='users_edit'),
    path('users/<int:pk>/delete/', views_admin.user_delete, name='users_delete'),

    # Groups CRUD
    path('groups/', views_admin.group_list, name='groups_list'),
    path('groups/create/', views_admin.group_create, name='groups_create'),
    path('groups/<int:pk>/edit/', views_admin.group_edit, name='groups_edit'),
    path('groups/<int:pk>/delete/', views_admin.group_delete, name='groups_delete'),

    # Events CRUD
    path('events/', views_admin.event_list, name='events_list'),
    path('events/create/', views_admin.event_create, name='events_create'),
    path('events/<int:pk>/edit/', views_admin.event_edit, name='events_edit'),
    path('events/<int:pk>/delete/', views_admin.event_delete, name='events_delete'),
]