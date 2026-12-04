"""Editorial validation belongs to the administrative input form."""
from django import forms
from django.core.files.uploadedfile import UploadedFile
from .models import Pelicula


class PeliculaAdminForm(forms.ModelForm):
    class Meta:
        model = Pelicula
        fields = ['titulo', 'anio_lanzamiento', 'genero', 'director', 'descripcion', 'imagen']
        labels = {'titulo': 'Título', 'anio_lanzamiento': 'Año de estreno', 'genero': 'Género',
                  'descripcion': 'Sinopsis', 'imagen': 'Póster'}
        help_texts = {'imagen': '600 × 900 px recomendado; mínimo 300 × 450 px. JPG, PNG o WebP, hasta 5 MB. Es opcional: se mostrará una imagen de respaldo.',
                      'descripcion': 'Explica la premisa sin revelar el desenlace.',
                      'director': 'Escribe el nombre tal como aparecerá en la ficha.'}
        widgets = {'descripcion': forms.Textarea(attrs={'rows': 6, 'cols': 80}),
                   'imagen': forms.ClearableFileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'})}

    def clean_imagen(self):
        image = self.cleaned_data.get('imagen')
        if not isinstance(image, UploadedFile):
            return image
        if image.size > 5 * 1024 * 1024:
            raise forms.ValidationError('El póster no puede superar 5 MB.')
        if image.image.format not in {'JPEG', 'PNG', 'WEBP'}:
            raise forms.ValidationError('Utiliza una imagen JPG, PNG o WebP.')
        width, height = image.image.size
        if width < 300 or height < 450 or width >= height:
            raise forms.ValidationError('Sube un póster vertical de al menos 300 × 450 px. Recomendamos 600 × 900 px.')
        return image

    def clean(self):
        data = super().clean()
        title = ' '.join(data.get('titulo', '').split())
        data['titulo'] = title
        year = data.get('anio_lanzamiento')
        if title and year:
            existing = Pelicula.objects.filter(titulo__iexact=title, anio_lanzamiento=year)
            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                self.add_error('titulo', 'Ya existe una película con este título y año. Busca y edita su ficha.')
        return data
