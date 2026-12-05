"""Resumable, owner-scoped TMDB import; verified images and no fabricated reviews."""
from datetime import timedelta
import unicodedata
import uuid

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from . import poster_provider
from .admin_forms import PeliculaAdminForm
from .models import Pelicula, TMDBImportJob


GENRES = {28:'accion',12:'aventura',16:'animacion',35:'comedia',80:'crimen',99:'documental',
          18:'drama',10751:'aventura',14:'fantasia',36:'historia',27:'terror',10402:'musical',
          9648:'misterio',10749:'romance',878:'ciencia_ficcion',53:'suspenso',10752:'guerra',37:'western'}


def title_key(title):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(title)).casefold() if c.isalnum())


def existing_keys():
    rows = list(Pelicula.objects.values_list('tmdb_id', 'titulo', 'anio_lanzamiento'))
    return {row[0] for row in rows if row[0]}, {(title_key(row[1]), row[2]) for row in rows}


def candidate(row):
    try:
        ident = int(row['id'])
        released = str(row['release_date'])
        year = int(released[:4])
        title = str(row['title']).strip()
        image = poster_provider.image_url(row['poster_path'])
        if ident < 1 or not title or len(title) > 100 or not row.get('overview') or row.get('adult') or not 1850 <= year <= timezone.now().year or released > timezone.now().date().isoformat():
            return None
        return {'id': ident, 'title': title, 'year': year,
                'original_title': str(row.get('original_title', title)), 'image': image}
    except (KeyError, ValueError, TypeError, poster_provider.PosterError):
        return None


