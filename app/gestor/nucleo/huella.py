"""Huella de verificación SHA-256 (ADR-009: prueba que el contenido no cambió; no prueba
quién lo hizo ni cuándo).

`json_canonico` fija una sola representación textual para el mismo contenido: claves
ordenadas, sin espacios, `Decimal` como texto exacto y fechas ISO 8601. Así dos equipos
producen la misma huella para la misma liquidación.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any


def _normalizar(valor: Any) -> Any:
    if isinstance(valor, float):
        raise TypeError("No se admite float en contenido con huella; use Decimal o texto.")
    if isinstance(valor, Decimal):
        return format(valor, "f")
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    if isinstance(valor, Enum):
        return valor.value
    if is_dataclass(valor) and not isinstance(valor, type):
        return _normalizar(asdict(valor))
    if isinstance(valor, dict):
        return {str(k): _normalizar(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_normalizar(v) for v in valor]
    return valor


def json_canonico(contenido: Any) -> str:
    return json.dumps(
        _normalizar(contenido), ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def huella_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def huella_contenido(contenido: Any) -> str:
    return huella_texto(json_canonico(contenido))


def huella_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def huella_archivo(ruta: Path, bloque: int = 1 << 20) -> str:
    sha = hashlib.sha256()
    with Path(ruta).open("rb") as archivo:
        while trozo := archivo.read(bloque):
            sha.update(trozo)
    return sha.hexdigest()
