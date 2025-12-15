from django import forms
from django.core.exceptions import ValidationError
from django.forms import ClearableFileInput
from .models import Group, GroupMembership, GroupThread, GroupPost, GroupFeedPost, GroupFeedComment, GroupDocument
from .services import check_bad_words


class GroupForm(forms.ModelForm):
    class Meta:
        model = Group
        fields = ['name', 'description', 'image', 'level', 'subject', 'tags']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nom du groupe'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Description'}),
            'image': ClearableFileInput(attrs={'class': 'form-control'}),
            'level': forms.Select(attrs={'class': 'form-control'}),
            'subject': forms.Select(attrs={'class': 'form-control'}),
            'tags': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'ex: révision, examen'}),
        }

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        if len(name) < 3:
            raise ValidationError("Le nom doit contenir au moins 3 caractères.")
        ok, details = check_bad_words(name)
        if not ok:
            raise ValidationError("Le nom contient des termes inappropriés.")
        # Unicité globale (hors instance en édition)
        qs = Group.objects.filter(name__iexact=name)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("Un groupe avec ce nom existe déjà.")
        return name

    def clean_description(self):
        desc = (self.cleaned_data.get('description') or '').strip()
        # description facultative, mais si fournie, imposer une longueur mini
        if desc and len(desc) < 10:
            raise ValidationError("La description doit contenir au moins 10 caractères.")
        if desc:
            ok, details = check_bad_words(desc)
            if not ok:
                raise ValidationError("La description contient des termes inappropriés.")
        return desc

    def clean_tags(self):
        tags = (self.cleaned_data.get('tags') or '').strip()
        if tags:
            ok, details = check_bad_words(tags)
            if not ok:
                raise ValidationError("Les tags contiennent des termes inappropriés.")
        return tags

    def clean_image(self):
        file = self.cleaned_data.get('image')
        if not file:
            return file
        # Type MIME valide
        content_type = getattr(file, 'content_type', '') or ''
        if not content_type.startswith('image/'):
            raise ValidationError("Le fichier doit être une image.")
        # Taille maximale 2 Mo
        max_size = 2 * 1024 * 1024
        if getattr(file, 'size', 0) > max_size:
            raise ValidationError("L'image ne doit pas dépasser 2 Mo.")
        return file


class GroupMembershipForm(forms.ModelForm):
    class Meta:
        model = GroupMembership
        fields = ['user', 'role', 'is_responsible']
        widgets = {
            'user': forms.Select(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-control'}),
            'is_responsible': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        self.group = kwargs.pop('group', None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        user = cleaned.get('user')
        if self.group and user:
            exists = GroupMembership.objects.filter(user=user, group=self.group)
            if self.instance and self.instance.pk:
                exists = exists.exclude(pk=self.instance.pk)
            if exists.exists():
                raise ValidationError("Cet utilisateur est déjà membre de ce groupe.")
        return cleaned



class GroupThreadForm(forms.ModelForm):
    class Meta:
        model = GroupThread
        fields = ['title']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Sujet'}),
        }

    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        ok, details = check_bad_words(title)
        if not ok:
            raise ValidationError("Le titre contient des termes inappropriés.")
        return title


class GroupPostForm(forms.ModelForm):
    class Meta:
        model = GroupPost
        fields = ['body']
        widgets = {
            'body': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Votre réponse...'}),
        }

    def clean_body(self):
        body = (self.cleaned_data.get('body') or '').strip()
        ok, details = check_bad_words(body)
        if not ok:
            raise ValidationError("Votre message contient des termes inappropriés.")
        return body


class GroupFeedPostForm(forms.ModelForm):
    class Meta:
        model = GroupFeedPost
        fields = ['content', 'image']
        widgets = {
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Exprimez-vous...'}),
            'image': ClearableFileInput(attrs={'class': 'form-control'}),
        }

    def clean_content(self):
        content = (self.cleaned_data.get('content') or '').strip()
        ok, details = check_bad_words(content)
        if not ok:
            raise ValidationError("Le contenu contient des termes inappropriés.")
        return content


class GroupFeedCommentForm(forms.ModelForm):
    class Meta:
        model = GroupFeedComment
        fields = ['body']
        widgets = {
            'body': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Ajouter un commentaire...'}),
        }

    def clean_body(self):
        body = (self.cleaned_data.get('body') or '').strip()
        ok, details = check_bad_words(body)
        if not ok:
            raise ValidationError("Le commentaire contient des termes inappropriés.")
        return body


class GroupDocumentForm(forms.ModelForm):
    class Meta:
        model = GroupDocument
        fields = ['description', 'file']
        widgets = {
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Décrivez le document...'}),
            'file': ClearableFileInput(attrs={'class': 'form-control'}),
        }

    def clean_description(self):
        desc = (self.cleaned_data.get('description') or '').strip()
        if len(desc) < 5:
            raise ValidationError("La description doit contenir au moins 5 caractères.")
        ok, details = check_bad_words(desc)
        if not ok:
            raise ValidationError("La description contient des termes inappropriés.")
        return desc
