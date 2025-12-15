from django.urls import path
from . import views

app_name = 'exercices'  # important for namespacing

urlpatterns = [
    path('', views.exercice_list, name='list'),  # Liste à /exercices/
    path('exercice-details/<int:id>.html', views.exercice_detail_html, name='exercice_detail'),  # Détails
    path('exercices/generate-answer/<int:id>/', views.generate_ai_response, name='generate_answer'),  # Nouveau - IA
    path('exercice/<int:exercice_id>/delete/', views.exercice_delete, name='exercice_delete'),
]