"""Utilidades de texto en español: normalización para comparar y búsqueda de fechas y cifras."""

from __future__ import annotations

import re
import unicodedata
from datetime import date

from app.gestor.nucleo.fechas import mes_por_nombre


def sin_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y con espacios simples: para comparar, nunca para mostrar."""
    return re.sub(r"\s+", " ", sin_tildes(texto).lower()).strip()


def espacios_simples(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()


_MESES_RE = (
    r"enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|"
    r"noviembre|diciembre"
)
FECHA_TEXTO = re.compile(
    rf"\b(\d{{1,2}})\s+de\s+({_MESES_RE})\s+(?:de|del)\s+(\d{{4}})\b", re.IGNORECASE
)
FECHA_NUMERICA = re.compile(r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})\b")
FECHA_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


def fechas_en(texto: str) -> list[tuple[date | None, str, int, int]]:
    """Fechas del texto: (fecha o None si es imposible, texto original, inicio, fin).

    Una fecha imposible (31 de febrero) se devuelve con `None` para que el verificador la
    marque, en vez de ignorarla.
    """
    hallazgos: list[tuple[date | None, str, int, int]] = []
    ocupado: list[tuple[int, int]] = []

    def agregar(anio: int, mes: int, dia: int, m: re.Match[str]) -> None:
        if any(a <= m.start() < b for a, b in ocupado):
            return
        try:
            valor: date | None = date(anio, mes, dia)
        except ValueError:
            valor = None
        hallazgos.append((valor, m.group(0), m.start(), m.end()))
        ocupado.append((m.start(), m.end()))

    for m in FECHA_TEXTO.finditer(texto):
        agregar(int(m.group(3)), mes_por_nombre(m.group(2)), int(m.group(1)), m)
    for m in FECHA_ISO.finditer(texto):
        agregar(int(m.group(1)), int(m.group(2)), int(m.group(3)), m)
    for m in FECHA_NUMERICA.finditer(texto):
        agregar(int(m.group(3)), int(m.group(2)), int(m.group(1)), m)
    return sorted(hallazgos, key=lambda h: h[2])
