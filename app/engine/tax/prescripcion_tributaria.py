"""Prescripción de la acción de cobro tributaria (E.T. arts. 817 y 818).

Fuente: respuesta del despacho del 27/11/2026, Sprint 122 P3: "5 años, con fecha de inicio y
causales de interrupción como campos" (E.T. art. 817). Reinicio del conteo según el inciso 2 del
art. 818: el término corre de nuevo desde el día siguiente a la notificación del mandamiento de
pago, desde la terminación del concordato o desde la terminación de la liquidación forzosa
administrativa; mientras estas duran, el término no corre. El artículo no dice desde cuándo se
reinicia con la facilidad de pago: no se aplica como regla y el resultado lo avisa (pregunta
abierta al despacho). Suspensión del inciso 3 (diligencia de remate, art. 567, art. 835): se
recibe como un número de días que corre el vencimiento. Motor sin base de datos (ADR-008).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

PLAZO_ANIOS = 5

# Valor que guarda el combo "Tipo de proceso" del área Tributario para el cobro coactivo.
VALOR_COBRO_COACTIVO = "TRIBUTARIO_COBRO_COACTIVO"


class CausalInterrupcion(StrEnum):
    NOTIFICACION_MANDAMIENTO_PAGO = "NOTIFICACION_MANDAMIENTO_PAGO"
    FACILIDAD_DE_PAGO = "FACILIDAD_DE_PAGO"
    CONCORDATO = "CONCORDATO"
    LIQUIDACION_FORZOSA = "LIQUIDACION_FORZOSA"


@dataclass(frozen=True)
class ResultadoPrescripcionTributaria:
    plazo_anios: int
    fecha_inicio: date
    fecha_vencimiento: date | None  # None: término interrumpido sin fecha de terminación
    interrupciones_aplicadas: tuple[tuple[CausalInterrupcion, date], ...]
    alertas: tuple[str, ...]
    dias_suspension: int = 0

    def esta_prescrita(self, fecha_corte: date) -> bool:
        if self.fecha_vencimiento is None:
            return False
        return self.fecha_vencimiento <= fecha_corte


def _mas_cinco_anios(fecha: date) -> date:
    try:
        return fecha.replace(year=fecha.year + PLAZO_ANIOS)
    except ValueError:  # 29 de febrero
        return fecha.replace(year=fecha.year + PLAZO_ANIOS, day=28)


def _nombre(causal: CausalInterrupcion) -> str:
    return causal.value.lower().replace("_", " ")


@dataclass(frozen=True)
class Interrupcion:
    """Una causal de interrupción.

    `fecha`: notificación del mandamiento, fecha de la facilidad de pago o terminación del
    concordato / de la liquidación forzosa (None si aún no termina). `inicio`: solo para el
    concordato y la liquidación forzosa, la fecha en que empezaron (admisión, toma de posesión).
    """

    causal: CausalInterrupcion
    fecha: date | None = None
    inicio: date | None = None


_DURAN = (CausalInterrupcion.CONCORDATO, CausalInterrupcion.LIQUIDACION_FORZOSA)


def _momento(i: Interrupcion) -> date:
    """Fecha en que la causal empieza a surtir efecto (para ordenar y para el vencimiento)."""
    if i.causal in _DURAN:
        if i.inicio is None:
            raise ValueError(f"{_nombre(i.causal)}: falta la fecha en que empezó")
        return i.inicio
    if i.fecha is None:
        if i.causal is CausalInterrupcion.FACILIDAD_DE_PAGO:
            return date.min
        raise ValueError(f"{_nombre(i.causal)}: falta la fecha")
    return i.fecha


def calcular_prescripcion_tributaria(
    fecha_inicio: date,
    interrupciones: Iterable[Interrupcion] = (),
    dias_suspension: int = 0,
) -> ResultadoPrescripcionTributaria:
    """Vencimiento de la acción de cobro (E.T. arts. 817 y 818).

    El conteo se reinicia con la notificación del mandamiento de pago (desde el día siguiente) o
    con la terminación del concordato o de la liquidación forzosa (sin esa fecha, el término
    sigue interrumpido y `fecha_vencimiento` es None). La facilidad de pago se avisa pero no
    reinicia. Una acción prescrita no se interrumpe: si la causal (el mandamiento, o el inicio
    del concordato o de la liquidación) es posterior al vencimiento vigente, se ignora y se
    avisa. `dias_suspension` corre el vencimiento final.
    """
    if dias_suspension < 0:
        raise ValueError("los días de suspensión no pueden ser negativos")
    lista = list(interrupciones)
    for i in lista:
        if any(f is not None and f < fecha_inicio for f in (i.fecha, i.inicio)):
            raise ValueError(
                "una causal de interrupción no puede ser anterior a la fecha de inicio"
            )
        if i.inicio is not None and i.fecha is not None and i.fecha < i.inicio:
            raise ValueError("la terminación no puede ser anterior al inicio de la causal")
    lista.sort(key=_momento)
    vencimiento: date | None = _mas_cinco_anios(fecha_inicio)
    aplicadas: list[tuple[CausalInterrupcion, date]] = []
    alertas: list[str] = []
    for i in lista:
        causal, fecha = i.causal, i.fecha
        if causal is CausalInterrupcion.FACILIDAD_DE_PAGO:
            cuando = f" el {fecha.isoformat()}" if fecha else " sin fecha"
            alertas.append(
                f"Facilidad de pago{cuando}: el art. 818 del E.T. no dice desde cuándo se "
                "reinicia el término; no se aplicó como interrupción (pendiente de confirmar)"
            )
            continue
        if vencimiento is None:
            continue  # ya interrumpido por un concordato o liquidación que no ha terminado
        momento = _momento(i)
        if momento > vencimiento:
            alertas.append(
                f"{_nombre(causal).capitalize()} desde el {momento.isoformat()}: la acción ya "
                f"estaba prescrita el {vencimiento.isoformat()} y una acción prescrita no se "
                "interrumpe; no se aplicó"
            )
            continue
        if causal is CausalInterrupcion.NOTIFICACION_MANDAMIENTO_PAGO:
            vencimiento = _mas_cinco_anios(fecha + timedelta(days=1))
            alertas.append(
                f"Interrupción por {_nombre(causal)} notificado el {fecha.isoformat()}: el "
                "término de 5 años corre de nuevo desde el día siguiente (E.T. art. 818)"
            )
        elif fecha is None:
            vencimiento = None
            alertas.append(
                f"{_nombre(causal).capitalize()} sin fecha de terminación: el término sigue "
                "interrumpido y no hay fecha de vencimiento (E.T. art. 818)"
            )
            aplicadas.append((causal, momento))
            continue
        else:
            vencimiento = _mas_cinco_anios(fecha)
            alertas.append(
                f"Interrupción por {_nombre(causal)}: el término de 5 años corre de nuevo desde "
                f"su terminación el {fecha.isoformat()} (E.T. art. 818)"
            )
        aplicadas.append((causal, fecha))
    if vencimiento is not None and dias_suspension:
        vencimiento += timedelta(days=dias_suspension)
        alertas.append(
            f"Suspensión de {dias_suspension} días (E.T. art. 818, inciso 3): se corrió el "
            "vencimiento"
        )
    return ResultadoPrescripcionTributaria(
        plazo_anios=PLAZO_ANIOS,
        fecha_inicio=fecha_inicio,
        fecha_vencimiento=vencimiento,
        interrupciones_aplicadas=tuple(aplicadas),
        alertas=tuple(alertas),
        dias_suspension=dias_suspension,
    )
