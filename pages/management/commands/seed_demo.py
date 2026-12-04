"""Create fictional catalogue entries without importing private accounts or media."""
from django.core.management.base import BaseCommand
from pages.models import Pelicula


class Command(BaseCommand):
    help = 'Load a repeatable fictional movie catalogue for demonstrations.'

    def handle(self, *args, **options):
        movies = [
            ('The Last Signal', 'ciencia_ficcion', 2024),
            ('A Quiet Harbor', 'drama', 2023),
            ('Midnight Runway', 'accion', 2022),
            ('The Paper Kingdom', 'animacion', 2021),
            ('Beyond the Valley', 'aventura', 2020),
            ('Summer on Repeat', 'comedia', 2019),
            ('Letters from Tomorrow', 'romance', 2018),
            ('The Hidden Room', 'misterio', 2017),
        ]
        created = 0
        for title, genre, year in movies:
            _, new = Pelicula.objects.get_or_create(titulo=title, defaults={
                'genero': genre, 'anio_lanzamiento': year, 'director': 'Demo Director',
                'descripcion': 'Fictional demonstration entry created for the MoviePlus portfolio. '
                               'Use this movie to try filters and write your own review.',
            })
            created += new
        self.stdout.write(self.style.SUCCESS(f'Demo catalogue ready: {created} movies added.'))
