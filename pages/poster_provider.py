"""TMDB adapter: fixed hosts, bounded responses and server-only credentials."""
import json
import re
import socket
import ssl
import errno
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile

try:
    import truststore
except ImportError:
    truststore = None


class PosterError(Exception):
    pass


def connection_message(error, target='la API de TMDB'):
    """Classify failures without echoing URLs, headers, tokens or proxy credentials."""
    reason = getattr(error, 'reason', error)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return f'No se pudo verificar el certificado HTTPS de {target}. [TLS_CERTIFICATE]'
    if isinstance(reason, ssl.SSLError):
        return f'Falló la conexión segura con {target}. [TLS_CONNECTION]'
    if isinstance(reason, socket.gaierror):
        return f'No se pudo resolver el nombre del servidor de {target}. [DNS]'
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return f'El servidor de {target} no respondió dentro del tiempo de espera. [TIMEOUT]'
    code = getattr(reason, 'winerror', None) or getattr(reason, 'errno', None)
    if code in (10013, errno.EACCES, errno.EPERM):
        return f'El sistema impidió que Python accediera a la red para conectar con {target}. [NETWORK_PERMISSION]'
    if code in (10061, errno.ECONNREFUSED):
        return f'La conexión con {target} fue rechazada. [CONNECTION_REFUSED]'
    if code in (10054, errno.ECONNRESET):
        return f'La conexión con {target} se interrumpió. [CONNECTION_RESET]'
    return f'No se pudo establecer la conexión con {target}. [NETWORK]'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise PosterError('El proveedor devolvió una redirección inesperada.')


def tls_context():
    ca_bundle = getattr(settings, 'TMDB_CA_BUNDLE', '')
    if ca_bundle:
        # A scoped CA bundle avoids changing the Windows certificate store.
        # Certificate-chain and hostname verification remain mandatory.
        if truststore:
            context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.load_verify_locations(cafile=ca_bundle)
            context.verify_mode = ssl.CERT_REQUIRED
            context.check_hostname = True
            return context
        return ssl.create_default_context(cafile=ca_bundle)
    # Native trust uses Windows CryptoAPI, including system-managed chain building.
    # The standard-library fallback remains verified while dependencies are installed.
    context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT) if truststore else ssl.create_default_context()
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    return context


def https_opener():
    return build_opener(HTTPSHandler(context=tls_context()), NoRedirect)


def tls_backend_name():
    if getattr(settings, 'TMDB_CA_BUNDLE', ''):
        return 'paquete CA configurado para TMDB (HTTPS verificado)'
    return 'certificados del sistema (truststore)' if truststore else 'SSL estándar de Python; truststore no está instalado'


def configured():
    return bool(getattr(settings, 'TMDB_READ_ACCESS_TOKEN', ''))


def api(path, params=None):
    if not configured():
        raise PosterError('La conexión con TMDB todavía no está configurada.')
    token = settings.TMDB_READ_ACCESS_TOKEN.strip()
    if token.lower().startswith('bearer ') or '\n' in token or '\r' in token:
        raise PosterError('Introduce solo el token de lectura, sin el prefijo Bearer ni saltos de línea. [TOKEN_FORMAT]')
    request = Request('https://api.themoviedb.org/3/' + path + '?' + urlencode(params or {}),
                      headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/json'})
    try:
        with https_opener().open(request, timeout=8) as response:
            content = response.read(1024 * 1024 + 1)
        if len(content) > 1024 * 1024:
            raise PosterError('La respuesta del proveedor es demasiado grande.')
        result = json.loads(content)
        if not isinstance(result, dict):
            raise PosterError('El proveedor devolvió una respuesta inesperada.')
        return result
    except HTTPError as error:
        if error.code == 401:
            raise PosterError('TMDB rechazó la autenticación. Revisa que utilizas el token de lectura. [HTTP_401]') from None
        if error.code == 403:
            raise PosterError('TMDB o un intermediario rechazó el acceso. [HTTP_403]') from None
        if error.code == 429:
            raise PosterError('TMDB recibió demasiadas solicitudes. Espera antes de intentarlo de nuevo. [HTTP_429]') from None
        raise PosterError(f'TMDB no pudo atender la solicitud. [HTTP_{error.code}]') from None
    except json.JSONDecodeError:
        raise PosterError('La respuesta recibida no tiene el formato JSON esperado de TMDB. [RESPONSE_FORMAT]') from None
    except (URLError, TimeoutError, OSError) as error:
        raise PosterError(connection_message(error)) from None
    except ValueError:
        raise PosterError('Revisa el formato del token de lectura. [TOKEN_FORMAT]') from None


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
    return download_poster(details.get('poster_path'), tmdb_id)


def download_poster(path, tmdb_id):
    """Download a validated TMDB path when metadata has already been fetched."""
    url = image_url(path)
    try:
        with https_opener().open(Request(url), timeout=8) as response:
            content = response.read(5 * 1024 * 1024 + 1)
    except HTTPError as error:
        raise PosterError(f'El servidor de imágenes rechazó la descarga. [IMAGE_HTTP_{error.code}]') from None
    except (URLError, TimeoutError, OSError) as error:
        raise PosterError(connection_message(error, 'el servidor de imágenes de TMDB')) from None
    if len(content) > 5 * 1024 * 1024:
        raise PosterError('La imagen supera el límite de 5 MB.')
    return SimpleUploadedFile(f'tmdb-{int(tmdb_id)}.' + url.rsplit('.', 1)[1].lower(), content)
