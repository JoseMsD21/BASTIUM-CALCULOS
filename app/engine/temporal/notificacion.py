"""Notificación por mensaje de datos (art. 8 inc. 3 de la Ley 2213 de 2022).

La notificación personal se entiende realizada pasados dos días hábiles siguientes al envío y
los términos corren desde el día siguiente. La sentencia C-420 de 2020 la declaró exequible
condicionada a que se pruebe que el destinatario recibió o accedió al mensaje. Respuesta del
despacho del 27/11/2026, Sprint 118 P5 (docs/despacho/Preguntas-Para-Abogado-Respondidas.md).
"""

from dataclasses import dataclass
from datetime import date

from app.engine.temporal.calendar import CalendarUtils, PerfilCalendario

ALERTA_SIN_ACUSE = (
    "Sin constancia de acuse o acceso: el término podría computarse desde una fecha posterior"
)
ALERTA_NOTIFICACION_NO_ACREDITADA = "Notificación no acreditada (C-420/2020)"


@dataclass(frozen=True)
class NotificacionMensajeDatos:
    fecha_envio: date
    fecha_acuse: date | None
    fecha_notificada: date
    inicio_termino: date
    alertas: tuple[str, ...]


def notificar_por_mensaje_de_datos(
    fecha_envio: date,
    fecha_acuse: date | None = None,
    perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
) -> NotificacionMensajeDatos:
    """Fecha en que se entiende notificado el mensaje y fecha en que empieza el término.

    El día del envío no cuenta: `notificada = fecha_envio + 2 días hábiles` (si el envío es
    inhábil, los dos días se cuentan desde el siguiente hábil). Sin acuse,
    `inicio_termino = notificada + 1 día hábil` y se advierte que no está acreditada. Con acuse,
    el término empieza el primer día hábil después de max(notificada, fecha_acuse)."""
    if fecha_acuse is not None and fecha_acuse < fecha_envio:
        raise ValueError("fecha_acuse no puede ser anterior a fecha_envio")
    notificada = CalendarUtils.sumar_dias_habiles(fecha_envio, 2, perfil)
    referencia = notificada if fecha_acuse is None else max(notificada, fecha_acuse)
    inicio = CalendarUtils.sumar_dias_habiles(referencia, 1, perfil)
    alertas = (ALERTA_SIN_ACUSE, ALERTA_NOTIFICACION_NO_ACREDITADA) if fecha_acuse is None else ()
    return NotificacionMensajeDatos(fecha_envio, fecha_acuse, notificada, inicio, alertas)
