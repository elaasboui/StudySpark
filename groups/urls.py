from django.urls import path
from . import views

app_name = 'groups'

urlpatterns = [
    path('', views.group_list, name='list'),
    path('ai/suggest/', views.ai_suggest, name='ai_suggest'),
    path('moderate/', views.moderate_text, name='moderate_text'),
    path('create/', views.group_create, name='create'),
    path('<int:pk>/', views.group_detail, name='detail'),
    path('<int:pk>/edit/', views.group_update, name='edit'),
    path('<int:pk>/delete/', views.group_delete, name='delete'),
    # Members
    path('<int:pk>/join/', views.group_join, name='join'),
    path('<int:pk>/members/', views.members_manage, name='members'),
    path('<int:pk>/members/<int:member_id>/remove/', views.member_remove, name='member_remove'),
    # Forum
    path('<int:pk>/forum/', views.threads, name='threads'),
    path('<int:pk>/forum/<int:thread_id>/', views.thread_detail, name='thread_detail'),
    path('<int:pk>/forum/<int:thread_id>/posts/<int:post_id>/delete/', views.post_delete, name='post_delete'),
    # Feed
    path('<int:pk>/feed/', views.feed, name='feed'),
    path('<int:pk>/feed/<int:post_id>/comment/', views.feed_comment, name='feed_comment'),
    path('<int:pk>/feed/<int:post_id>/react/<str:value>/', views.feed_react, name='feed_react'),
    path('<int:pk>/feed/<int:post_id>/delete/', views.feed_post_delete, name='feed_post_delete'),
    # Documents
    path('<int:pk>/documents/', views.documents, name='documents'),
    path('<int:pk>/documents/<int:doc_id>/delete/', views.document_delete, name='document_delete'),
]
