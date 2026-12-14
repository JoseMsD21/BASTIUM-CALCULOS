"""Salario integral: piso de 13 SMMLV (CST art. 132, Ley 50 de 1990 art. 18).

Fuente: respuesta del despacho del 27/11/2026, Sprint 122 P3: "Piso de 13 SMMLV: 10 SMMLV + 30 %
de factor prestacional". Motor sin base de datos (ADR-008): el SMMLV llega como argumento.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.engine.math.rounding import Rounding

SMMLV_BASE_INTEGRAL = Decimal("10")
FACTOR_PRESTACIONAL = Decimal("0.30")


@dataclass(frozen=True)
class SalarioIntegralResult:
    salario_mensual: Decimal
    piso_mensual: Decimal
    salario_minimo_ordinario: Decimal
    factor_prestacional_minimo: Decimal
    cumple_piso: bool
    faltante: Decimal
    alertas: tuple[str, ...]


def calcular_salario_integral(salario_mensual: Decimal, smmlv: Decimal) -> SalarioIntegralResult:
    """Verifica un salario integral contra el piso de 13 SMMLV (10 SMMLV + 30 %)."""
    if salario_mensual <= 0:
        raise ValueError("El salario debe ser positivo")
    if smmlv <= 0:
        raise ValueError("El SMMLV debe ser positivo")
    ordinario = Rounding.money(SMMLV_BASE_INTEGRAL * smmlv)
    factor = Rounding.money(ordinario * FACTOR_PRESTACIONAL)
    piso = ordinario + factor
    cumple = salario_mensual >= piso
    faltante = Decimal("0.00") if cumple else Rounding.money(piso - salario_mensual)
    alertas: tuple[str, ...] = ()
    if not cumple:
        alertas = (
            "El salario integral no alcanza el piso de 13 SMMLV (10 SMMLV más 30 % de factor "
            "prestacional, CST art. 132): faltan " + str(faltante),
        )
    return SalarioIntegralResult(
        salario_mensual=salario_mensual,
        piso_mensual=piso,
        salario_minimo_ordinario=ordinario,
        factor_prestacional_minimo=factor,
        cumple_piso=cumple,
        faltante=faltante,
        alertas=alertas,
    )
