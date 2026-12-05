"""Shared rating presentation, rounded to the closest half star."""
from decimal import Decimal, ROUND_HALF_UP


def calcular_estrellas(valor):
    rating = max(Decimal("0"), min(Decimal("5"), Decimal(str(valor or 0))))
    half_steps = int((rating * 2).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    full, half = divmod(half_steps, 2)
    return full, half, 5 - full - half
