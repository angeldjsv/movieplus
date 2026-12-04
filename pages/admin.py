from django.contrib import admin
from .models import Pelicula, Profile, Review

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['pelicula', 'user', 'rating', 'fecha_creacion']
    list_filter = ['rating']
    search_fields = ['pelicula__titulo', 'user__username', 'comentario']

admin.site.register(Pelicula)

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'avatar']
    fields = ['user', 'avatar', 'bio']


# Register your models here.


