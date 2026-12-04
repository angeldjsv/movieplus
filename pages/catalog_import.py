"""CSV import with validation before writes and no external network access."""
import csv
import io
from django.db import transaction
from .admin_forms import PeliculaAdminForm
from .models import Pelicula

COLUMNS = ['titulo', 'anio_lanzamiento', 'director', 'genero', 'descripcion']


def preview_csv(content):
    if len(content) > 512 * 1024:
        raise ValueError('El CSV debe ocupar como máximo 512 KB.')
    try:
        text = content.decode('utf-8-sig')
    except UnicodeDecodeError:
        raise ValueError('Guarda el archivo como CSV UTF-8.')
    delimiter = ';' if text.splitlines() and text.splitlines()[0].count(';') > text.splitlines()[0].count(',') else ','
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if reader.fieldnames != COLUMNS:
        raise ValueError('Las columnas deben ser: ' + ', '.join(COLUMNS))
    rows, skipped, errors, seen = [], [], [], set()
    for number, raw in enumerate(reader, 2):
        if number > 201:
            raise ValueError('Importa como máximo 200 películas por archivo.')
        if None in raw or any(value is None for value in raw.values()):
            errors.append(f'Fila {number}: número de columnas incorrecto.')
            continue
        raw = {key: value.strip() for key, value in raw.items()}
        title = ' '.join(raw['titulo'].split())
        try:
            year = int(raw['anio_lanzamiento'])
        except ValueError:
            errors.append(f'Fila {number}: el año debe ser un número entero.')
            continue
        key = (title.casefold(), year)
        if key in seen or Pelicula.objects.filter(titulo__iexact=title, anio_lanzamiento=year).exists():
            skipped.append(f'{title} ({year})')
            continue
        seen.add(key)
        form = PeliculaAdminForm({**raw, 'titulo': title, 'anio_lanzamiento': year})
        if not form.is_valid():
            errors.append(f'Fila {number}: ' + '; '.join(f'{field}: {", ".join(messages)}' for field, messages in form.errors.items()))
            continue
        rows.append({name: form.cleaned_data[name] for name in COLUMNS})
    return rows, skipped, errors


@transaction.atomic
def apply_rows(rows):
    created = 0
    for row in rows:
        if Pelicula.objects.filter(titulo__iexact=row['titulo'], anio_lanzamiento=row['anio_lanzamiento']).exists():
            continue
        form = PeliculaAdminForm(row)
        if not form.is_valid():
            raise ValueError('El catálogo cambió o una fila dejó de ser válida. Previsualiza el CSV otra vez.')
        form.save()
        created += 1
    return created
