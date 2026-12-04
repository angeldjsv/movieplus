"""TMDB adapter: fixed hosts, bounded responses and server-only credentials."""
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile


class PosterError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise PosterError('El proveedor devolvió una redirección inesperada.')


def configured():
    return bool(getattr(settings, 'TMDB_READ_ACCESS_TOKEN', ''))


def api(path, params=None):
    if not configured():
        raise PosterError('La conexión con TMDB todavía no está configurada.')
    token = settings.TMDB_READ_ACCESS_TOKEN
    request = Request('https://api.themoviedb.org/3/' + path + '?' + urlencode(params or {}),
                      headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/json'})
    try:
        with build_opener(NoRedirect).open(request, timeout=8) as response:
            content = response.read(1024 * 1024 + 1)
        if len(content) > 1024 * 1024:
            raise PosterError('La respuesta del proveedor es demasiado grande.')
        result = json.loads(content)
        if not isinstance(result, dict):
            raise PosterError('El proveedor devolvió una respuesta inesperada.')
        return result
    except HTTPError as error:
        if error.code in (401, 403):
            raise PosterError('TMDB rechazó el token. Revisa la configuración del servidor.') from None
        raise PosterError('TMDB no pudo atender la solicitud. Inténtalo más tarde.') from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise PosterError('No se pudo conectar con TMDB. Puedes subir el póster manualmente.') from None


def image_url(path):
    if not isinstance(path, str) or not re.fullmatch(r'/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp)', path, re.IGNORECASE):
        raise PosterError('El proveedor no devolvió una ruta de imagen válida.')
    return 'https://image.tmdb.org/t/p/w500' + path


def search(title, year=None):
    params = {'query': title[:100], 'language': 'es-ES', 'include_adult': 'false'}
    if year:
        params['year'] = year
    rows = api('search/movie', params).get('results', [])
    candidates = []
    for row in rows[:12]:
        if not row.get('poster_path'):
            continue
        try:
            url = image_url(row['poster_path'])
            tmdb_id = int(row['id'])
        except (PosterError, KeyError, ValueError, TypeError):
            continue
        candidates.append({'id': tmdb_id, 'title': row.get('title', ''),
                           'year': str(row.get('release_date', ''))[:4], 'url': url})
    return candidates


def download(tmdb_id):
    details = api('movie/' + str(int(tmdb_id)), {'language': 'es-ES'})
    url = image_url(details.get('poster_path'))
    try:
        with build_opener(NoRedirect).open(Request(url), timeout=8) as response:
            content = response.read(5 * 1024 * 1024 + 1)
    except (URLError, TimeoutError, OSError):
        raise PosterError('No se pudo descargar el póster. Inténtalo de nuevo.') from None
    if len(content) > 5 * 1024 * 1024:
        raise PosterError('La imagen supera el límite de 5 MB.')
    return SimpleUploadedFile(f'tmdb-{int(tmdb_id)}.' + url.rsplit('.', 1)[1].lower(), content)
