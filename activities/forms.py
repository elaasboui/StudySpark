# activities/forms.py
from django import forms
from django.utils import timezone
from datetime import datetime, time
from .models import Activity, ActivityEnrollment, WorkMaterial, ActivityFeedback

class ActivityForm(forms.ModelForm):
    duration = forms.IntegerField(
        required=False,
        initial=1,
        min_value=1,
        max_value=30,
        label="Durée (jours)",
        help_text="Durée utilisée pour la génération automatique du contenu (1 à 30 jours)."
    )
    generate_content = forms.BooleanField(
        required=False,
        initial=True,
        label="Générer automatiquement le contenu avec l'IA",
        help_text="Cochez cette case pour générer automatiquement le contenu de l'activité avec l'intelligence artificielle."
    )
    
    class Meta:
        model = Activity
        fields = [
            'title', 'content', 'start_date', 'end_date', 
            'max_participants', 'requires_work_submission'
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Titre de l\'activité'
            }),
            'content': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 12,
                'placeholder': 'Contenu détaillé de l\'activité...'
            }),
            'start_date': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'end_date': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'max_participants': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1,
                'placeholder': 'Nombre maximum de participants',
                'id': 'max-participants'
            }),
            'requires_work_submission': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }
        help_texts = {
            'max_participants': 'Entrez un nombre strictement positif',
            'requires_work_submission': 'Cochez si les étudiants doivent soumettre un travail pour cette activité',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Assurer le parsing correct des valeurs datetime-local et variantes
        self.fields['start_date'].input_formats = [
            '%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M', '%Y-%m-%d', '%d/%m/%Y %H:%M', '%d/%m/%Y'
        ]
        self.fields['end_date'].input_formats = [
            '%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M', '%Y-%m-%d', '%d/%m/%Y %H:%M', '%d/%m/%Y'
        ]
        # Rien à initialiser pour le type de places: seulement limité

    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        if len(title) < 5:
            raise forms.ValidationError("Le titre doit contenir au moins 5 caractères.")
        if '<' in title or '>' in title:
            raise forms.ValidationError("Le titre ne doit pas contenir de balises HTML.")
        return title

    def clean_content(self):
        content = (self.cleaned_data.get('content') or '').strip()
        generate_content = self.data.get('generate_content') in ['on', 'true', 'True', '1']
        if not generate_content and len(content) < 20:
            raise forms.ValidationError("Le contenu doit contenir au moins 20 caractères.")
        return content

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        max_participants = cleaned_data.get('max_participants')
        generate_content = cleaned_data.get('generate_content')
        duration = cleaned_data.get('duration')

        # Convertir les dates (ou datetimes) en datetimes en respectant l'heure fournie si présente
        start_dt = None
        end_dt = None
        if start_date and end_date:
            # start_date/end_date peuvent être date ou datetime selon le backend; on normalise
            if isinstance(start_date, datetime):
                start_dt = start_date
            else:
                start_dt = datetime.combine(start_date, time(0, 0, 0))
            if isinstance(end_date, datetime):
                end_dt = end_date
            else:
                # Si l'heure n'est pas fournie, par défaut 23:59
                end_dt = datetime.combine(end_date, time(23, 59, 0))

            # Rendre timezone-aware si nécessaire
            if timezone.is_naive(start_dt):
                start_dt = timezone.make_aware(start_dt, timezone.get_current_timezone())
            if timezone.is_naive(end_dt):
                end_dt = timezone.make_aware(end_dt, timezone.get_current_timezone())

            if start_dt >= end_dt:
                raise forms.ValidationError("La date de fin doit être postérieure à la date de début.")

            # Autoriser l'édition d'une activité déjà commencée si la date de début n'est pas modifiée
            if self.instance and self.instance.pk:
                # Si l'utilisateur modifie explicitement la date de début, on valide qu'elle n'est pas avant la date système (aujourd'hui)
                if 'start_date' in self.changed_data and start_dt.date() < timezone.localdate():
                    raise forms.ValidationError("La date de début ne peut pas être antérieure à la date du système (aujourd'hui).")
            else:
                # En création, on impose que la date de début soit au minimum la date du système (aujourd'hui)
                if start_dt.date() < timezone.localdate():
                    raise forms.ValidationError("La date de début doit être au minimum la date du système (aujourd'hui).")

            # Mettre à jour cleaned_data avec les datetimes normalisés
            cleaned_data['start_date'] = start_dt
            cleaned_data['end_date'] = end_dt

        # Gestion des places: seulement limité -> exiger un entier strictement positif
        if max_participants in (None, '') or (isinstance(max_participants, int) and max_participants <= 0):
            raise forms.ValidationError("Veuillez spécifier un nombre maximum de participants strictement positif.")

        # Durée utilisée uniquement si génération activée
        if generate_content:
            if duration is None:
                cleaned_data['duration'] = 1
            else:
                if duration < 1 or duration > 30:
                    raise forms.ValidationError("La durée de génération doit être comprise entre 1 et 30 jours.")

        return cleaned_data


class ActivitySearchForm(forms.Form):
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Rechercher une activité...',
            'aria-label': 'Rechercher'
        })
    )


