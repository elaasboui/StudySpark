# activities/urls.py
from django.urls import path
from . import views

app_name = 'activities'

urlpatterns = [
    # URLs principales
    path('', views.activity_list, name='list'),
    path('create/', views.activity_create, name='create'),
    path('<int:pk>/', views.activity_detail, name='detail'),
    path('<int:pk>/update/', views.activity_update, name='update'),
    path('<int:pk>/delete/', views.activity_delete, name='delete'),
    path('<int:pk>/translate/', views.translate_activity, name='translate'),
    
    # Inscription/désinscription
    path('<int:pk>/enroll/', views.enroll_activity, name='enroll'),
    path('<int:pk>/unenroll/', views.unenroll_activity, name='unenroll'),
    
    # Génération de contenu IA
    path('generate-content/', views.generate_content, name='generate_content'),
    
    # Travail des étudiants
    path('<int:pk>/submit-work/', views.submit_work, name='submit_work'),
    path('<int:pk>/correct-work/<int:enrollment_id>/', views.correct_work, name='correct_work'),
    path('<int:pk>/ai-correct-work/<int:enrollment_id>/', views.ai_correct_work, name='ai_correct_work'),
    path('<int:pk>/ai-detect-work/<int:enrollment_id>/', views.ai_detect_work, name='ai_detect_work'),
    path('<int:pk>/feedback/', views.submit_feedback, name='submit_feedback'),
    
    # Téléchargement du matériel de travail
    path('<int:pk>/download-material/<int:material_id>/', views.download_work_material, name='download_work_material'),
    
    # Gestion des matériels de travail (enseignants)
    path('<int:pk>/manage-materials/', views.manage_work_materials, name='manage_work_materials'),
    path('<int:pk>/delete-material/<int:material_id>/', views.delete_work_material, name='delete_work_material'),
    
    # Mes activités et inscriptions
    path('my-activities/', views.my_activities, name='my_activities'),
    path('my-enrollments/', views.my_enrollments, name='my_enrollments'),
]