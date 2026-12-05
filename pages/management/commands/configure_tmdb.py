"""Persist a verified local TMDB credential without printing it or editing Git files."""
import getpass
import json
import os
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.test.utils import override_settings
from pages import poster_provider


class Command(BaseCommand):
    help = 'Verify and save the TMDB token privately for future local sessions.'

    def add_arguments(self, parser):
        parser.add_argument('--from-env', action='store_true', help='Save the existing TMDB_READ_ACCESS_TOKEN from this terminal.')

    def handle(self, *args, **options):
        token = (os.environ.get('TMDB_READ_ACCESS_TOKEN', '') if options['from_env']
                 else getpass.getpass('Token de lectura de TMDB (entrada oculta): ')).strip()
        if not token or token.lower().startswith('bearer ') or any(c.isspace() for c in token):
            raise CommandError('Introduce el token de lectura completo, sin Bearer ni espacios. No se guardó ningún cambio.')
        try:
            with override_settings(TMDB_READ_ACCESS_TOKEN=token):
                poster_provider.api('configuration')
        except poster_provider.PosterError as error:
            raise CommandError(str(error) + ' No se guardó ningún cambio.') from None
        destination = Path(settings.BASE_DIR) / '.env.tmdb.json'
        temporary = None
        try:
            data = json.loads(destination.read_text(encoding='utf-8')) if destination.exists() else {}
            if not isinstance(data, dict):
                raise ValueError
            data['TMDB_READ_ACCESS_TOKEN'] = token
            # Keep existing machine-local certificate settings, if any.
            descriptor, temporary = tempfile.mkstemp(prefix='.env.tmdb-', suffix='.json', dir=settings.BASE_DIR)
            with os.fdopen(descriptor, 'w', encoding='utf-8') as output:
                json.dump(data, output, indent=2)
                output.write('\n')
            os.replace(temporary, destination)
        except (OSError, ValueError):
            raise CommandError('No se pudo guardar la configuración privada de TMDB.') from None
        finally:
            if temporary:
                Path(temporary).unlink(missing_ok=True)
        self.stdout.write(self.style.SUCCESS('Token verificado y guardado. MoviePlus lo cargará en las próximas sesiones.'))
