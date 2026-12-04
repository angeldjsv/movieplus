from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django import forms
from .models import Profile, Review

class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['avatar', 'bio']
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 4}),
        }

class ReviewForm(forms.ModelForm):
    def clean_rating(self):
        rating = self.cleaned_data['rating']
        if rating * 2 != int(rating * 2):
            raise forms.ValidationError('Elige una puntuación en pasos de media estrella.')
        return rating

    class Meta:
        model = Review
        fields = ['comentario', 'rating']
        widgets = {
            'comentario': forms.Textarea(attrs={
                'class': 'form-control bg-dark text-light border border-secondary rounded-3',
                'placeholder': 'Escribe tu opinión sobre la película...',
                'rows': 4,
                'style': 'resize:none; font-size:15px;'
            }),
            'rating': forms.Select(attrs={
                'class': 'form-select bg-dark text-light border border-secondary rounded-3',
                'style': 'font-size:15px;', 'data-star-rating': 'true'
            }, choices=[('', 'Elige una puntuación')] + [(x / 2, f"{x / 2} ⭐") for x in range(1, 11)])
        }

class RegistroForm(UserCreationForm):
    username = forms.CharField(label="Nombre de usuario")
    password1 = forms.CharField(label="Contraseña", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirmar contraseña", widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ("username", "password1", "password2")