class EnrollmentForm(forms.ModelForm):
    class Meta:
        model = ActivityEnrollment
        fields = []


class WorkSubmissionForm(forms.ModelForm):
    class Meta:
        model = ActivityEnrollment
        fields = ['work_submission', 'work_file']
        widgets = {
            'work_submission': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 8,
                'placeholder': 'Rédigez votre travail ici...'
            }),
            'work_file': forms.FileInput(attrs={
                'class': 'form-control'
            }),
        }
        labels = {
            'work_submission': 'Travail écrit',
            'work_file': 'Fichier joint (optionnel)',
        }
        help_texts = {
            'work_submission': 'Vous pouvez soit rédiger votre travail directement ici, soit téléverser un fichier, ou les deux.',
            'work_file': 'Formats acceptés: PDF, Word, images, etc. Taille maximale: 10MB',
        }

    def clean_work_file(self):
        work_file = self.cleaned_data.get('work_file')
        if work_file:
            # Vérification de la taille du fichier (10MB max)
            if work_file.size > 10 * 1024 * 1024:
                raise forms.ValidationError("Le fichier ne doit pas dépasser 10MB.")
            
            # Vérification de l'extension
            allowed_extensions = ['.pdf', '.doc', '.docx', '.txt', '.jpg', '.jpeg', '.png', '.zip']
            if not any(work_file.name.lower().endswith(ext) for ext in allowed_extensions):
                raise forms.ValidationError(
                    "Type de fichier non autorisé. Formats acceptés: PDF, Word, TXT, images, ZIP."
                )
        
        return work_file

    def clean(self):
        cleaned_data = super().clean()
        work_submission = cleaned_data.get('work_submission')
        work_file = cleaned_data.get('work_file')

        if not work_submission and not work_file:
            raise forms.ValidationError(
                "Vous devez soit rédiger votre travail dans le champ texte, soit téléverser un fichier."
            )

        return cleaned_data


class WorkCorrectionForm(forms.ModelForm):
    class Meta:
        model = ActivityEnrollment
        fields = ['work_score', 'work_feedback']
        widgets = {
            'work_score': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 0,
                'max': 20,
                'step': 0.5,
                'placeholder': 'Note sur 20'
            }),
            'work_feedback': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 6,
                'placeholder': 'Donnez votre feedback détaillé sur le travail...'
            }),
        }
        labels = {
            'work_score': 'Note (sur 20)',
            'work_feedback': 'Feedback',
        }
        help_texts = {
            'work_score': 'Notez le travail sur 20 points',
            'work_feedback': 'Commentaires détaillés sur le travail rendu',
        }

    def clean_work_score(self):
        work_score = self.cleaned_data.get('work_score')
        if work_score is not None:
            if work_score < 0 or work_score > 20:
                raise forms.ValidationError("La note doit être comprise entre 0 et 20.")
        return work_score


class WorkMaterialForm(forms.ModelForm):
    class Meta:
        model = WorkMaterial
        fields = ['title', 'description', 'file']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Titre du matériel'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Description du matériel...'
            }),
            'file': forms.FileInput(attrs={
                'class': 'form-control'
            }),
        }
        labels = {
            'title': 'Titre',
            'description': 'Description',
            'file': 'Fichier',
        }
        help_texts = {
            'file': 'Formats acceptés: PDF, Word, PowerPoint, images, ZIP. Taille maximale: 50MB',
        }

    def clean_file(self):
        file = self.cleaned_data.get('file')
        if file:
            # Vérification de la taille du fichier (50MB max)
            if file.size > 50 * 1024 * 1024:
                raise forms.ValidationError("Le fichier ne doit pas dépasser 50MB.")
            
            # Vérification de l'extension
            allowed_extensions = [
                '.pdf', '.doc', '.docx', '.ppt', '.pptx', 
                '.txt', '.jpg', '.jpeg', '.png', '.zip', '.rar'
            ]
            if not any(file.name.lower().endswith(ext) for ext in allowed_extensions):
                raise forms.ValidationError(
                    "Type de fichier non autorisé. Formats acceptés: PDF, Word, PowerPoint, images, archives."
                )
        
        return file


class ActivityFeedbackForm(forms.ModelForm):
    RATING_CHOICES = [(i, str(i)) for i in range(1, 6)]

    rating = forms.ChoiceField(
        choices=RATING_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        label="Note"
    )
    comment = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Votre avis...'}),
        label="Commentaire"
    )

    class Meta:
        model = ActivityFeedback
        fields = ['rating', 'comment']

    def clean_rating(self):
        val = int(self.cleaned_data.get('rating') or 0)
        if val < 1 or val > 5:
            raise forms.ValidationError("La note doit être comprise entre 1 et 5.")
        return val