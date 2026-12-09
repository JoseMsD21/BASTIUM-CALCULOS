"""Clasificación de actuaciones por reglas (cero tokens); la IA solo para lo que no encaja.

Las reglas leen la descripción y la anotación del portal o el nombre del archivo. El orden
importa: la primera regla que coincide gana. Si la anotación fija un término («por el término
de tres (3) días») se toma ese número literal.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.gestor.nucleo.texto import normalizar

REGLAS: tuple[tuple[str, str, str], ...] = (
    # (tipo, urgencia, patrón sobre texto normalizado)
    ("SENTENCIA", "urgente", r"\bsentencia\b|\bfallo\b|decide de fondo"),
    ("MANDAMIENTO_PAGO", "urgente", r"mandamiento de pago|libra mandamiento"),
    ("INADMISION", "urgente", r"inadmite|inadmision"),
    ("RECHAZO", "urgente", r"rechaza(?! de plano la nulidad)|rechazo de la demanda"),
    ("ADMISION", "urgente", r"admite (?:la )?demanda|auto admisorio|admision de la demanda"),
    ("REQUERIMIENTO", "urgente", r"requiere|requerimiento|so pena|desacato"),
    ("AUDIENCIA", "urgente", r"fija fecha|señala fecha|senala fecha|audiencia|diligencia"),
    ("LIQUIDACION_CREDITO", "advertencia", r"liquidacion del credito|liquidacion de costas"),
    ("TRASLADO", "advertencia", r"traslado|corre traslado"),
    ("NOTIFICACION", "informativa", r"notificacion|notificado|fijacion (?:en )?estado|estado no"),
    ("AUTO", "advertencia", r"\bauto\b|providencia"),
)
_NUMEROS = {
    "un": 1,
    "uno": 1,
    "dos": 2,
    "tres": 3,
    "cuatro": 4,
    "cinco": 5,
    "seis": 6,
    "siete": 7,
    "ocho": 8,
    "nueve": 9,
    "diez": 10,
    "quince": 15,
    "veinte": 20,
    "treinta": 30,
}
_TERMINO = re.compile(
    r"(?:termino|plazo) de\s+(?:(\w+)\s*)?\(?(\d{1,3})?\)?\s*dias?(?:\s+habiles)?"
)


@dataclass(frozen=True)
class Clasificacion:
    tipo: str
    urgencia: str
    dias_en_texto: int | None
    regla: str  # «regla:<tipo>» o «ia:<modelo>» o «sin_regla»


def termino_literal(texto: str) -> int | None:
    m = _TERMINO.search(normalizar(texto))
    if not m:
        return None
    if m.group(2):
        return int(m.group(2))
    return _NUMEROS.get(m.group(1) or "")


def clasificar(descripcion: str, anotacion: str = "") -> Clasificacion:
    texto = normalizar(f"{descripcion} {anotacion}")
    dias = termino_literal(texto)
    for tipo, urgencia, patron in REGLAS:
        if re.search(patron, texto):
            return Clasificacion(tipo, urgencia, dias, f"regla:{tipo}")
    return Clasificacion("OTRO", "informativa", dias, "sin_regla")
