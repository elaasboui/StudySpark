from django.db import models
from django.db.models import Q
from django.conf import settings


class Group(models.Model):
    name = models.CharField("Nom", max_length=150)
    description = models.TextField("Description", blank=True)
    image = models.ImageField("Image", upload_to='groups/', blank=True, null=True)
    # use a safe related_name to avoid clashing with Django's built-in User.groups
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='owned_groups')
    # Classification
    LEVEL_CHOICES = (
        ("primaire", "Primaire"),
        ("college", "Collège"),
        ("lycee", "Lycée"),
        ("universite", "Université"),
    )
    level = models.CharField("Niveau", max_length=20, choices=LEVEL_CHOICES, blank=True)
    SUBJECT_CHOICES = (
        ("math", "Mathématiques"),
        ("physique", "Physique"),
        ("chimie", "Chimie"),
        ("informatique", "Informatique"),
        ("langues", "Langues"),
        ("autre", "Autre"),
    )
    subject = models.CharField("Matière", max_length=30, choices=SUBJECT_CHOICES, blank=True)
    # Comma-separated tags for simplicity
    tags = models.CharField("Tags", max_length=255, blank=True, help_text="Séparez par des virgules (ex: révision, examen)")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Groupe"
        verbose_name_plural = "Groupes"

    def __str__(self):
        return self.name


class GroupMembership(models.Model):
    ROLE_ELEVE = 'eleve'
    ROLE_ENSEIGNANT = 'enseignant'
    ROLE_CHOICES = (
        (ROLE_ELEVE, 'Élève'),
        (ROLE_ENSEIGNANT, 'Enseignant'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name="Utilisateur")
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='memberships', verbose_name="Groupe")
    role = models.CharField("Rôle", max_length=20, choices=ROLE_CHOICES, default=ROLE_ELEVE)
    is_responsible = models.BooleanField("Enseignant responsable", default=False)
    joined_at = models.DateTimeField("Date d'adhésion", auto_now_add=True)

    class Meta:
        verbose_name = "Adhésion au groupe"
        verbose_name_plural = "Adhésions aux groupes"
        constraints = [
            models.UniqueConstraint(fields=['user', 'group'], name='unique_user_group_membership'),
            # Un seul enseignant responsable par groupe
            models.UniqueConstraint(
                fields=['group'],
                condition=Q(role='enseignant', is_responsible=True),
                name='unique_responsible_teacher_per_group',
            ),
        ]

    def __str__(self):
        return f"{self.user} -> {self.group} ({self.role}{' - responsable' if self.is_responsible else ''})"

    def clean(self):
        # If marked responsible, role must be enseignant
        from django.core.exceptions import ValidationError
        if self.is_responsible and self.role != self.ROLE_ENSEIGNANT:
            raise ValidationError({
                'is_responsible': "Seul un enseignant peut être responsable du groupe."
            })


def validate_file_size_max_10mb(file):
    max_size = 10 * 1024 * 1024  # 10 MB
    if file and hasattr(file, 'size') and file.size > max_size:
        from django.core.exceptions import ValidationError
        raise ValidationError(f"La taille du fichier dépasse la limite de 10MB.")


class GroupDocument(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='documents', verbose_name="Groupe")
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='group_documents', verbose_name="Ajouté par")
    description = models.TextField("Description")
    file = models.FileField("Fichier", upload_to='group_docs/', validators=[validate_file_size_max_10mb])
    created_at = models.DateTimeField("Ajouté le", auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Document"
        verbose_name_plural = "Documents"

    def __str__(self):
        return f"Document de {self.uploader} ({self.file.name})"


class GroupThread(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='threads', verbose_name="Groupe")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='group_threads', verbose_name="Auteur")
    title = models.CharField("Titre", max_length=255)
    created_at = models.DateTimeField("Créé le", auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Sujet du forum"
        verbose_name_plural = "Sujets du forum"

    def __str__(self):
        return f"{self.title} - {self.group}"


class GroupPost(models.Model):
    thread = models.ForeignKey(GroupThread, on_delete=models.CASCADE, related_name='posts', verbose_name="Sujet")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='group_posts', verbose_name="Auteur")
    body = models.TextField("Message")
    created_at = models.DateTimeField("Créé le", auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = "Message du forum"
        verbose_name_plural = "Messages du forum"

    def __str__(self):
        return f"Post de {self.author} dans {self.thread}"


# ---- Group Feed (Posts with likes/dislikes and comments) ----

def validate_image_max_5mb(file):
    max_size = 5 * 1024 * 1024  # 5 MB
    if file and hasattr(file, 'size') and file.size > max_size:
        from django.core.exceptions import ValidationError
        raise ValidationError("L'image ne doit pas dépasser 5 Mo.")


class GroupFeedPost(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='feed_posts', verbose_name="Groupe")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='group_feed_posts', verbose_name="Auteur")
    content = models.TextField("Contenu")
    image = models.ImageField("Image", upload_to='group_posts/', blank=True, null=True, validators=[validate_image_max_5mb])
    created_at = models.DateTimeField("Créé le", auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Publication"
        verbose_name_plural = "Publications"

    def __str__(self):
        return f"Publication de {self.author} dans {self.group}"

    def like_count(self) -> int:
        # Use prefetched reactions if available to avoid extra queries
        reactions = getattr(self, 'reactions', None)
        if reactions is not None and hasattr(reactions, 'all'):
            return sum(1 for r in reactions.all() if r.value == GroupFeedReaction.LIKE)
        return self.reactions.filter(value=GroupFeedReaction.LIKE).count()

    def dislike_count(self) -> int:
        reactions = getattr(self, 'reactions', None)
        if reactions is not None and hasattr(reactions, 'all'):
            return sum(1 for r in reactions.all() if r.value == GroupFeedReaction.DISLIKE)
        return self.reactions.filter(value=GroupFeedReaction.DISLIKE).count()


class GroupFeedReaction(models.Model):
    LIKE = 'like'
    DISLIKE = 'dislike'
    VALUE_CHOICES = ((LIKE, 'J’aime'), (DISLIKE, 'Je n’aime pas'))

    post = models.ForeignKey(GroupFeedPost, on_delete=models.CASCADE, related_name='reactions', verbose_name="Publication")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='group_feed_reactions', verbose_name="Utilisateur")
    value = models.CharField("Réaction", max_length=7, choices=VALUE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['post', 'user'], name='unique_reaction_per_user_post'),
        ]
        verbose_name = "Réaction"
        verbose_name_plural = "Réactions"

    def __str__(self):
        return f"{self.user} -> {self.post} ({self.value})"


class GroupFeedComment(models.Model):
    post = models.ForeignKey(GroupFeedPost, on_delete=models.CASCADE, related_name='comments', verbose_name="Publication")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='group_feed_comments', verbose_name="Utilisateur")
    body = models.TextField("Commentaire")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = "Commentaire"
        verbose_name_plural = "Commentaires"

    def __str__(self):
        return f"Commentaire de {self.user}"
