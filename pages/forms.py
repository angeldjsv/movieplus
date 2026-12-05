from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django import forms
from .models import Profile, Review

class AvatarInput(forms.ClearableFileInput):
    template_name = 'widgets/avatar.html'

class ProfileForm(forms.ModelForm):
    email = forms.EmailField(label='Correo de recuperación', required=False,
                            help_text='Añade un correo para poder recuperar tu cuenta.')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial['email'] = self.instance.user.email
        self.fields['avatar'].label = 'Tu foto'
        self.fields['bio'].label = 'Sobre ti'

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if email and User.objects.filter(email__iexact=email).exclude(pk=self.instance.user_id).exists():
            raise forms.ValidationError('Este correo ya está asociado a una cuenta.')
        return email

    def save(self, commit=True):
        profile = super().save(commit=commit)
        if commit:
            profile.user.email = self.cleaned_data['email']
            profile.user.save(update_fields=['email'])
        return profile

    class Meta:
        model = Profile
        fields = ['avatar', 'bio', 'email']
        widgets = {
            'avatar': AvatarInput(attrs={'accept': 'image/*'}),
            'bio': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Qué cine te mueve, qué historias recuerdas, qué te gusta descubrir…'}),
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
    email = forms.EmailField(label="Correo electrónico", help_text="Lo utilizaremos para recuperar tu cuenta.")
    password1 = forms.CharField(label="Contraseña", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirmar contraseña", widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Este correo ya está asociado a una cuenta.')
        return email




