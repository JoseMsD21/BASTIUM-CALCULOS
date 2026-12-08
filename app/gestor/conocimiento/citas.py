"""Lector de citas normativas y jurisprudenciales colombianas.

Convierte «artículo 1617 del Código Civil», «Ley 1098 de 2006, art. 129», «CGP art. 422»,
«T-406 de 1992» o «SL1681-2020» en una clave estable (`CC`, `LEY-1098-2006`, `ART-129`,
`SENT-T-406-1992`) que se compara con el corpus para saber si la cita existe.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_CODIGOS: tuple[tuple[str, str], ...] = (
    (r"C[óo]digo\s+Civil|C\.\s?C\.(?=\s|,|$)", "CC"),
    (r"C[óo]digo\s+General\s+del\s+Proceso|C\.?G\.?P\.?", "CGP"),
    (r"C[óo]digo\s+Sustantivo\s+del\s+Trabajo|C\.?S\.?T\.?", "CST"),
    (
        r"C[óo]digo\s+Procesal\s+del\s+Trabajo(?:\s+y\s+de\s+la\s+Seguridad\s+Social)?|"
        r"C\.?P\.?T\.?(?:S\.?S\.?)?",
        "CPT",
    ),
    (r"C[óo]digo\s+de\s+Comercio|C\.\s?Co\.?|C\.\s?Cio\.?", "CCO"),
    (r"Estatuto\s+Tributario|E\.\s?T\.?", "ET"),
    (
        r"CPACA|C[óo]digo\s+de\s+Procedimiento\s+Administrativo\s+y\s+de\s+lo\s+Contencioso"
        r"\s+Administrativo",
        "CPACA",
    ),
    (r"Constituci[óo]n\s+Pol[íi]tica|Constituci[óo]n|C\.\s?P\.?(?=\s|,|$)", "CP"),
    (r"C[óo]digo\s+de\s+la\s+Infancia\s+y\s+la\s+Adolescencia", "LEY-1098-2006"),
)
_NORMA = (
    r"(?:la\s+)?(Ley|Decreto(?:\s+Ley)?|Acuerdo|Resoluci[óo]n)\s+(\w+(?:-\w+)?)"
    r"\s+de\s+(\d{4})"
)
_FUENTE = r"(?:" + _NORMA + r"|" + "|".join(f"(?:{p})" for p, _ in _CODIGOS) + r")"
_ART = r"art(?:[íi]culo|s?\.)\s*(\d+[A-Za-z]?(?:-\d+)?)"
_MODIF = (
    r"(?:\s*,?\s*(?:num(?:eral)?\.?|inc(?:iso)?\.?|par(?:[áa]grafo)?\.?|lit(?:eral)?\.?)"
    r"\s*[\w°]+)*"
)
_ART_FUENTE = re.compile(
    rf"{_ART}{_MODIF}\s*,?\s*(?:del|de\s+la|de\s+los|de)?\s*({_FUENTE})", re.IGNORECASE
)
_FUENTE_ART = re.compile(rf"({_FUENTE})\s*,?\s*{_ART}", re.IGNORECASE)
_NORMA_SOLA = re.compile(_NORMA, re.IGNORECASE)
_SENT_CC = re.compile(r"\b(T|C|SU|A)\s?-\s?(\d{1,4})(?:\s+de\s+|/|\s+del\s+)(\d{4})\b")
_SENT_CSJ = re.compile(r"\b(SL|SC|STL|STC|STP|SP|AL|AC|ATL|SU)\s?(\d{1,5})\s?-\s?(\d{4})\b")


@dataclass(frozen=True)
class Cita:
    texto: str
    referencia: str  # LEY-1098-2006, CC, SENT-T-406-1992…
    articulo: str | None  # ART-129
    inicio: int
    fin: int

    @property
    def clave(self) -> str:
        return f"{self.referencia}/{self.articulo}" if self.articulo else self.referencia


def referencia_de_fuente(fuente: str) -> str:
    """Clave de la fuente: «Ley 1098 de 2006» -> LEY-1098-2006; «Código Civil» -> CC."""
    texto = fuente.strip()
    if m := _NORMA_SOLA.fullmatch(texto) or _NORMA_SOLA.match(texto):
        tipo = m.group(1).split()[0].upper().replace("Ó", "O")
        return f"{tipo}-{m.group(2).upper()}-{m.group(3)}"
    for patron, clave in _CODIGOS:
        if re.fullmatch(patron, texto, re.IGNORECASE):
            return clave
    return re.sub(r"\W+", "-", texto.upper()).strip("-")


def articulo(numero: str) -> str:
    return f"ART-{numero.upper()}"


def encontrar(texto: str) -> list[Cita]:
    citas: list[Cita] = []
    ocupado: list[tuple[int, int]] = []

    def libre(a: int, b: int) -> bool:
        return not any(a < y and x < b for x, y in ocupado)

    for patron, art_primero in ((_ART_FUENTE, True), (_FUENTE_ART, False)):
        for m in patron.finditer(texto):
            if not libre(m.start(), m.end()):
                continue
            numero = m.group(1) if art_primero else m.groups()[-1]
            fuente = m.group(2) if art_primero else m.group(1)
            citas.append(
                Cita(
                    m.group(0), referencia_de_fuente(fuente), articulo(numero), m.start(), m.end()
                )
            )
            ocupado.append((m.start(), m.end()))
    for m in _NORMA_SOLA.finditer(texto):
        if libre(m.start(), m.end()):
            citas.append(
                Cita(m.group(0), referencia_de_fuente(m.group(0)), None, m.start(), m.end())
            )
            ocupado.append((m.start(), m.end()))
    for patron in (_SENT_CC, _SENT_CSJ):
        for m in patron.finditer(texto):
            if not libre(m.start(), m.end()):
                continue
            if patron is _SENT_CC:
                ref = f"SENT-{m.group(1)}-{int(m.group(2))}-{m.group(3)}"
            else:
                ref = f"SENT-{m.group(1)}{int(m.group(2))}-{m.group(3)}"
            citas.append(Cita(m.group(0), ref, None, m.start(), m.end()))
            ocupado.append((m.start(), m.end()))
    return sorted(citas, key=lambda c: c.inicio)
