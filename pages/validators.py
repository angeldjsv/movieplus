"""Time-aware validators that do not create a new migration every year."""
from datetime import datetime
from django.core.exceptions import ValidationError


def validate_release_year(value):
    if value > datetime.now().year:
        raise ValidationError('El año de lanzamiento no puede estar en el futuro.')
