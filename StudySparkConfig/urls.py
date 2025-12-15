from django.urls import include, path, re_path
from . import views
from accounts.views import SignInView, signup_view, profile_view
from events import views as event_views


from django.urls import path, re_path
from . import views
from accounts.views import SignInView, signup_view, profile_view

urlpatterns = [
    path('', views.index, name='home'),
    path('about-us/', lambda r: views.flat_page(r, 'about-us.html'), name='about'),
    path('contact/', lambda r: views.flat_page(r, 'contact.html'), name='contact'),

    path('blog/', lambda r: views.flat_page(r, 'blog.html'), name='blog'),  # Blog avec profil inline
    path('signin/', SignInView.as_view(), name='signin'),
    path('signup/', signup_view, name='signup'),
    path('profile/', profile_view, name='profile'),  # optionnel si tu veux une page profil dédiée
    path('event-details.html', event_views.event_detail_html, name='event_detail'),  # via GET ?id=
    path('event.html', event_views.event_list, name='event_list'),
    path('blog/', lambda r: views.flat_page(r, 'blog.html'), name='blog'),
    path('signin/', SignInView.as_view(), name='signin'),
    path('signup/', signup_view, name='signup'),
    path('profile/', profile_view, name='profile'),
    re_path(r'^(?P<page>[\w\-]+\.html)$', views.flat_page, name='flat_page'),
]
