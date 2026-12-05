"""Run from the same terminal/environment that launches the Django server."""
from datetime import datetime
import ssl
import hashlib
import tempfile
from pathlib import Path
from contextlib import nullcontext
from unittest.mock import patch
from django.conf import settings
from django.core.management.base import BaseCommand
from pages import poster_provider


def certificate_details(error):
    """Read structured SSL diagnostics, never arbitrary exception/request text."""
    seen = set()
    for _ in range(8):
        if not isinstance(error, BaseException) or id(error) in seen:
            break
        seen.add(id(error))
        if isinstance(error, ssl.SSLCertVerificationError):
            code = getattr(error, 'verify_code', None)
            message = getattr(error, 'verify_message', None)
            lines = []
            if isinstance(code, int):
                value = f'{code} (0x{code:08X})' if code > 0xFFFF else str(code)
                lines.append('Código del certificado: ' + value)
            if isinstance(message, str):
                token = getattr(settings, 'TMDB_READ_ACCESS_TOKEN', '').strip()
                if token:
                    message = message.replace(token, '[oculto]')
                message = ' '.join(''.join(c if c.isprintable() else ' ' for c in message).split())
                if message:
                    lines.append('Motivo del certificado: ' + message[:400])
            return lines
        reason = getattr(error, 'reason', None)
        error = reason if isinstance(reason, BaseException) else error.__cause__ or error.__context__
    return []


class Command(BaseCommand):
    help = 'Check TMDB configuration/connectivity without displaying the private token.'

    def add_arguments(self, parser):
        parser.add_argument('--certificates', action='store_true', help='Show public certificate identities without bypassing verification.')

    def handle(self, *args, **options):
        ready = poster_provider.configured()
        self.stdout.write('Token configurado en esta terminal: ' + ('sí' if ready else 'no'))
        self.stdout.write('Verificación HTTPS: ' + poster_provider.tls_backend_name())
        self.stdout.write('Fecha y hora del equipo: ' + datetime.now().astimezone().isoformat(timespec='seconds'))
        if not ready:
            self.stdout.write('Usa la misma terminal donde configuraste el token y arrancaste MoviePlus.')
            return
        captured = []
        inspection = nullcontext()
        if options.get('certificates') and poster_provider.truststore:
            from truststore import _api
            original = _api._verify_peercerts_impl

            def inspect(context, chain, server_hostname=None):
                captured.extend(chain)
                return original(context, chain, server_hostname=server_hostname)

            inspection = patch.object(_api, '_verify_peercerts_impl', inspect)
        try:
            with inspection:
                poster_provider.api('configuration')
        except poster_provider.PosterError as error:
            self.stdout.write('Resultado: ' + str(error))
            for line in certificate_details(error):
                self.stdout.write(line)
        else:
            self.stdout.write('Resultado: conexión HTTPS y autenticación correctas con la API de TMDB.')
        if options.get('certificates'):
            self.stdout.write('Certificados recibidos: ' + str(len(captured)))
            for index, der in enumerate(captured, 1):
                self.stdout.write('Certificado ' + str(index) + ' SHA256: ' + hashlib.sha256(der).hexdigest())
                with tempfile.TemporaryDirectory(prefix='movieplus-cert-') as directory:
                    filename = Path(directory) / 'peer.pem'
                    filename.write_text(ssl.DER_cert_to_PEM_cert(der), encoding='ascii')
                    details = ssl._ssl._test_decode_cert(str(filename))
                for field in ('subject', 'issuer'):
                    names = ', '.join(value for group in details.get(field, ()) for name, value in group if name in ('commonName', 'organizationName'))
                    self.stdout.write(field + ': ' + names)
