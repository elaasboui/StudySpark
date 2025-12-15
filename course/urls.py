from django.urls import path
from . import views

urlpatterns = [
    path('', views.course_list, name='courses'),
    path('add/', views.add_course, name='add_course'),
    path('<int:pk>/edit/', views.course_update_view, name='course_update'),
    path('<int:pk>/delete/', views.course_delete_view, name='course_delete'),
    path('grid/', views.course_grid_view, name='course_grid'),
    path('<int:id>/', views.course_detail_view, name='course_detail'),
    path('improve-description/', views.improve_description, name='improve_description'),
    path('translate-description/', views.translate_description, name='translate_description'),

path('translate/', views.translate_description, name='translate'),
 path('<int:course_id>/like/', views.like_course, name='like_course'),
    path('<int:course_id>/dislike/', views.dislike_course, name='dislike_course'),
    path('<int:course_id>/review/', views.add_review, name='add_review'),
    path('<int:course_id>/reviews/', views.get_course_reviews, name='get_reviews'),
    path('<int:course_id>/user-reaction/', views.get_user_reaction, name='get_user_reaction'),
    path('<int:course_id>/download-pdf/', views.download_pdf, name='download_pdf'),
]
