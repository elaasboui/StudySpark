from django import forms
from .models import Exercice

class ExerciceForm(forms.ModelForm):
    class Meta:
        model = Exercice
        fields = '__all__'
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control mb-2', 'placeholder': 'Title'}),
            'description': forms.Textarea(attrs={'class': 'form-control mb-2', 'placeholder': 'Description', 'rows': 3}),
            'question': forms.Textarea(attrs={'class': 'form-control mb-2', 'placeholder': 'Question', 'rows': 3}),
            'answer': forms.Textarea(attrs={'class': 'form-control mb-2', 'placeholder': 'Answer', 'rows': 3}),
            'type': forms.Select(attrs={'class': 'form-control mb-2'}),
            'author': forms.Select(attrs={'class': 'form-control mb-2'}),
            'difficulty': forms.Select(attrs={'class': 'form-control mb-2'}),
            'points': forms.NumberInput(attrs={'class': 'form-control mb-2', 'placeholder': 'Points'}),
        }