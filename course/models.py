from django.db import models
from django.conf import settings
from django.core.validators import FileExtensionValidator

class Course(models.Model):
    CATEGORY_CHOICES = [
        ('web_dev', 'Web Development'),
        ('data_science', 'Data Science'),
        ('design', 'Graphic & UI/UX Design'),
        ('mobile', 'Mobile App Development'),
        ('ai_ml', 'Artificial Intelligence & Machine Learning'),
        ('marketing', 'Digital Marketing'),
        ('business', 'Business & Management'),
        ('language', 'Languages & Communication'),
        ('cyber', 'Cyber Security'),
        ('network', 'Networking & Cloud'),
        ('softskills', 'Soft Skills & Personal Growth'),
    ]

    title = models.CharField(max_length=200)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    description = models.TextField()
    instructor = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=6, decimal_places=2)
    image = models.ImageField(
        upload_to='courses/images/',
        blank=True,
        null=True,
        help_text="Upload an image for the course"
    )
    pdf = models.FileField(
        upload_to='courses/pdfs/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf'])],
        help_text="Upload a PDF file for the course material"
    )
    rating = models.FloatField(default=0)
    students = models.IntegerField(default=0)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        limit_choices_to={'role': 'teacher'},
        related_name='courses_taught'
    )
    
    # NOUVEAUX CHAMPS POUR LES RÉACTIONS
    likes = models.PositiveIntegerField(default=0)
    dislikes = models.PositiveIntegerField(default=0)
    users_liked = models.ManyToManyField(
        settings.AUTH_USER_MODEL, 
        related_name='liked_courses',
        blank=True
    )
    users_disliked = models.ManyToManyField(
        settings.AUTH_USER_MODEL, 
        related_name='disliked_courses',
        blank=True
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def update_rating(self):
        """Met à jour la note moyenne du cours basée sur les avis"""
        reviews = self.reviews.all()
        if reviews:
            self.rating = sum(review.rating for review in reviews) / reviews.count()
            self.save()

    def __str__(self):
        return self.title

class CourseReview(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, limit_choices_to={'role': 'student'})
    rating = models.PositiveSmallIntegerField(choices=[(i, f'{i} étoile{"s" if i > 1 else ""}') for i in range(1, 6)])
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['course', 'user']
        ordering = ['-created_at']

    def __str__(self):
        return f"Avis de {self.user.username} sur {self.course.title}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Met à jour la note moyenne du cours
        self.course.update_rating()