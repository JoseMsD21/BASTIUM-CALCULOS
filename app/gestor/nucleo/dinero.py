"""Dinero en `Decimal`: conversión estricta, lectura de cifras digitadas y formato es-CO.

La lectura (`leer_monto`) es deliberadamente desconfiada: una cifra ambigua se rechaza con
un mensaje claro en vez de adivinar. Un dígito mal leído en una liquidación es un error
que llega al juzgado.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.core.formato import formatear_moneda, formatear_porcentaje
from app.gestor.nucleo.errores import DatoInvalido

CENTAVO = Decimal("0.01")

__all__ = [
    "CENTAVO",
    "a_decimal",
    "centavos",
    "formatear_moneda",
    "formatear_porcentaje",
    "leer_monto",
]


def a_decimal(valor: object) -> Decimal:
    """Convierte a `Decimal` sin pasar nunca por `float`.

    Acepta `Decimal`, `int` y `str` con punto decimal (formato interno, no el digitado).
    Rechaza `float` y `bool` porque introducen error binario o son un descuido.
    """
    if isinstance(valor, bool) or isinstance(valor, float):
        raise TypeError("Bastium no acepta float ni bool como dinero; use Decimal o texto.")
    if isinstance(valor, Decimal):
        resultado = valor
    elif isinstance(valor, int):
        resultado = Decimal(valor)
    elif isinstance(valor, str):
        try:
            resultado = Decimal(valor.strip())
        except InvalidOperation as exc:
            raise DatoInvalido(f"«{valor}» no es un número válido.") from exc
    else:
        raise TypeError(f"Tipo no admitido como dinero: {type(valor).__name__}")
    if not resultado.is_finite():
        raise DatoInvalido("El valor debe ser un número finito.")
    return resultado


def centavos(valor: Decimal) -> Decimal:
    """Redondea a centavos con ROUND_HALF_UP (política única del proyecto)."""
    return a_decimal(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)


_LIMPIAR = re.compile(r"[\s $]|COP|cop|pesos?", re.IGNORECASE)


def leer_monto(texto: str) -> Decimal:
    """Lee una cifra digitada por una persona en Colombia y la devuelve en `Decimal`.

    Reglas (es-CO: punto de miles, coma decimal):
    - `1.500.000`, `1.500.000,50`, `$ 1.500.000,50`, `1500000` y `1500000,5` son válidas.
    - Con punto y coma a la vez, el último signo es el decimal (`1,500,000.50` también se
      acepta, pero solo si los grupos de miles están completos).
    - Un único punto seguido de exactamente tres dígitos es separador de miles (`1.500`).
    - Un único punto seguido de uno o dos dígitos (`1500.5`) es ambiguo y se rechaza.
    - Grupos de miles incompletos (`1.50.000`) se rechazan.
    """
    if not isinstance(texto, str):
        raise TypeError("leer_monto recibe texto")
    limpio = _LIMPIAR.sub("", texto)
    negativo = limpio.startswith(("-", "−"))
    limpio = limpio.lstrip("-−")
    if not limpio or not re.fullmatch(r"[0-9.,]+", limpio):
        raise DatoInvalido(f"«{texto}» no es una cifra. Escriba solo números, puntos y coma.")

    if "." in limpio and "," in limpio:
        decimal_sep = "." if limpio.rfind(".") > limpio.rfind(",") else ","
    elif "," in limpio:
        decimal_sep = ","
        if limpio.count(",") > 1:
            raise DatoInvalido(
                f"«{texto}» tiene varias comas. En Colombia la coma separa los centavos."
            )
    elif "." in limpio:
        partes = limpio.split(".")
        if len(partes) == 2 and len(partes[1]) in (1, 2):
            raise DatoInvalido(
                f"«{texto}» es ambiguo: ¿el punto separa miles o centavos? "
                "Use coma para los centavos (1500,50) o punto para miles (1.500)."
            )
        decimal_sep = None
    else:
        decimal_sep = None

    miles_sep = "," if decimal_sep == "." else "."
    if decimal_sep:
        entero, _, fraccion = limpio.rpartition(decimal_sep)
        if not fraccion.isdigit() or len(fraccion) > 2:
            raise DatoInvalido(f"«{texto}»: los centavos deben ser uno o dos dígitos.")
    else:
        entero, fraccion = limpio, ""
    if miles_sep in entero:
        grupos = entero.split(miles_sep)
        if not (1 <= len(grupos[0]) <= 3) or any(len(g) != 3 for g in grupos[1:]):
            raise DatoInvalido(
                f"«{texto}»: los puntos de miles no están bien ubicados (grupos de tres dígitos)."
            )
        entero = "".join(grupos)
    if not entero.isdigit():
        raise DatoInvalido(f"«{texto}» no es una cifra válida.")
    valor = Decimal(f"{entero}.{fraccion}") if fraccion else Decimal(entero)
    return -valor if negativo else valor
