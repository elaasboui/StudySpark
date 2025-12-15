import os
from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_asgi_application()
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from django.core.asgi import get_asgi_application
from django.urls import path
from groups import consumers as group_consumers

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

django_asgi_app = get_asgi_application()

websocket_urlpatterns = [
	path('ws/groups/<int:pk>/feed/', group_consumers.GroupFeedConsumer.as_asgi()),
	path('ws/groups/<int:pk>/forum/', group_consumers.GroupForumConsumer.as_asgi()),
]

application = ProtocolTypeRouter({
	'http': django_asgi_app,
	'websocket': AuthMiddlewareStack(
		URLRouter(websocket_urlpatterns)
	),
})
