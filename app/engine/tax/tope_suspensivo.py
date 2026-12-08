"""
Suspension de intereses moratorios tributarios durante el proceso contencioso
(art. 634, par. 2 E.T., mod. Ley 1819 de 2016, art. 278) -- Sprint 131, bloque G.

Respuesta del despacho (27/11/2026, Sprint 120 P1 y 121 P4,
docs/despacho/Preguntas-Para-Abogado-Respondidas.md): los intereses corren hasta el dia 24 (mes
24) contado
desde la admision de la demanda, INCLUSIVE; quedan suspendidos desde el dia
siguiente hasta la ejecutoria de la providencia que pone fin al proceso,
inclusive; se reanudan el dia siguiente a la ejecutoria. No existe ningun plazo
de "11 dias" en la norma (DIAN, Oficios 10073 y 14743 de 2025); esa lectura de
la respuesta del 16/11/2026 (Sprint 84) queda sustituida.

Decisiones de implementacion (documentadas en
docs/arquitectura/specifications/02_motor_financiero.md):

- Solo fecha_admision_demanda, fecha_notificacion_sentencia y fecha_ejecutoria
  (opcionales salvo la admision) se guardan; el tope de 24 meses y la fecha de
  reanudacion se CALCULAN siempre (nunca quedan desincronizadas).
- "+ 24 meses" es calendario: mismo dia del mes 24 meses despues; si ese dia no
  existe (29 de febrero), se topa al ultimo dia del mes.
- La ejecutoria sale de la constancia secretarial (fecha_ejecutoria). Sin
  constancia pero con sentencia notificada, se ESTIMA como el vencimiento del
  termino de apelacion (10 dias habiles judiciales desde la notificacion) mas un
  dia habil, y el resultado se marca "ejecutoria estimada".
- Demanda sin sentencia: se liquida hasta el mes 24 y queda "suspension en
  curso" (la ejecutoria es opcional).
- Parametro `borde_suspension`: INCLUSIVO_INICIO_Y_FIN (por defecto: el dia de
  la ejecutoria sigue suspendido y el interes corre desde el dia siguiente) o
  EXCLUSIVO_FIN (el dia de la ejecutoria ya causa interes). El documento
  muestra el borde elegido.
- Si la reanudacion cae en o antes del tope (ejecutoria antes de cumplirse los 24
  meses), no hay suspension.
"""

from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from app.engine.interest.provider import RateProvider
from app.engine.interest.rate import Rate
from app.engine.temporal.calendar import CalendarUtils, PerfilCalendario

MESES_TOPE_SUSPENSIVO = 24
# Termino de apelacion de la sentencia (CPACA art. 247 num. 1; CGP art. 302): 10
# dias habiles judiciales desde la notificacion, mas un dia habil para la ejecutoria.
DIAS_HABILES_APELACION = 10
DIAS_HABILES_EJECUTORIA = 1

FUENTE_TOPE_SUSPENSIVO = (
    "Interés suspendido por el art. 634, par. 2 del E.T.: desde el mes 24 de la "
    "admisión de la demanda hasta la ejecutoria de la providencia que pone fin al proceso"
)


class BordeSuspension(StrEnum):
    """Parametro `borde_suspension` (Sprint 79 P4)."""

    INCLUSIVO_INICIO_Y_FIN = "INCLUSIVO_INICIO_Y_FIN"
    EXCLUSIVO_FIN = "EXCLUSIVO_FIN"


_TASA_CERO = Rate(Decimal("0"))


def calcular_fecha_tope_24m(fecha_admision_demanda: date) -> date:
    """fecha_admision_demanda + 24 meses calendario (dia topado al fin de mes)."""
    total_meses = fecha_admision_demanda.month - 1 + MESES_TOPE_SUSPENSIVO
    return CalendarUtils.safe_create_date(
        fecha_admision_demanda.year + total_meses // 12,
        total_meses % 12 + 1,
        fecha_admision_demanda.day,
    )


def estimar_fecha_ejecutoria(fecha_notificacion_sentencia: date) -> date:
    """Ejecutoria estimada sin constancia: vencimiento del termino de apelacion (10
    dias habiles judiciales desde la notificacion) mas un dia habil."""
    vencimiento_apelacion = CalendarUtils.sumar_dias_habiles(
        fecha_notificacion_sentencia, DIAS_HABILES_APELACION, PerfilCalendario.ADMINISTRATIVO
    )
    return CalendarUtils.sumar_dias_habiles(
        vencimiento_apelacion, DIAS_HABILES_EJECUTORIA, PerfilCalendario.ADMINISTRATIVO
    )


def calcular_fecha_reanudacion_interes(
    fecha_ejecutoria: date,
    borde: BordeSuspension = BordeSuspension.INCLUSIVO_INICIO_Y_FIN,
) -> date:
    """Primer dia en que el interes vuelve a causarse: el dia siguiente a la
    ejecutoria (borde inclusivo) o la propia ejecutoria (EXCLUSIVO_FIN)."""
    if borde is BordeSuspension.EXCLUSIVO_FIN:
        return fecha_ejecutoria
    return fecha_ejecutoria + timedelta(days=1)


class RateProviderConTopeSuspensivo(RateProvider):
    """Decorador de un RateProvider: devuelve 0% (con FUENTE_TOPE_SUSPENSIVO)
    para cada dia del periodo suspendido y delega en `base` para el resto.
    Se usa un decorador (y no periodos extra en el MemoryRateProvider) porque
    MemoryRateProvider asume periodos no solapados."""

    def __init__(
        self,
        base: RateProvider,
        fecha_tope_24m: date,
        fecha_reanudacion_interes: date | None,
    ):
        self._base = base
        self._fecha_tope_24m = fecha_tope_24m
        self._fecha_reanudacion_interes = fecha_reanudacion_interes

    def esta_suspendido(self, target_date: date) -> bool:
        if target_date <= self._fecha_tope_24m:
            return False
        return (
            self._fecha_reanudacion_interes is None
            or target_date < self._fecha_reanudacion_interes
        )

    def get_rate(self, target_date: date) -> Rate:
        if self.esta_suspendido(target_date):
            return _TASA_CERO
        return self._base.get_rate(target_date)

    def get_rate_source(self, target_date: date) -> str:
        if self.esta_suspendido(target_date):
            return FUENTE_TOPE_SUSPENSIVO
        return self._base.get_rate_source(target_date)
