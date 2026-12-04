from django.contrib import admin, messages
from django.db.models import Avg, Count
from django.utils.html import format_html
from django.templatetags.static import static
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path
from .catalog_import import preview_csv, apply_rows
from .admin_forms import PeliculaAdminForm
from .models import Pelicula, Profile, Review

admin.site.site_header = 'MoviePlus · Administración'
admin.site.site_title = 'MoviePlus'
admin.site.index_title = 'Gestiona el catálogo y la comunidad'

@admin.register(Pelicula)
class PeliculaAdmin(admin.ModelAdmin):
    def get_urls(self):
        return [path('import-csv/', self.admin_site.admin_view(self.import_csv), name='pages_pelicula_import_csv')] + super().get_urls()

    def import_csv(self, request):
        if not self.has_add_permission(request):
            raise PermissionDenied
        context = {**self.admin_site.each_context(request), 'opts': self.model._meta, 'title': 'Importar películas'}
        if request.method == 'POST':
            try:
                if request.POST.get('confirmation'):
                    rows = signing.loads(request.POST['confirmation'], salt='movieplus-import', max_age=1800)
                    created = apply_rows(rows)
                    self.message_user(request, f'Importación completada: {created} películas añadidas.', messages.SUCCESS)
                    return redirect('admin:pages_pelicula_changelist')
                uploaded = request.FILES.get('csv')
                if not uploaded:
                    raise ValueError('Selecciona un archivo CSV.')
                rows, skipped, errors = preview_csv(uploaded.read(512 * 1024 + 1))
                context.update(rows=rows, skipped=skipped, errors=errors)
                if rows and not errors:
                    context['token'] = signing.dumps(rows, salt='movieplus-import', compress=True)
            except (ValueError, signing.BadSignature) as error:
                context['error'] = str(error) if isinstance(error, ValueError) else 'La confirmación expiró o no es válida. Previsualiza el CSV de nuevo.'
        return TemplateResponse(request, 'admin/pages/pelicula/import_csv.html', context)

    form = PeliculaAdminForm
    list_display = ['titulo', 'anio_lanzamiento', 'genero', 'director', 'poster_status', 'community_rating', 'review_count']
    search_fields = ['titulo', 'director']
    list_filter = ['genero', 'anio_lanzamiento']
    ordering = ['titulo', 'pk']
    list_per_page = 25
    readonly_fields = ['poster_preview', 'community_rating', 'review_count']
    fieldsets = [
        ('Ficha de la película', {'fields': ['titulo', ('anio_lanzamiento', 'genero'), 'director', 'descripcion'],
         'description': 'Comprueba el título, el año y el director antes de guardar. Evita duplicar una película existente.'}),
        ('Póster', {'fields': ['imagen', 'poster_preview'],
         'description': 'Recomendado: 600 × 900 px, vertical, proporción 2:3. JPG, PNG o WebP; máximo 5 MB. No añadas marcos ni estires la imagen.'}),
        ('Valoraciones de la comunidad', {'fields': ['community_rating', 'review_count'],
         'description': 'Se calculan a partir de las reseñas. No se modifican manualmente.'}),
    ]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_rating=Avg('reviews__rating'), _review_count=Count('reviews'))

    @admin.display(description='Póster')
    def poster_status(self, obj):
        return 'Cargado' if obj.imagen else 'Sin póster'

    @admin.display(description='Promedio', ordering='_rating')
    def community_rating(self, obj):
        return f'{obj.promedio_rating} / 5' if obj and obj.pk and obj.total_reviews else 'Sin reseñas'

    @admin.display(description='Reseñas', ordering='_review_count')
    def review_count(self, obj):
        return obj.total_reviews if obj and obj.pk else 0

    @admin.display(description='Vista previa')
    def poster_preview(self, obj):
        return format_html('<div><img id="poster-preview" src="{}" alt="Vista previa del póster" style="width:160px;aspect-ratio:2/3;object-fit:contain;background:#14231e"><p id="poster-feedback" role="status">La vista previa se actualiza al seleccionar un archivo.</p></div>', obj.poster_url if obj else static('img/poster-placeholder.svg'))

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if 'imagen' in form.changed_data and obj.imagen:
            width, height = obj.imagen.width, obj.imagen.height
            if abs(width / height - 2 / 3) > 0.06:
                self.message_user(request, 'Póster guardado. Para un acabado uniforme recomendamos una proporción 2:3, por ejemplo 600 × 900 px.', messages.WARNING)

    class Media:
        js = ['js/admin-poster.js']

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['pelicula', 'user', 'rating', 'fecha_creacion']
    list_filter = ['rating', 'fecha_creacion']
    search_fields = ['pelicula__titulo', 'user__username', 'comentario']
    list_select_related = ['pelicula', 'user']
    autocomplete_fields = ['pelicula', 'user']
    readonly_fields = ['fecha_creacion']

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'avatar']
    search_fields = ['user__username']
    list_select_related = ['user']
    fields = ['user', 'avatar', 'bio']
