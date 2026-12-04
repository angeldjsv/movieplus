"""Run from the same terminal/environment that launches the Django server."""
from datetime import datetime
import ssl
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

    def handle(self, *args, **options):
        ready = poster_provider.configured()
        self.stdout.write('Token configurado en esta terminal: ' + ('sí' if ready else 'no'))
        self.stdout.write('Verificación HTTPS: ' + poster_provider.tls_backend_name())
        self.stdout.write('Fecha y hora del equipo: ' + datetime.now().astimezone().isoformat(timespec='seconds'))
        if not ready:
            self.stdout.write('Usa la misma terminal donde configuraste el token y arrancaste MoviePlus.')
            return
        try:
            poster_provider.api('configuration')
        except poster_provider.PosterError as error:
            self.stdout.write('Resultado: ' + str(error))
            for line in certificate_details(error):
                self.stdout.write(line)
        else:
            self.stdout.write('Resultado: conexión HTTPS y autenticación correctas con la API de TMDB.')
