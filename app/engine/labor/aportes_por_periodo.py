"""Aportes a pensión y salud con la tarifa del período de causación.

La tarifa depende del período en que se causó el aporte, no de la fecha de pago
(respuesta del despacho del 27/11/2026, Sprint 119 P3). Antes de 2003 no hay tabla
verificada: el período queda bloqueado con una alerta. El Fondo de Solidaridad
Pensional es un módulo aparte y no entra aquí. Motor sin base de datos (ADR-008): las
tarifas son constantes de la norma.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.engine.math.rounding import Rounding

ALERTA_TARIFA_ANTERIOR_2003 = "Tarifa anterior a 2003 pendiente de carga"

DIAS_MES_COMERCIAL = 30

# Pensión total (% del IBC) por año de causación; desde 2008, 16 %.
_PENSION_POR_ANIO = {
    2003: Decimal("0.135"),
    2004: Decimal("0.145"),
    2005: Decimal("0.150"),
    2006: Decimal("0.155"),
    2007: Decimal("0.155"),
}
_PENSION_DESDE_2008 = Decimal("0.160")

# Salud: 12 % hasta 2006 y 12,5 % desde 2007 (Ley 1122 de 2007, art. 10).
_SALUD_HASTA_2006 = Decimal("0.120")
_SALUD_DESDE_2007 = Decimal("0.125")

# Parte del trabajador: 25 % de la pensión (Ley 100, art. 20, mod. Ley 797) y 4 % del IBC
# en salud; el resto es del empleador.
_PROPORCION_TRABAJADOR_PENSION = Decimal("0.25")
_TARIFA_SALUD_TRABAJADOR = Decimal("0.04")

_CERO = Decimal("0.00")


@dataclass(frozen=True)
class AportesPeriodo:
    periodo: date
    ibc: Decimal
    dias: int
    bloqueado: bool
    pension_total: Decimal
    pension_empleador: Decimal
    pension_trabajador: Decimal
    salud_total: Decimal
    salud_empleador: Decimal
    salud_trabajador: Decimal
    alertas: tuple[str, ...] = ()

    @property
    def total(self) -> Decimal:
        return self.pension_total + self.salud_total


def tarifa_pension_total(periodo: date) -> Decimal | None:
    """Tarifa total de pensión (empleador + trabajador) del período; None antes de 2003."""
    if periodo.year < 2003:
        return None
    return _PENSION_POR_ANIO.get(periodo.year, _PENSION_DESDE_2008)


def tarifa_salud_total(periodo: date) -> Decimal | None:
    """Tarifa total de salud del período; None antes de 2003."""
    if periodo.year < 2003:
        return None
    return _SALUD_HASTA_2006 if periodo.year <= 2006 else _SALUD_DESDE_2007


def calcular_aportes_periodo(
    ibc: Decimal, periodo: date, dias: int = DIAS_MES_COMERCIAL
) -> AportesPeriodo:
    """Aportes de un período con la tarifa de su año, empleador y trabajador por separado.

    Redondea una vez por componente; la parte del empleador es el total menos la del
    trabajador, para que siempre sumen el total.
    """
    if not 0 <= dias <= DIAS_MES_COMERCIAL:
        raise ValueError("Los días del período deben estar entre 0 y 30.")
    pension = tarifa_pension_total(periodo)
    salud = tarifa_salud_total(periodo)
    if pension is None or salud is None:
        return AportesPeriodo(
            periodo, ibc, dias, True, _CERO, _CERO, _CERO, _CERO, _CERO, _CERO,
            (ALERTA_TARIFA_ANTERIOR_2003,),
        )  # fmt: skip
    factor = Decimal(dias) / Decimal(DIAS_MES_COMERCIAL)
    pension_total = Rounding.money(ibc * pension * factor)
    pension_trabajador = Rounding.money(ibc * pension * _PROPORCION_TRABAJADOR_PENSION * factor)
    salud_total = Rounding.money(ibc * salud * factor)
    salud_trabajador = Rounding.money(ibc * _TARIFA_SALUD_TRABAJADOR * factor)
    return AportesPeriodo(
        periodo=periodo,
        ibc=ibc,
        dias=dias,
        bloqueado=False,
        pension_total=pension_total,
        pension_empleador=pension_total - pension_trabajador,
        pension_trabajador=pension_trabajador,
        salud_total=salud_total,
        salud_empleador=salud_total - salud_trabajador,
        salud_trabajador=salud_trabajador,
    )
