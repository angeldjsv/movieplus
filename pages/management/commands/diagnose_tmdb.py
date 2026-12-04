"""Run from the same terminal/environment that launches the Django server."""
from django.core.management.base import BaseCommand
from pages import poster_provider


class Command(BaseCommand):
    help = 'Check TMDB configuration/connectivity without displaying the private token.'

    def handle(self, *args, **options):
        ready = poster_provider.configured()
        self.stdout.write('Token configurado en esta terminal: ' + ('sí' if ready else 'no'))
        self.stdout.write('Verificación HTTPS: ' + poster_provider.tls_backend_name())
        if not ready:
            self.stdout.write('Usa la misma terminal donde configuraste el token y arrancaste MoviePlus.')
            return
        try:
            poster_provider.api('configuration')
        except poster_provider.PosterError as error:
            self.stdout.write('Resultado: ' + str(error))
        else:
            self.stdout.write('Resultado: conexión HTTPS y autenticación correctas con la API de TMDB.')
