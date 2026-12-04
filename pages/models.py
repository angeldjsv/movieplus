from django.db import models
from django.db.models import Avg
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.templatetags.static import static
from .ratings import calcular_estrellas
from .validators import validate_release_year

class Pelicula(models.Model):
    GENEROS_CHOICES = [
        ('accion', 'Acción'),
        ('animacion', 'Animación'),
        ('aventura', 'Aventura'),
        ('biografia', 'Biografía'),
        ('ciencia_ficcion', 'Ciencia Ficción'),
        ('comedia', 'Comedia'),
        ('crimen', 'Crimen'),
        ('deporte', 'Deporte'),
        ('documental', 'Documental'),
        ('drama', 'Drama'),
        ('fantasia', 'Fantasía'),
        ('guerra', 'Guerra'),
        ('historia', 'Historia'),
        ('misterio', 'Misterio'),
        ('musical', 'Musical'),
        ('romance', 'Romance'),
        ('superheroes', 'Superhéroes'),
        ('suspenso', 'Suspenso'),
        ('terror', 'Terror'),
        ('thriller', 'Thriller'),
        ('western', 'Western'),

        # Aca podemos seguir añadiendo géneros

        ('otro', 'Otro'),
    ]

    titulo = models.CharField(max_length=100)
    imagen = models.ImageField(upload_to='peliculas/', blank=True, null=True)
    descripcion = models.TextField()
    anio_lanzamiento = models.IntegerField(
        default=2000,
        validators=[
            MinValueValidator(1850),
            validate_release_year
        ]
    )
    director = models.CharField(max_length=100, default='Desconocido')
    genero = models.CharField(max_length=20, choices=GENEROS_CHOICES, default='otro')
    puntuacion = models.DecimalField(
        max_digits=3, 
        decimal_places=1,
        validators=[MinValueValidator(0.5), MaxValueValidator(5.0)],
        default=3.0,
    )

    def __str__(self):
        return self.titulo

    @property
    def poster_url(self):
        if self.imagen and self.imagen.storage.exists(self.imagen.name):
            return self.imagen.url
        return static('img/poster-placeholder.svg')

    @property
    def promedio_rating(self):
        promedio = self._rating if hasattr(self, '_rating') else self.reviews.aggregate(promedio=Avg('rating'))['promedio']
        return round(promedio, 1) if promedio is not None else 0
    
    @property
    def estrellas_completas(self):
        return calcular_estrellas(self.promedio_rating)[0]

    @property
    def media_estrella(self):
        return calcular_estrellas(self.promedio_rating)[1]

    @property
    def estrellas_vacias(self):
        return calcular_estrellas(self.promedio_rating)[2]
    
    @property
    def total_reviews(self):
        return self._review_count if hasattr(self, '_review_count') else self.reviews.count()


    
class Profile(models.Model):
    @property
    def avatar_url(self):
        if self.avatar and self.avatar.storage.exists(self.avatar.name):
            return self.avatar.url
        return static('img/default-avatar.jpg')

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    avatar = models.ImageField(upload_to='avatars/', default='avatars/default.jpg', blank=True, null=True)
    bio = models.TextField(blank=True)

    def __str__(self):
        return f"Perfil de {self.user.username}"

class Review(models.Model):
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['pelicula', 'user'], name='one_review_per_user_movie'),
            models.CheckConstraint(condition=models.Q(rating__gte=0.5, rating__lte=5),
                                   name='review_rating_range'),
        ]

    pelicula = models.ForeignKey(Pelicula, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.DecimalField(
        max_digits=2, 
        decimal_places=1,
        validators=[MinValueValidator(0.5), MaxValueValidator(5.0)]
    )
    comentario = models.TextField(blank=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review de {self.user.username} sobre {self.pelicula.titulo} - Rating: ⭐{self.rating}"

# Create your models here.
