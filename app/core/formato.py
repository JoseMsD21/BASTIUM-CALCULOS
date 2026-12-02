"""Formato colombiano de cifras para mostrar (Sprint 131-A).

Única fuente del formato de moneda y porcentaje que ven los usuarios, en pantalla y
en los reportes PDF/Word. Respuesta del despacho del 27/11/2026 (Sprint 129):
moneda `$1.500.000,00` (punto de miles, coma decimal, siempre dos decimales),
negativos `\u2212$1.500.000,00`, porcentajes `6,00\u00a0%` (espacio duro antes del signo)
y tasas técnicas largas con diez decimales solo en el anexo de parámetros.

El redondeo a 2 decimales es SIEMPRE ROUND_HALF_UP (política oficial del proyecto),
explícito y sin depender del contexto `Decimal` activo. Solo es presentación: nunca
se usa para calcular.
"""

from decimal import ROUND_HALF_UP, Decimal

_CENTAVOS = Decimal("0.01")
_DIEZ_DECIMALES = Decimal("0.0000000001")
MENOS = "\u2212"
ESPACIO_DURO = "\u00a0"


def _a_decimal(valor) -> Decimal:
    numero = valor if isinstance(valor, Decimal) else Decimal(str(valor))
    return numero.quantize(_CENTAVOS, rounding=ROUND_HALF_UP)


def _a_colombiano(texto: str) -> str:
    """Cambia `1,500.00` (formato de Python) por `1.500,00`."""
    return texto.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def formatear_moneda(valor) -> str:
    """`Decimal("1500000")` -> `"$1.500.000,00"`; negativo -> `"\u2212$1.500.000,00"`."""
    numero = _a_decimal(valor)
    texto = _a_colombiano(f"{abs(numero):,.2f}")
    return f"{MENOS}${texto}" if numero < 0 else f"${texto}"


def formatear_porcentaje(valor) -> str:
    """`Decimal("6")` -> `"6,00\u00a0%"`."""
    numero = _a_decimal(valor)
    texto = _a_colombiano(f"{abs(numero):,.2f}")
    return f"{MENOS}{texto}{ESPACIO_DURO}%" if numero < 0 else f"{texto}{ESPACIO_DURO}%"


def formatear_tasa_periodo(valor) -> str:
    """Tasa diaria o mensual con seis decimales: `0,016438 %` (detalle por tramo)."""
    numero = (valor if isinstance(valor, Decimal) else Decimal(str(valor))).quantize(
        Decimal("0.000001"), rounding=ROUND_HALF_UP
    )
    texto = _a_colombiano(f"{abs(numero):,.6f}")
    return f"{MENOS}{texto}{ESPACIO_DURO}%" if numero < 0 else f"{texto}{ESPACIO_DURO}%"


def formatear_tasa_tecnica(valor) -> str:
    """Tasa técnica larga (anexo de parámetros): diez decimales, `0,4867550565\u00a0%`."""
    numero = (valor if isinstance(valor, Decimal) else Decimal(str(valor))).quantize(
        _DIEZ_DECIMALES, rounding=ROUND_HALF_UP
    )
    texto = _a_colombiano(f"{abs(numero):,.10f}")
    return f"{MENOS}{texto}{ESPACIO_DURO}%" if numero < 0 else f"{texto}{ESPACIO_DURO}%"
