"""MoviePlus editorial screens reuse the same validated forms as Django admin."""
from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from .admin_forms import PeliculaAdminForm
from .catalog_import import preview_csv, apply_rows
from .models import Pelicula
from .pagination import pagination_context
from . import poster_provider


def editorial(permission):
    def decorate(view):
        @login_required
        @wraps(view)
        def checked(request, *args, **kwargs):
            if not request.user.is_staff or not request.user.has_perm(permission):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return checked
    return decorate


@editorial('pages.change_pelicula')
def dashboard(request):
    query = request.GET.get('q', '').strip()[:100]
    movies = Pelicula.objects.all()
    total = movies.count()
    missing = movies.filter(Q(imagen='') | Q(imagen__isnull=True)).count()
    if request.GET.get('poster') == 'missing':
        movies = movies.filter(Q(imagen='') | Q(imagen__isnull=True))
    if query:
        movies = movies.filter(Q(titulo__icontains=query) | Q(director__icontains=query))
    page = Paginator(movies.order_by('titulo', 'pk'), 20).get_page(request.GET.get('page'))
    context = pagination_context(request, page)
    context.update(total=total, missing=missing, query=query, poster_ready=poster_provider.configured())
    return render(request, 'editor/dashboard.html', context)


def movie_form(request, movie=None):
    form = PeliculaAdminForm(request.POST if request.method == 'POST' else None,
                             request.FILES if request.method == 'POST' else None, instance=movie)
    if request.method == 'POST' and form.is_valid():
        saved = form.save()
        messages.success(request, 'La película se guardó correctamente.')
        return redirect('editor_edit' if request.user.has_perm('pages.change_pelicula') else 'pelicula_detail', pk=saved.pk)
    return render(request, 'editor/movie_form.html', {'form': form, 'movie': movie})


@editorial('pages.add_pelicula')
def add_movie(request):
    return movie_form(request)


@editorial('pages.change_pelicula')
def edit_movie(request, pk):
    return movie_form(request, get_object_or_404(Pelicula, pk=pk))


@editorial('pages.change_pelicula')
def posters(request, pk):
    movie = get_object_or_404(Pelicula, pk=pk)
    context = {'movie': movie, 'ready': poster_provider.configured(), 'query': request.GET.get('q', movie.titulo).strip()[:100]}
    try:
        if request.method == 'POST':
            tmdb_id = int(request.POST.get('tmdb_id', ''))
            if tmdb_id <= 0:
                raise ValueError
            uploaded = poster_provider.download(tmdb_id)
            data = {field: getattr(movie, field) for field in ['titulo', 'anio_lanzamiento', 'director', 'genero', 'descripcion']}
            form = PeliculaAdminForm(data, {'imagen': uploaded}, instance=movie)
            if not form.is_valid():
                raise poster_provider.PosterError('La imagen recibida no cumple los requisitos. Elige otra coincidencia o sube un archivo manualmente.')
            form.save()
            messages.success(request, 'Póster descargado y guardado. Los demás datos de la ficha se conservaron.')
            return redirect('editor_edit', pk=pk)
        if context['ready'] and request.GET.get('buscar'):
            context['candidates'] = poster_provider.search(context['query'], movie.anio_lanzamiento)
    except (ValueError, poster_provider.PosterError) as error:
        context['error'] = str(error) if isinstance(error, poster_provider.PosterError) else 'Selecciona una película válida.'
    return render(request, 'editor/posters.html', context)


@editorial('pages.add_pelicula')
def import_movies(request):
    context = {}
    if request.method == 'POST':
        try:
            if request.POST.get('confirmation'):
                rows = signing.loads(request.POST['confirmation'], salt='movieplus-import', max_age=1800)
                messages.success(request, f'Importación completada: {apply_rows(rows)} películas añadidas.')
                return redirect('editor_dashboard' if request.user.has_perm('pages.change_pelicula') else 'peliculas')
            uploaded = request.FILES.get('csv')
            if not uploaded:
                raise ValueError('Selecciona un archivo CSV.')
            rows, skipped, errors = preview_csv(uploaded.read(512 * 1024 + 1))
            context.update(rows=rows, skipped=skipped, errors=errors)
            if rows and not errors:
                context['token'] = signing.dumps(rows, salt='movieplus-import', compress=True)
        except (ValueError, signing.BadSignature) as error:
            context['error'] = str(error) if isinstance(error, ValueError) else 'La confirmación expiró o no es válida. Vuelve a previsualizar el archivo.'
    return render(request, 'editor/import_csv.html', context)
