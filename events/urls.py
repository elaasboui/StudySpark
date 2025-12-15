from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
   path('', views.event_list, name='event_list'),
    path('event.html', views.event_list, name='event_list'),
    path('event-details.html', views.event_detail_html, name='event_detail'),
    path('events/<int:event_id>/delete/', views.event_delete, name='event_delete'),
    path('events/<int:event_id>/create-payment-intent/', views.create_payment_intent, name='create_payment_intent'),
    path('event/<int:event_id>/comment/', views.add_comment, name='add_comment'),
    path('comment/<int:comment_id>/like/', views.like_comment, name='like_comment'),
    path('comment/<int:comment_id>/dislike/', views.dislike_comment, name='dislike_comment'),
    path('delete-comment/<int:comment_id>/', views.delete_comment, name='delete_comment'),
    path('generate-description/', views.generate_description, name='generate_description'),
    path('event/<int:event_id>/request-participation/', views.request_participation, name='event_participate'),
    path('handle-request/<int:request_id>/<str:action>/', views.handle_request, name='handle_request'),
    path('certificate/<int:event_id>/', views.generate_certificate, name='generate_certificate'),
    path("generate_event_image/", views.generate_event_image, name="generate_event_image"),
    path('generate-meet-link/', views.generate_meet_link, name='generate_meet_link'),
    


]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

    
    
