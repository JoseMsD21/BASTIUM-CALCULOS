"""Forma de la tasa pactada (Art. 884 C.Co.): se respeta como se pactó.

Fuente: respuesta del despacho del 27/11/2026 (Sprint 119 P5) y del 29/11/2026 (Sprint 131 P5):
- EFECTIVA_ANUAL (por defecto): efectiva compuesta, `(1 + ea)^(d / 365) - 1` con días reales.
- NOMINAL_PERIODO: tasa nominal anual, `nominal x días / 360`, sin capitalizar.
- SIMPLE_MENSUAL: tasa mensual que no se capitaliza, `mensual x días / 30`.
Motor sin base de datos (ADR-008): la tasa llega como argumento.
"""

from decimal import Decimal
from enum import StrEnum

from app.engine.interest.rate import Rate
from app.engine.interest.rate_conversion import EffectiveRateConverter


class FormaTasa(StrEnum):
    EFECTIVA_ANUAL = "EFECTIVA_ANUAL"
    NOMINAL_PERIODO = "NOMINAL_PERIODO"
    SIMPLE_MENSUAL = "SIMPLE_MENSUAL"


ETIQUETAS_FORMA_TASA = {
    FormaTasa.EFECTIVA_ANUAL: "efectiva anual (días reales sobre 365)",
    FormaTasa.NOMINAL_PERIODO: "nominal anual sin capitalizar (días sobre 360)",
    FormaTasa.SIMPLE_MENSUAL: "mensual simple sin capitalizar (días sobre 30)",
}


def normalizar_forma_tasa(valor: "str | FormaTasa | None") -> FormaTasa:
    """Valor guardado -> forma; vacío o desconocido cae en la efectiva anual (por defecto)."""
    if valor is None or valor == "":
        return FormaTasa.EFECTIVA_ANUAL
    try:
        return FormaTasa(valor)
    except ValueError:
        return FormaTasa.EFECTIVA_ANUAL


def tasa_diaria(forma: "str | FormaTasa | None", porcentaje: Decimal) -> Rate:
    """Tasa de un día a partir del porcentaje pactado, según su forma."""
    forma = normalizar_forma_tasa(forma)
    porcentaje = Decimal(str(porcentaje))
    if forma is FormaTasa.NOMINAL_PERIODO:
        return Rate(porcentaje / Decimal("100") / Decimal("360"))
    if forma is FormaTasa.SIMPLE_MENSUAL:
        return Rate(porcentaje / Decimal("100") / Decimal("30"))
    return EffectiveRateConverter.annual_to_daily(porcentaje)


def porcentaje_anual_equivalente(forma: "str | FormaTasa | None", porcentaje: Decimal) -> Decimal:
    """Porcentaje efectivo anual comparable con el tope de usura.

    EFECTIVA_ANUAL queda igual. Las demás formas no capitalizan: se toma el interés que
    realmente cobran en 365 días (diaria x 365)."""
    if normalizar_forma_tasa(forma) is FormaTasa.EFECTIVA_ANUAL:
        return Decimal(str(porcentaje))
    return tasa_diaria(forma, porcentaje).value * Decimal("365") * Decimal("100")
