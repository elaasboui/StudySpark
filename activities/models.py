# activities/models.py
from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
import uuid

User = get_user_model()

class Activity(models.Model):
    class Status(models.TextChoices):
        UPCOMING = 'upcoming', 'À venir'
        ONGOING = 'ongoing', 'En cours'
        PAST = 'past', 'Passée'

    title = models.CharField(max_length=200, verbose_name="Titre")
    content = models.TextField(verbose_name="Contenu")
    start_date = models.DateTimeField(verbose_name="Date et heure de début")
    end_date = models.DateTimeField(verbose_name="Date et heure de fin")
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Créé par")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Date de modification")
    is_active = models.BooleanField(default=True, verbose_name="Activité active")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UPCOMING, db_index=True, verbose_name="Statut")
    max_participants = models.PositiveIntegerField(default=0, verbose_name="Nombre maximum de participants (0 = illimité)")
    requires_work_submission = models.BooleanField(default=False, verbose_name="Nécessite la soumission de travail")

    class Meta:
        verbose_name = "Activité"
        verbose_name_plural = "Activités"
        ordering = ['-start_date']

    def __str__(self):
        return self.title

    @property
    def is_ongoing(self):
        now = timezone.now()
        return self.start_date <= now <= self.end_date

    @property
    def is_upcoming(self):
        now = timezone.now()
        return self.start_date > now

    @property
    def is_past(self):
        now = timezone.now()
        return self.end_date < now

    def compute_status(self, now=None):
        now = now or timezone.now()
        if self.start_date > now:
            return self.Status.UPCOMING
        if self.start_date <= now <= self.end_date:
            return self.Status.ONGOING
        return self.Status.PAST

    def save(self, *args, **kwargs):
        try:
            computed = self.compute_status()
            if self.status != computed:
                self.status = computed
        except Exception:
            pass
        super().save(*args, **kwargs)

    @classmethod
    def sync_statuses(cls):
        now = timezone.now()
        cls.objects.update(
            status=models.Case(
                models.When(start_date__gt=now, then=models.Value(cls.Status.UPCOMING)),
                models.When(start_date__lte=now, end_date__gte=now, then=models.Value(cls.Status.ONGOING)),
                models.When(end_date__lt=now, then=models.Value(cls.Status.PAST)),
                default=models.Value(cls.Status.UPCOMING),
                output_field=models.CharField(max_length=20),
            )
        )

    @property
    def duration_days(self):
        return (self.end_date - self.start_date).days

    @property
    def participant_count(self):
        return self.participants.filter(is_active=True).count()

    @property
    def has_available_spots(self):
        if self.max_participants == 0:
            return True
        return self.participant_count < self.max_participants

    def is_user_enrolled(self, user):
        if not user.is_authenticated:
            return False
        return self.participants.filter(user=user, is_active=True).exists()

    @property
    def is_quiz(self):
        return "quiz" in self.title.lower()

    @property
    def has_work_materials(self):
        """Vérifie si l'activité a du matériel de travail à télécharger"""
        return not self.is_quiz and self.requires_work_submission


class ActivityEnrollment(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'En attente'
        CONFIRMED = 'confirmed', 'Confirmé'
        CANCELLED = 'cancelled', 'Annulé'
        COMPLETED = 'completed', 'Terminé'

    activity = models.ForeignKey(
        Activity, on_delete=models.CASCADE, related_name='participants', verbose_name="Activité"
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='enrollments', verbose_name="Utilisateur"
    )
    enrolled_at = models.DateTimeField(auto_now_add=True, verbose_name="Date d'inscription")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.CONFIRMED, verbose_name="Statut"
    )
    is_active = models.BooleanField(default=True, verbose_name="Inscription active")

    # === Champs pour les quiz ===
    quiz_score = models.FloatField(null=True, blank=True, verbose_name="Score du quiz")
    quiz_submitted_at = models.DateTimeField(null=True, blank=True, verbose_name="Date de soumission du quiz")

    # === Champs pour la soumission de travail (texte + fichier) ===
    work_submitted = models.BooleanField(default=False, verbose_name="Travail soumis")
    work_submission = models.TextField(null=True, blank=True, verbose_name="Travail rendu (texte)")
    work_file = models.FileField(
        upload_to='works/%Y/%m/%d/',
        null=True,
        blank=True,
        verbose_name="Fichier joint (PDF, Word, image...)"
    )
    work_submitted_at = models.DateTimeField(null=True, blank=True, verbose_name="Date de soumission du travail")

    # === Feedback et notation ===
    work_feedback = models.TextField(null=True, blank=True, verbose_name="Feedback sur le travail")
    work_score = models.FloatField(null=True, blank=True, verbose_name="Note du travail")
    work_feedback_at = models.DateTimeField(null=True, blank=True, verbose_name="Date du feedback")

    # === Détection IA du travail soumis ===
    ai_detection_score = models.FloatField(null=True, blank=True, verbose_name="Probabilité texte IA (%)")
    ai_detection_label = models.CharField(max_length=20, null=True, blank=True, verbose_name="Origine estimée")
    ai_detection_explanation = models.TextField(null=True, blank=True, verbose_name="Rapport détection IA")
    ai_detection_at = models.DateTimeField(null=True, blank=True, verbose_name="Date détection IA")

    class Meta:
        unique_together = ['activity', 'user']
        verbose_name = "Inscription"
        verbose_name_plural = "Inscriptions"
        ordering = ['-enrolled_at']

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.activity.title}"

    @property
    def can_submit_work(self):
        """Vérifie si l'étudiant peut soumettre son travail"""
        # Pour toutes les activités non-quiz, la soumission est possible dès l'inscription
        # tant que la date de fin n'est pas dépassée
        if self.activity.is_quiz:
            return False
        if self.work_submitted:
            return False
        now = timezone.now()
        # Autoriser la soumission jusqu'à la date de fin (incluse), même avant le début
        return now <= self.activity.end_date

    @property
    def can_download_work_materials(self):
        """Vérifie si l'étudiant peut télécharger le matériel de travail"""
        return (self.activity.has_work_materials and 
                self.is_active and 
                self.status == self.Status.CONFIRMED)

    @property
    def work_status(self):
        """Retourne le statut du travail"""
        # Soumission non requise uniquement pour les quiz
        if self.activity.is_quiz:
            return "Non requis"
        if self.work_submitted:
            if self.work_feedback:
                if self.work_score is not None:
                    return f"Noté ({self.work_score}/20)"
                return "Corrigé"
            return "Soumis - En attente de correction"
        return "Non soumis"

    @property
    def work_status_class(self):
        """Retourne la classe CSS pour le statut du travail"""
        if self.activity.is_quiz:
            return "secondary"
        if self.work_submitted:
            if self.work_feedback:
                return "success"
            return "warning"
        return "danger"


