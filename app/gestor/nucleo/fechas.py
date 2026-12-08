"""Fechas y plazos en letras, como se escriben en contratos y escritos judiciales.

Los números en letras salen de `app.core.letras` (una sola implementación para toda la
aplicación); aquí solo está lo propio de las fechas.
"""

from __future__ import annotations

from datetime import date

from app.core.letras import numero_en_letras

_MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def numero_con_letras(n: int) -> str:
    """«diez (10)», como se escriben los plazos en un escrito."""
    return f"{numero_en_letras(n)} ({n})"


def fecha_larga(fecha: date) -> str:
    """«30 de noviembre de 2026»."""
    return f"{fecha.day} de {_MESES[fecha.month - 1]} de {fecha.year}"


def fecha_en_letras(fecha: date) -> str:
    """«treinta (30) de noviembre de dos mil veintiséis (2026)» (estilo notarial)."""
    dia = "primero" if fecha.day == 1 else numero_en_letras(fecha.day)
    return (
        f"{dia} ({fecha.day}) de {_MESES[fecha.month - 1]} de "
        f"{numero_en_letras(fecha.year)} ({fecha.year})"
    )


def mes_por_nombre(nombre: str) -> int:
    """«marzo» -> 3. Tolera mayúsculas y la forma «setiembre»."""
    limpio = nombre.strip().lower().replace("setiembre", "septiembre")
    if limpio not in _MESES:
        raise ValueError(f"Mes desconocido: {nombre}")
    return _MESES.index(limpio) + 1
