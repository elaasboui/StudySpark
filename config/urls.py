# config/urls.py
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve as static_serve

urlpatterns = [
    # Custom admin dashboard (replaces default Django Admin at /admin)
    path('admin/', include('StudySparkConfig.urls_admin')),

    # Keep original Django admin at /dj-admin/
    path('dj-admin/', admin.site.urls),

    # Accounts (at root for named URLs like 'signin', 'signup', 'profile')
   
    path('auth/', include('accounts.urls')),  # Optional alternative prefix

    # Main apps
    
   
    
    
    # include accounts at root for named urls like 'signin', 'signup', 'profile'
    path('', include('accounts.urls')),
    # also keep /auth/ prefix if you prefer alternative path
    
    path('', include('StudySparkConfig.urls')),
    path('events/', include('events.urls')),  # 👈 ajoute ceci
    path('courses/', include('course.urls')),
    path('exercices/', include('exercices.urls', namespace='exercices')),
    path('groups/', include('groups.urls')),
    path('activities/', include('activities.urls')),
]

# --- Development only: serve media and static assets ---
if settings.DEBUG:
    # Serve uploaded media files
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

    # Serve assets from templates/assets (e.g. images, CSS, JS)
    urlpatterns += [
        re_path(
            r'^assets/(?P<path>.*)$',
            static_serve,
            {'document_root': settings.BASE_DIR / 'templates' / 'assets'}
        ),
    ]