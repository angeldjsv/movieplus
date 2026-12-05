from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_http_methods

from .library_forms import LibraryEntryForm, WatchlistForm
from .models import LibraryEntry, Pelicula, Profile, Watchlist
from .pagination import pagination_context


@login_required
def library(request, list_id=None):
    selected = Watchlist.objects.filter(user=request.user, pk=list_id).first() if list_id else None
    if list_id and selected is None:
        return render(request, '404.html', status=404)
    all_entries = LibraryEntry.objects.filter(user=request.user)
    entries = all_entries.select_related('pelicula').prefetch_related('watchlists')
    if selected:
        entries = entries.filter(watchlists=selected)
    selection_counts = entries.aggregate(
        total=Count('pk'), watchlist=Count('pk', filter=Q(status='watchlist')),
        watched=Count('pk', filter=Q(status='watched')), favorite=Count('pk', filter=Q(favorite=True)),
    )
    query = request.GET.get('q', '').strip()[:100]
    status = request.GET.get('status', '')
    genre = request.GET.get('genero', '')
    favorite = request.GET.get('favorite') == '1'
    order = request.GET.get('orden', 'recent')
    if query:
        entries = entries.filter(Q(pelicula__titulo__icontains=query) | Q(pelicula__director__icontains=query))
    if status in LibraryEntry.Status.values:
        entries = entries.filter(status=status)
    if favorite:
        entries = entries.filter(favorite=True)
    if genre in dict(Pelicula.GENEROS_CHOICES):
        entries = entries.filter(pelicula__genero=genre)
    ordering = {'title': 'pelicula__titulo', 'year': '-pelicula__anio_lanzamiento'}.get(order, '-created_at')
    page = Paginator(entries.order_by(ordering, '-pk'), 12).get_page(request.GET.get('page'))
    counts = all_entries.aggregate(
        total=Count('pk'), watchlist=Count('pk', filter=Q(status='watchlist')),
        watched=Count('pk', filter=Q(status='watched')), favorite=Count('pk', filter=Q(favorite=True)),
    )
    params = request.GET.copy()
    for key in ('status', 'favorite', 'page'):
        params.pop(key, None)
    tabs = []
    for value, label, count in [('', 'Todas', selection_counts['total']),
                                ('watchlist', 'Por ver', selection_counts['watchlist']),
                                ('watched', 'Vistas', selection_counts['watched']),
                                ('favorite', 'Favoritas', selection_counts['favorite'])]:
        tab_params = params.copy()
        if value == 'favorite':
            tab_params['favorite'] = '1'
        elif value:
            tab_params['status'] = value
        tabs.append({'label': label, 'count': count,
                     'active': favorite if value == 'favorite' else not favorite and status == value,
                     'url': request.path + ('?' + tab_params.urlencode() if tab_params else '')})
    profile, _ = Profile.objects.select_related('user').get_or_create(user=request.user)
    context = pagination_context(request, page)
    context.update(entries=page, counts=counts, selected_list=selected, query=query,
                   selected_status=status, selected_genre=genre, favorite_only=favorite, selected_order=order,
                   generos=Pelicula.GENEROS_CHOICES, perfil=profile, library_tabs=tabs,
                   watchlists=Watchlist.objects.filter(user=request.user).annotate(movie_count=Count('entries')))
    return render(request, 'library/index.html', context)


@login_required
@require_POST
def save_movie(request, pk):
    movie = get_object_or_404(Pelicula, pk=pk)
    form = LibraryEntryForm(request.POST, user=request.user)
    if not form.is_valid():
        from .views import movie_detail_context
        context = movie_detail_context(request, movie)
        context['library_form'] = form
        return render(request, 'pelicula_detail.html', context, status=400)
    data = form.cleaned_data
    with transaction.atomic():
        if data['status'] or data['favorite'] or data['watchlists']:
            entry, _ = LibraryEntry.objects.update_or_create(
                user=request.user, pelicula=movie,
                defaults={'status': data['status'], 'favorite': data['favorite']},
            )
            entry.watchlists.set(data['watchlists'])
            messages.success(request, 'Película guardada en tu biblioteca.')
        else:
            LibraryEntry.objects.filter(user=request.user, pelicula=movie).delete()
            messages.success(request, 'Película retirada de tu biblioteca.')
    return redirect(reverse('pelicula_detail', args=[pk]) + '#library-controls')


@login_required
@require_POST
def remove_movie(request, pk):
    entry = get_object_or_404(LibraryEntry, pk=pk, user=request.user)
    entry.delete()
    messages.success(request, 'Película retirada de tu biblioteca y tus listas. Tu reseña se conserva.')
    return redirect('library')


@login_required
@require_http_methods(['GET', 'POST'])
def edit_list(request, list_id=None):
    watchlist = get_object_or_404(Watchlist, pk=list_id, user=request.user) if list_id else None
    movie_id = request.POST.get('movie', '') if request.method == 'POST' and list_id is None else ''
    movie = get_object_or_404(Pelicula, pk=int(movie_id)) if movie_id.isdigit() else None
    form = WatchlistForm(request.POST if request.method == 'POST' else None,
                         instance=watchlist, user=request.user)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                saved = form.save(commit=False)
                saved.user = request.user
                saved.save()
                if movie:
                    entry, _ = LibraryEntry.objects.get_or_create(user=request.user, pelicula=movie)
                    saved.entries.add(entry)
        except IntegrityError:
            form.add_error('name', 'Ya tienes una lista con ese nombre.')
        else:
            if movie:
                messages.success(request, 'Lista creada y película añadida.')
                return redirect(reverse('pelicula_detail', args=[movie.pk]) + '#library-controls')
            messages.success(request, 'Tu lista está lista. Añade películas desde sus fichas.')
            return redirect('watchlist_detail', list_id=saved.pk)
    return render(request, 'library/list_form.html', {'form': form, 'watchlist': watchlist})


@login_required
@require_http_methods(['GET', 'POST'])
def delete_list(request, list_id):
    watchlist = get_object_or_404(Watchlist, pk=list_id, user=request.user)
    if request.method == 'POST':
        with transaction.atomic():
            watchlist.delete()
            LibraryEntry.objects.filter(user=request.user, status='', favorite=False, watchlists__isnull=True).delete()
        messages.success(request, 'Lista eliminada. Tus películas por ver, vistas y favoritas se conservan.')
        return redirect('library')
    return render(request, 'library/list_delete.html', {'watchlist': watchlist})
