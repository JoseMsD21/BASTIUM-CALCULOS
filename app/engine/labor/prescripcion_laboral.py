"""Prescripción de las acciones laborales según la Ley 2452 de 2025 (nuevo CPT).

Fuentes (docs/despacho/Preguntas-Para-Abogado-Respondidas.md), respuesta del 27/11/2026:
- Sprint 122, P3 ("Prescripción laboral en el nuevo Código Procesal del Trabajo"): arts. 274,
  298, 300 y 317 a 323, con los plazos y la interrupción que se detallan abajo.
- Sprint 79, P3: art. 330 y STL9085-2026 (ley procesal en el tiempo), que fija el régimen
  según la fecha de radicación.
- Art. 317: 3 años desde que la obligación se hizo exigible.
- Art. 318: la demanda interrumpe si el auto admisorio o el mandamiento se notifica al
  demandado dentro del año siguiente a su notificación al demandante; si no, interrumpe desde
  la notificación al demandado.
- Art. 319: el reclamo escrito del trabajador interrumpe por un lapso igual (una sola vez).
- Art. 320: el reconocimiento del deudor interrumpe y reinicia el conteo.
- Arts. 321 y 322: suspensión a favor de incapaces o por imposibilidad absoluta de actuar.
- Arts. 298 y 300: fuero sindical (1 año; antes, 2 meses para el empleador) y estabilidad
  reforzada (2 años; antes, 3). Frente al cambio de término, el régimen se elige por la fecha
  de radicación de la demanda (STL9085-2026, art. 330).
- Art. 274: la acción ejecutiva laboral prescribe igual que la sustantiva.
Motor sin base de datos (ADR-008): los plazos son constantes de la norma.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from app.engine.temporal.calendar import CalendarUtils
from app.engine.temporal.ley_aplicable import LeyProcesalLaboral, ley_aplicable


class AccionLaboral(StrEnum):
    ORDINARIA = "ORDINARIA"  # art. 317 (y art. 274, ejecutiva)
    FUERO_SINDICAL_TRABAJADOR = "FUERO_SINDICAL_TRABAJADOR"  # art. 298
    FUERO_SINDICAL_EMPLEADOR = "FUERO_SINDICAL_EMPLEADOR"  # art. 298
    ESTABILIDAD_REFORZADA = "ESTABILIDAD_REFORZADA"  # art. 300, solo reintegro


# (plazo en meses con el CPT anterior, plazo en meses con el nuevo CPT)
PLAZOS_MESES: dict[AccionLaboral, tuple[int, int]] = {
    AccionLaboral.ORDINARIA: (36, 36),
    AccionLaboral.FUERO_SINDICAL_TRABAJADOR: (2, 12),
    AccionLaboral.FUERO_SINDICAL_EMPLEADOR: (2, 12),
    AccionLaboral.ESTABILIDAD_REFORZADA: (36, 24),
}

# Valores que guarda el combo "Tipo de proceso" del área Laboral para las acciones con término
# propio (la acción ordinaria y la ejecutiva siguen como "proceso ejecutivo").
ACCIONES_LABORALES_POR_VALOR: dict[str, AccionLaboral] = {
    "LABORAL_FUERO_SINDICAL_TRABAJADOR": AccionLaboral.FUERO_SINDICAL_TRABAJADOR,
    "LABORAL_FUERO_SINDICAL_EMPLEADOR": AccionLaboral.FUERO_SINDICAL_EMPLEADOR,
    "LABORAL_ESTABILIDAD_REFORZADA": AccionLaboral.ESTABILIDAD_REFORZADA,
}

ALERTA_DEMANDA_NO_INTERRUMPE = (
    "La notificación al demandado llegó después del año siguiente a la notificación al "
    "demandante: la demanda interrumpe desde la notificación al demandado (art. 318)"
)


@dataclass(frozen=True)
class ResultadoPrescripcionLaboral:
    ley: LeyProcesalLaboral
    plazo_meses: int
    fecha_vencimiento: date
    fecha_interrupcion_demanda: date | None
    interrumpida_por_demanda: bool
    alertas: tuple[str, ...]

    def esta_prescrita(self, fecha_corte: date) -> bool:
        return not self.interrumpida_por_demanda and self.fecha_vencimiento <= fecha_corte


def calcular_prescripcion_laboral(
    fecha_exigibilidad: date,
    fecha_referencia: date,
    accion: AccionLaboral = AccionLaboral.ORDINARIA,
    *,
    fecha_reclamo_escrito: date | None = None,
    fecha_reconocimiento: date | None = None,
    dias_suspension: int = 0,
    fecha_radicacion_demanda: date | None = None,
    fecha_notificacion_demandado: date | None = None,
    fecha_notificacion_demandante: date | None = None,
) -> ResultadoPrescripcionLaboral:
    """Fecha de prescripción de una acción laboral.

    `fecha_referencia` es la fecha de radicación (o estimada) de la demanda: define el régimen.
    `fecha_notificacion_demandante` es la notificación del auto admisorio o del mandamiento al
    demandante; el año del art. 318 se cuenta desde ella (si falta, se usa la radicación como
    aproximación).
    """
    if dias_suspension < 0:
        raise ValueError("dias_suspension no puede ser negativo")
    ley = ley_aplicable(fecha_referencia).ley
    anterior, nuevo = PLAZOS_MESES[accion]
    meses = nuevo if ley is LeyProcesalLaboral.NUEVO_CPT else anterior

    def con_suspension(base: date) -> date:
        # Arts. 321 y 322: la suspensión se suma al término y, si cae en día inhábil,
        # corre al siguiente hábil (igual que la prescripción ordinaria).
        fecha = base + timedelta(days=dias_suspension)
        while not CalendarUtils.es_dia_habil(fecha):
            fecha += timedelta(days=1)
        return fecha

    vencimiento = CalendarUtils.vencimiento_calendario(fecha_exigibilidad, meses)
    eventos = sorted(
        (
            e
            for e in (
                ("reclamo", fecha_reclamo_escrito),
                ("reconocimiento", fecha_reconocimiento),
            )
            if e[1] is not None
        ),
        key=lambda e: e[1],
    )
    reclamo_usado = False
    for tipo, fecha in eventos:
        if fecha > con_suspension(vencimiento):
            continue  # ya había prescrito: la interrupción no revive la acción
        if tipo == "reclamo":
            if reclamo_usado:
                continue
            reclamo_usado = True
        vencimiento = CalendarUtils.vencimiento_calendario(fecha, meses)
    vencimiento = con_suspension(vencimiento)

    alertas: list[str] = []
    interrupcion: date | None = None
    interrumpida = False
    if fecha_radicacion_demanda is not None and fecha_notificacion_demandado is not None:
        base_anio = fecha_notificacion_demandante or fecha_radicacion_demanda
        if base_anio < fecha_radicacion_demanda:
            raise ValueError("notificación al demandante anterior a la radicación")
        if fecha_notificacion_demandado < base_anio:
            raise ValueError("notificación al demandado anterior a la del demandante")
        limite = CalendarUtils.vencimiento_calendario(base_anio, 12)
        if fecha_notificacion_demandado <= limite:
            interrupcion = fecha_radicacion_demanda
        else:
            interrupcion = fecha_notificacion_demandado
        interrumpida = interrupcion <= vencimiento
        if interrupcion != fecha_radicacion_demanda:
            alertas.append(ALERTA_DEMANDA_NO_INTERRUMPE)
    return ResultadoPrescripcionLaboral(
        ley, meses, vencimiento, interrupcion, interrumpida, tuple(alertas)
    )


def calcular_prescripcion_con_fechas_registradas(
    fecha_exigibilidad: date,
    hoy: date,
    accion: AccionLaboral,
    *,
    fecha_radicacion_demanda: date | None = None,
    fecha_reclamo_escrito: date | None = None,
    fecha_reconocimiento: date | None = None,
    dias_suspension: int = 0,
) -> tuple[ResultadoPrescripcionLaboral, bool]:
    """Prescripción con las fechas que el usuario registró en la obligación. El régimen se
    elige con la radicación real; sin ella se usa `hoy` como radicación estimada. Devuelve el
    resultado y si la radicación fue estimada. La radicación solo se pasa al cálculo como
    demanda cuando se conocen las notificaciones, que la pantalla aún no pide."""
    estimada = fecha_radicacion_demanda is None
    resultado = calcular_prescripcion_laboral(
        fecha_exigibilidad,
        hoy if estimada else fecha_radicacion_demanda,
        accion,
        fecha_reclamo_escrito=fecha_reclamo_escrito,
        fecha_reconocimiento=fecha_reconocimiento,
        dias_suspension=dias_suspension,
    )
    return resultado, estimada