class GeneratedContent(models.Model):
    activity = models.OneToOneField(
        Activity, on_delete=models.CASCADE, related_name='generated_content', verbose_name="Activité"
    )
    original_title = models.CharField(max_length=200, verbose_name="Titre original")
    generated_content = models.TextField(verbose_name="Contenu généré")
    prompt_used = models.TextField(verbose_name="Prompt utilisé")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Date de modification")

    def __str__(self):
        return f"Contenu généré pour {self.original_title}"


class WorkMaterial(models.Model):
    """Modèle pour stocker les fichiers de travail des activités"""
    activity = models.ForeignKey(
        Activity, on_delete=models.CASCADE, related_name='work_materials', verbose_name="Activité"
    )
    title = models.CharField(max_length=200, verbose_name="Titre du matériel")
    description = models.TextField(blank=True, verbose_name="Description")
    file = models.FileField(
        upload_to='work_materials/%Y/%m/%d/',
        verbose_name="Fichier"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name="Date de téléversement")
    is_active = models.BooleanField(default=True, verbose_name="Actif")

    class Meta:
        verbose_name = "Matériel de travail"
        verbose_name_plural = "Matériels de travail"
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"{self.title} - {self.activity.title}"

    @property
    def file_extension(self):
        return self.file.name.split('.')[-1].upper()

    @property
    def file_size(self):
        if self.file:
            size_bytes = self.file.size
            if size_bytes < 1024:
                return f"{size_bytes} B"
            elif size_bytes < 1024 * 1024:
                return f"{size_bytes / 1024:.1f} KB"
            else:
                return f"{size_bytes / (1024 * 1024):.1f} MB"
        return "0 B"


class BadgeAward(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='badges')
    activity = models.ForeignKey(Activity, on_delete=models.CASCADE, related_name='awarded_badges')
    type = models.CharField(max_length=50, choices=[
        ('excellence', 'Badge d’excellence'),
    ], default='excellence', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['user', 'activity', 'type']
        verbose_name = "Badge"
        verbose_name_plural = "Badges"
        ordering = ['-created_at']


class QuizResult(models.Model):
    """
    Modèle pour stocker les résultats détaillés des quiz
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    enrollment = models.ForeignKey(
        ActivityEnrollment,
        on_delete=models.CASCADE,
        related_name='quiz_results',
        verbose_name="Inscription"
    )
    score = models.FloatField(verbose_name="Score obtenu")
    max_score = models.FloatField(verbose_name="Score maximum")
    percentage = models.FloatField(verbose_name="Pourcentage de réussite")

    # Stockage des réponses utilisateur et des bonnes réponses
    user_answers = models.JSONField(verbose_name="Réponses de l'utilisateur", default=dict)
    correct_answers = models.JSONField(verbose_name="Réponses correctes", default=dict)
    question_details = models.JSONField(verbose_name="Détails des questions", default=dict)

    submitted_at = models.DateTimeField(auto_now_add=True, verbose_name="Date de soumission")
    time_taken = models.DurationField(null=True, blank=True, verbose_name="Temps pris")

    class Meta:
        verbose_name = "Résultat de quiz"
        verbose_name_plural = "Résultats de quiz"
        ordering = ['-submitted_at']
        indexes = [
            models.Index(fields=['enrollment', 'submitted_at']),
            models.Index(fields=['percentage']),
        ]

    def __str__(self):
        return f"Résultat {self.enrollment.user.username} - {self.score}/{self.max_score} ({self.percentage}%)"

    @property
    def is_passed(self):
        """Détermine si le quiz est réussi (seuil à 60%)"""
        return self.percentage >= 60.0

    @property
    def passed_display(self):
        """Affichage texte du statut"""
        return "Réussi" if self.is_passed else "Échoué"

    def save(self, *args, **kwargs):
        """Calcule automatiquement le pourcentage avant sauvegarde"""
        if self.max_score > 0:
            self.percentage = (self.score / self.max_score) * 100
        else:
            self.percentage = 0
        super().save(*args, **kwargs)


class ActivityFeedback(models.Model):
    activity = models.ForeignKey(Activity, on_delete=models.CASCADE, related_name='feedbacks', verbose_name="Activité")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='activity_feedbacks', verbose_name="Utilisateur")
    rating = models.IntegerField(verbose_name="Note (1-5)")
    comment = models.TextField(blank=True, verbose_name="Commentaire")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Date de modification")

    class Meta:
        unique_together = ['activity', 'user']
        verbose_name = "Avis"
        verbose_name_plural = "Avis"
        ordering = ['-created_at']

    def __str__(self):
        return f"Avis {self.user.get_full_name()} - {self.activity.title} ({self.rating}/5)"