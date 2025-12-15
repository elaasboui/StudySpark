from django import forms
from .models import Course

class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ['title', 'category', 'description', 'instructor', 'price', 'image', 'pdf']
        exclude = ['teacher']  # Exclude teacher since it's set in the view

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make description field larger
        self.fields['description'].widget = forms.Textarea(attrs={'rows': 6, 'id': 'id_description'})
