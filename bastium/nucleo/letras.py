"""Cifras y fechas en letras, como se escriben en contratos y escritos judiciales.

`monto_en_letras(Decimal("1500000"))`
    -> "UN MILLÓN QUINIENTOS MIL PESOS M/CTE ($1.500.000,00)"

Reglas del español aplicadas (RAE, Diccionario panhispánico de dudas, «millón»; «uno»):
- Apócope ante sustantivo masculino: «un peso», «veintiún pesos», «ciento un mil».
- «millón/millones» llevan «de» cuando no les sigue otra cifra: «dos millones de pesos»,
  pero «dos millones quinientos mil pesos».
- Escala larga: mil millones = 10^9; billón = 10^12.
Determinista y sin dependencias: lo verifica una tabla fija de casos en las pruebas.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from bastium.nucleo.dinero import a_decimal, centavos, formatear_moneda

_UNIDADES = (
    "cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve",
    "diez", "once", "doce", "trece", "catorce", "quince", "dieciséis", "diecisiete",
    "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós", "veintitrés",
    "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve",
)
_DECENAS = ("", "", "", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta",
            "noventa")
_CENTENAS = ("", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos",
             "seiscientos", "setecientos", "ochocientos", "novecientos")
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre")
_LIMITE = 10**18


def _menor_mil(n: int) -> str:
    if n == 0:
        return ""
    if n == 100:
        return "cien"
    centena, resto = divmod(n, 100)
    partes = [_CENTENAS[centena]] if centena else []
    if resto:
        if resto < 30:
            partes.append(_UNIDADES[resto])
        else:
            decena, unidad = divmod(resto, 10)
            partes.append(_DECENAS[decena] + (f" y {_UNIDADES[unidad]}" if unidad else ""))
    return " ".join(partes)


def _apocopar(texto: str) -> str:
    """«uno» final -> «un»; «veintiuno» final -> «veintiún» (ante sustantivo masculino)."""
    if texto.endswith("veintiuno"):
        return texto[: -len("veintiuno")] + "veintiún"
    if texto == "uno" or texto.endswith(" uno"):
        return texto[:-3] + "un"
    return texto


def _menor_millon(n: int) -> str:
    miles, resto = divmod(n, 1000)
    partes = []
    if miles == 1:
        partes.append("mil")
    elif miles > 1:
        partes.append(f"{_apocopar(_menor_mil(miles))} mil")
    if resto:
        partes.append(_menor_mil(resto))
    return " ".join(partes)


def numero_en_letras(n: int, *, apocope: bool = False) -> str:
    """Entero no negativo en letras minúsculas. `apocope=True` ante sustantivo masculino."""
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError("numero_en_letras recibe un entero")
    if n < 0 or n >= _LIMITE:
        raise ValueError("Fuera de rango: 0 <= n < 10^18")
    if n == 0:
        return "cero"
    billones, resto = divmod(n, 10**12)
    millones, unidades = divmod(resto, 10**6)
    partes = []
    if billones:
        partes.append("un billón" if billones == 1 else
                      f"{_apocopar(_menor_millon(billones))} billones")
    if millones:
        partes.append("un millón" if millones == 1 else
                      f"{_apocopar(_menor_millon(millones))} millones")
    if unidades:
        texto = _menor_millon(unidades)
        partes.append(_apocopar(texto) if apocope else texto)
    return " ".join(partes)


def _pide_de(n: int) -> bool:
    """«de» tras millón/billón cuando no les sigue ninguna cifra menor."""
    return n >= 10**6 and n % 10**6 == 0


def monto_en_letras(valor: Decimal | int | str, *, moneda: str = "PESOS") -> str:
    """Monto legal en mayúsculas con la cifra entre paréntesis.

    `Decimal("1500000.50")` -> "UN MILLÓN QUINIENTOS MIL PESOS CON CINCUENTA CENTAVOS M/CTE
    ($1.500.000,50)". Negativos se rechazan: una suma adeudada nunca se escribe negativa.
    """
    monto = centavos(a_decimal(valor))
    if monto < 0:
        raise ValueError("Un monto en letras no puede ser negativo")
    enteros = int(monto)
    cents = int((monto - enteros) * 100)
    if enteros == 1:
        nombre = "PESO" if moneda == "PESOS" else moneda
    else:
        nombre = moneda
    texto = numero_en_letras(enteros, apocope=True)
    if _pide_de(enteros):
        texto += " de"
    cuerpo = f"{texto} {nombre.lower()}"
    if cents:
        cuerpo += " con " + numero_en_letras(cents, apocope=True) + (
            " centavo" if cents == 1 else " centavos"
        )
    return f"{cuerpo.upper()} M/CTE ({formatear_moneda(monto)})"


def numero_con_letras(n: int) -> str:
    """«diez (10)», como se escriben los plazos en un escrito."""
    return f"{numero_en_letras(n)} ({n})"


def fecha_larga(fecha: date) -> str:
    """«30 de noviembre de 2026»."""
    return f"{fecha.day} de {_MESES[fecha.month - 1]} de {fecha.year}"


def fecha_en_letras(fecha: date) -> str:
    """«treinta (30) de noviembre de dos mil veintiséis (2026)» (estilo notarial)."""
    dia = "primero" if fecha.day == 1 else numero_en_letras(fecha.day)
    return (
        f"{dia} ({fecha.day}) de {_MESES[fecha.month - 1]} de "
        f"{numero_en_letras(fecha.year)} ({fecha.year})"
    )


def mes_por_nombre(nombre: str) -> int:
    """«marzo» -> 3. Tolera mayúsculas y la forma «setiembre»."""
    limpio = nombre.strip().lower().replace("setiembre", "septiembre")
    if limpio not in _MESES:
        raise ValueError(f"Mes desconocido: {nombre}")
    return _MESES.index(limpio) + 1
