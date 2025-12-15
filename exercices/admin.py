# exercices/admin.py
from django.contrib import admin
from .models import Exercice, Submission

@admin.register(Exercice)
class ExerciceAdmin(admin.ModelAdmin):
    list_display = ['title', 'type', 'difficulty', 'points', 'author', 'created_at']
    list_filter = ['type', 'difficulty', 'author', 'created_at']
    search_fields = ['title', 'question', 'answer']
    readonly_fields = ['created_at']
    fieldsets = (
        ('Informations Générales', {
            'fields': ('title', 'description', 'type', 'difficulty', 'points', 'author')
        }),
        ('Contenu', {
            'fields': ('question', 'answer')
        }),
        ('Média', {
            'fields': ('pdf_file',),
            'description': 'Fichier PDF optionnel pour l\'exercice.'
        }),
        ('Métadonnées', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )

@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ['student', 'exercice', 'submitted_at', 'rating', 'points_awarded']
    list_filter = ['exercice', 'student', 'submitted_at', 'rating']
    search_fields = ['student__username', 'answer_text', 'feedback']
    readonly_fields = ['submitted_at', 'points_awarded']
    fieldsets = (
        ('Étudiant et Exercice', {
            'fields': ('student', 'exercice')
        }),
        ('Réponse', {
            'fields': ('answer_text', 'submitted_at')
        }),
        ('Évaluation', {
            'fields': ('rating', 'feedback', 'points_awarded')
        }),
    )
    def points_awarded(self, obj):
        return obj.points_awarded
    points_awarded.short_description = 'Points Attribués'