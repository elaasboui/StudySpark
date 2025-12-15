from django.conf import settings
from django.db import models
from django.utils import timezone

class Exercice(models.Model):
    DIFFICULTY_CHOICES = [
        ('easy', 'Facile'),
        ('medium', 'Moyen'),
        ('hard', 'Difficile'),
    ]
    TYPE_CHOICES = [
        ('multiple_choice', 'Multiple Choice'),
        ('short_answer', 'Short Answer'),
        ('essay', 'Essay'),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    question = models.TextField()
    answer = models.TextField()
    type = models.CharField(max_length=50, choices=TYPE_CHOICES, default='multiple_choice')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    difficulty = models.CharField(max_length=10, choices=DIFFICULTY_CHOICES, default='easy')
    points = models.PositiveIntegerField(default=10)
    created_at = models.DateTimeField(default=timezone.now)
    pdf_file = models.FileField(upload_to='exercices_pdfs/', blank=True, null=True, verbose_name="Fichier PDF joint")

    def __str__(self):
        return self.title

class Submission(models.Model):
    exercice = models.ForeignKey(Exercice, on_delete=models.CASCADE, related_name='submissions')
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    answer_text = models.TextField()
    submitted_at = models.DateTimeField(default=timezone.now)
    rating = models.IntegerField(choices=[(i, i) for i in range(6)], null=True, blank=True, help_text="Étoiles attribuées (0-5)")
    feedback = models.TextField(blank=True, help_text="Commentaire de l'enseignant")

    class Meta:
        unique_together = ('exercice', 'student')

    def __str__(self):
        return f"{self.student.username} - {self.exercice.title}"

    @property
    def points_awarded(self):
        if self.rating is not None:
            return int((self.rating / 5.0) * self.exercice.points)
        return 0