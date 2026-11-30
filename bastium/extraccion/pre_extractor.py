"""Extracción determinista (cero tokens): fechas, montos, documentos, radicados, teléfonos y
correos, cada uno con su posición en el texto. Sirve sola cuando no hay IA y, con IA, como
control: un monto o una fecha que el modelo devuelva debe existir aquí.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.radicado import es_radicado_valido
from bastium.nucleo.dinero import leer_monto
from bastium.nucleo.errores import DatoInvalido
from bastium.nucleo.texto import fechas_en


@dataclass(frozen=True)
class Hallazgo:
    tipo: str  # fecha | monto | documento | radicado | telefono | correo
    valor: str  # forma canónica: ISO, decimal, dígitos
    texto: str  # tal como aparece
    inicio: int
    fin: int


_MONTO = re.compile(
    r"(?:\$\s?|COP\s?)(\d{1,3}(?:[.\s]\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)"
    r"|(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?)\s*(?:pesos|de pesos|COP|m/cte)",
    re.IGNORECASE,
)
_DOCUMENTO = re.compile(
    r"(?:C\.?\s?C\.?|c[ée]dula(?:\s+de\s+ciudadan[íi]a)?|NIT|T\.?\s?I\.?|pasaporte|documento)"
    r"\s*(?:No\.?|n[úu]mero|#|:)?\s*(\d{1,3}(?:\.\d{3}){1,3}(?:-\d)?|\d{5,12}(?:-\d)?)",
    re.IGNORECASE,
)
_RADICADO = re.compile(r"\b\d{5}[-\s.]?\d{2}[-\s.]?\d{2}[-\s.]?\d{3}[-\s.]?\d{4}[-\s.]?\d{5}"
                       r"[-\s.]?\d{2}\b")
_TELEFONO = re.compile(r"(?<!\d)(?:\+?57\s?)?(3\d{2})[\s-]?(\d{3})[\s-]?(\d{4})(?!\d)")
_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def extraer(texto: str) -> list[Hallazgo]:
    hallazgos: list[Hallazgo] = []
    for valor, original, inicio, fin in fechas_en(texto):
        if valor is not None:
            hallazgos.append(Hallazgo("fecha", valor.isoformat(), original, inicio, fin))
    for m in _RADICADO.finditer(texto):
        digitos = re.sub(r"\D", "", m.group(0))
        if es_radicado_valido(digitos):
            hallazgos.append(Hallazgo("radicado", digitos, m.group(0), m.start(), m.end()))
    ocupado = [(h.inicio, h.fin) for h in hallazgos]
    for m in _DOCUMENTO.finditer(texto):
        hallazgos.append(Hallazgo("documento", re.sub(r"[.\s]", "", m.group(1)), m.group(1),
                                  m.start(1), m.end(1)))
        ocupado.append((m.start(1), m.end(1)))
    for m in _MONTO.finditer(texto):
        grupo = 1 if m.group(1) else 2
        bruto = m.group(grupo)
        if any(a <= m.start(grupo) < b for a, b in ocupado):
            continue
        try:
            valor = leer_monto(bruto.replace(" ", "."))
        except DatoInvalido:
            continue
        hallazgos.append(Hallazgo("monto", format(valor, "f"), m.group(0).strip(),
                                  m.start(), m.end()))
    for m in _TELEFONO.finditer(texto):
        hallazgos.append(Hallazgo("telefono", "".join(m.groups()), m.group(0), m.start(),
                                  m.end()))
    for m in _CORREO.finditer(texto):
        hallazgos.append(Hallazgo("correo", m.group(0).lower(), m.group(0), m.start(), m.end()))
    return sorted(hallazgos, key=lambda h: h.inicio)


def montos(hallazgos: list[Hallazgo]) -> set[Decimal]:
    return {Decimal(h.valor) for h in hallazgos if h.tipo == "monto"}


def fechas(hallazgos: list[Hallazgo]) -> set[date]:
    return {date.fromisoformat(h.valor) for h in hallazgos if h.tipo == "fecha"}