def prepare(owner, quantity=50, source='mixed'):
    if source not in {'mixed', 'popular', 'top_rated'} or not 1 <= quantity <= 500:
        raise ValueError('Elige una selección válida y una cantidad entre 1 y 500.')
    target = Pelicula.objects.count() + quantity
    pool_size = quantity + max(10, quantity // 5)
    ids, keys = existing_keys()
    seen, rows = set(ids), []
    for page in range(1, 41):
        sorting = 'vote_average.desc' if source == 'top_rated' or source == 'mixed' and page % 2 == 0 else 'popularity.desc'
        remote_page = (page + 1) // 2 if source == 'mixed' else page
        result = poster_provider.api('discover/movie', {
            'language': 'es-ES', 'include_adult': 'false', 'include_video': 'false',
            'sort_by': sorting, 'vote_count.gte': 500 if sorting == 'vote_average.desc' else 50,
            'primary_release_date.lte': timezone.now().date().isoformat(), 'page': remote_page,
        })
        received = result.get('results', [])
        if not isinstance(received, list):
            raise poster_provider.PosterError('TMDB devolvió una selección no válida.')
        for row in received:
            item = candidate(row) if isinstance(row, dict) else None
            if not item or item['id'] in seen:
                continue
            seen.add(item['id'])
            aliases = {(title_key(item[name]), item['year']) for name in ['title', 'original_title']}
            if aliases & keys:
                continue
            rows.append(item)
            keys.update(aliases)
            if len(rows) >= pool_size:
                break
        if len(rows) >= pool_size or not received:
            break
    if not rows:
        raise ValueError('No se encontraron nuevas películas con ficha y portada. Prueba otra selección.')
    return TMDBImportJob.objects.create(owner=owner, target=target, quantity=quantity, source=source, candidates=rows)


def duplicate(ident, titles, year, link=False):
    if Pelicula.objects.filter(tmdb_id=ident).exists():
        return True
    keys = {title_key(title) for title in titles}
    matches = [movie for movie in Pelicula.objects.filter(anio_lanzamiento=year).only('pk', 'titulo', 'tmdb_id') if title_key(movie.titulo) in keys]
    if link and len(matches) == 1 and matches[0].tmdb_id is None:
        # Remember an unambiguous existing match without changing its editorial fields.
        try:
            with transaction.atomic():
                Pelicula.objects.filter(pk=matches[0].pk, tmdb_id__isnull=True).update(tmdb_id=ident)
        except IntegrityError:
            pass
    return bool(matches)


def import_one(item):
    if duplicate(item['id'], [item['title'], item.get('original_title', '')], item['year']):
        return 'skipped'
    details = poster_provider.api('movie/' + str(item['id']), {'language':'es-ES', 'append_to_response':'credits,alternative_titles'})
    if details.get('id') != item['id'] or details.get('adult'):
        raise ValueError('La ficha devuelta no corresponde a la película seleccionada.')
    year = int(str(details.get('release_date', ''))[:4])
    if str(details.get('release_date', '')) > timezone.now().date().isoformat():
        raise ValueError('La película todavía no se ha estrenado.')
    title = str(details.get('title', '')).strip()
    crew = details.get('credits', {}).get('crew', [])
    directors = ', '.join(dict.fromkeys(str(person['name']) for person in crew if person.get('job') == 'Director' and person.get('name')))
    genre = next((GENRES[genre['id']] for genre in details.get('genres', []) if genre.get('id') in GENRES), 'otro')
    data = {'titulo': title, 'anio_lanzamiento': year, 'descripcion': details.get('overview', ''),
            'director': directors or 'Desconocido', 'genero': genre}
    titles = [title, details.get('original_title', ''), item['title']]
    titles.extend(row.get('title', '') for row in details.get('alternative_titles', {}).get('titles', []) if isinstance(row, dict))
    if duplicate(item['id'], titles, year, link=True):
        return 'skipped'
    # Validate metadata before downloading image bytes.
    metadata = PeliculaAdminForm(data)
    if not metadata.is_valid():
        raise ValueError('La ficha no cumple los campos del catálogo: ' + ', '.join(metadata.errors))
    poster = poster_provider.download_poster(details.get('poster_path'), item['id'])
    form = PeliculaAdminForm(data, {'imagen': poster})
    if not form.is_valid():
        raise ValueError('La portada o la ficha no cumplen los requisitos: ' + ', '.join(form.errors))
    movie = form.save(commit=False)
    movie.tmdb_id = item['id']
    try:
        with transaction.atomic():
            if duplicate(item['id'], titles, year, link=True):
                return 'skipped'
            movie.save()
    except IntegrityError:
        if movie.imagen and movie.imagen._committed:
            movie.imagen.delete(save=False)
        if Pelicula.objects.filter(tmdb_id=item['id']).exists():
            return 'skipped'
        raise
    return 'added'


def goal_reached(job):
    # Older saved jobs retain their original total-catalogue goal.
    return job.added >= job.quantity if job.quantity is not None else Pelicula.objects.count() >= job.target


def progress(job):
    count = Pelicula.objects.count()
    completed = job.added if job.quantity is not None else count
    goal = job.quantity if job.quantity is not None else job.target
    return {'cursor':job.cursor, 'candidates':len(job.candidates), 'added':job.added,
            'skipped':job.skipped, 'failed':job.failed, 'target':job.target, 'count':count,
            'quantity':job.quantity, 'completed':completed, 'goal':goal,
            'done':job.state == 'done', 'paused':job.state == 'paused',
            'error':job.last_error, 'reached':completed >= goal}


def step(job):
    if job.state == 'done':
        return progress(job)
    now, lease = timezone.now(), uuid.uuid4().hex
    claimed = (TMDBImportJob.objects.filter(pk=job.pk, cursor=job.cursor)
               .filter(Q(lease_until__isnull=True) | Q(lease_until__lt=now))
               .update(lease_token=lease, lease_until=now+timedelta(seconds=90), state='running'))
    if not claimed:
        return {**progress(job), 'busy':True}
    updates = {'lease_token':'', 'lease_until':None, 'updated_at':timezone.now()}
    title = ''
    try:
        if goal_reached(job) or job.cursor >= len(job.candidates):
            updates.update(state='done', last_error='')
        else:
            item = job.candidates[job.cursor]
            title = item['title']
            result = import_one(item)
            updates.update(cursor=job.cursor+1, last_error='', **{result:getattr(job,result)+1})
    except poster_provider.PosterError as error:
        message = str(error)
        transient = any(code in message for code in ['HTTP_401','HTTP_403','HTTP_429','HTTP_5','TLS_', '[DNS]', '[TIMEOUT]', '[NETWORK', '[CONNECTION', 'IMAGE_HTTP_5'])
        if transient:
            updates.update(state='paused', last_error=message[:500])
        else:
            updates.update(cursor=job.cursor+1, failed=job.failed+1, last_error=message[:500])
    except (ValueError, TypeError, KeyError) as error:
        updates.update(cursor=job.cursor+1, failed=job.failed+1, last_error='Ficha omitida: ' + str(error)[:450])
    except Exception:
        # Preserve the cursor for a safe retry after storage/database problems.
        TMDBImportJob.objects.filter(pk=job.pk, lease_token=lease).update(
            **updates, state='paused', last_error='No se pudo guardar la película. Revisa almacenamiento y conexión antes de reanudar.')
        raise
    TMDBImportJob.objects.filter(pk=job.pk, lease_token=lease).update(**updates)
    job.refresh_from_db()
    if job.state != 'paused' and (goal_reached(job) or job.cursor >= len(job.candidates)):
        job.state = 'done'
        job.save(update_fields=['state', 'updated_at'])
    return {**progress(job), 'title':title}
