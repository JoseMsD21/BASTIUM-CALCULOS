"""Prescripción de la acción de cobro tributaria (E.T. art. 817).

Fuente: respuesta del despacho del 27/11/2026, Sprint 122 P3: "5 años, con fecha de inicio y
causales de interrupción como campos". Las causales son las del art. 818 E.T. (mandamiento de
pago, facilidad de pago, concordato y liquidación forzosa administrativa); la interrupción
reinicia el conteo de 5 años desde la fecha de la causal (supuesto propio, ver notas de entrega).
Motor sin base de datos (ADR-008).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

PLAZO_ANIOS = 5


class CausalInterrupcion(StrEnum):
    NOTIFICACION_MANDAMIENTO_PAGO = "NOTIFICACION_MANDAMIENTO_PAGO"
    FACILIDAD_DE_PAGO = "FACILIDAD_DE_PAGO"
    ADMISION_CONCORDATO = "ADMISION_CONCORDATO"
    LIQUIDACION_FORZOSA = "LIQUIDACION_FORZOSA"


@dataclass(frozen=True)
class ResultadoPrescripcionTributaria:
    plazo_anios: int
    fecha_inicio: date
    fecha_vencimiento: date
    interrupciones_aplicadas: tuple[tuple[CausalInterrupcion, date], ...]
    alertas: tuple[str, ...]

    def esta_prescrita(self, fecha_corte: date) -> bool:
        return self.fecha_vencimiento <= fecha_corte


def _mas_cinco_anios(fecha: date) -> date:
    try:
        return fecha.replace(year=fecha.year + PLAZO_ANIOS)
    except ValueError:  # 29 de febrero
        return fecha.replace(year=fecha.year + PLAZO_ANIOS, day=28)


def calcular_prescripcion_tributaria(
    fecha_inicio: date,
    interrupciones: Iterable[tuple[CausalInterrupcion, date]] = (),
) -> ResultadoPrescripcionTributaria:
    """Vencimiento de la acción de cobro: 5 años desde `fecha_inicio` o desde la última causal.

    Una causal posterior al vencimiento vigente no revive la acción.
    """
    ordenadas = sorted(interrupciones, key=lambda i: i[1])
    if any(fecha < fecha_inicio for _, fecha in ordenadas):
        raise ValueError("una causal de interrupción no puede ser anterior a la fecha de inicio")
    vencimiento = _mas_cinco_anios(fecha_inicio)
    aplicadas: list[tuple[CausalInterrupcion, date]] = []
    for causal, fecha in ordenadas:
        if fecha > vencimiento:
            continue
        vencimiento = _mas_cinco_anios(fecha)
        aplicadas.append((causal, fecha))
    alertas = tuple(
        f"Interrupción por {c.value.lower().replace('_', ' ')} el {f.isoformat()}: el término de "
        "5 años se cuenta de nuevo desde esa fecha (E.T. art. 818)"
        for c, f in aplicadas
    )
    return ResultadoPrescripcionTributaria(
        plazo_anios=PLAZO_ANIOS,
        fecha_inicio=fecha_inicio,
        fecha_vencimiento=vencimiento,
        interrupciones_aplicadas=tuple(aplicadas),
        alertas=alertas,
    )
