from django import forms
from .models import Event

class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = '__all__'
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control mb-2', 'placeholder': 'Title'}),
            'location': forms.TextInput(attrs={'class': 'form-control mb-2', 'placeholder': 'Location'}),
            'description': forms.Textarea(attrs={'class': 'form-control mb-2', 'placeholder': 'Description', 'rows': 3}),
            'type': forms.TextInput(attrs={'class': 'form-control mb-2', 'placeholder': 'Type'}),
            # Use a select for the ForeignKey to User so admin can choose from list
            'organizer': forms.Select(attrs={'class': 'form-control mb-2'}),
            'discount': forms.NumberInput(attrs={'class': 'form-control mb-2', 'placeholder': 'Discount'}),
            'date': forms.DateTimeInput(
                attrs={'class': 'form-control mb-2', 'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M'
            ),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control mb-2'}),
            'price': forms.NumberInput(attrs={'class': 'form-control mb-2', 'placeholder': 'Price'}),
            'participants': forms.NumberInput(attrs={'class': 'form-control mb-2', 'placeholder': 'Participants'}),
        }
