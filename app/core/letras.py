"""Cifras en letras para documentos judiciales.

Pedido del despacho (respuesta del 29/11/2026, Sprint 131): toda cifra total se imprime
también en letras, con el formato "Un millón quinientos mil pesos con 00/100 M/CTE
($1.500.000,00)". Escala larga del español de Colombia: mil millones = 10^9,
billón = 10^12. Los centavos se redondean con ROUND_HALF_UP, igual que en
`app/core/formato.py`. Función determinista: nunca usa float.
"""

from decimal import ROUND_HALF_UP, Decimal

from app.core.formato import formatear_moneda

_UNIDADES = (
    "cero",
    "uno",
    "dos",
    "tres",
    "cuatro",
    "cinco",
    "seis",
    "siete",
    "ocho",
    "nueve",
    "diez",
    "once",
    "doce",
    "trece",
    "catorce",
    "quince",
    "dieciséis",
    "diecisiete",
    "dieciocho",
    "diecinueve",
    "veinte",
    "veintiuno",
    "veintidós",
    "veintitrés",
    "veinticuatro",
    "veinticinco",
    "veintiséis",
    "veintisiete",
    "veintiocho",
    "veintinueve",
)
_DECENAS = (
    "",
    "",
    "",
    "treinta",
    "cuarenta",
    "cincuenta",
    "sesenta",
    "setenta",
    "ochenta",
    "noventa",
)
_CENTENAS = (
    "",
    "ciento",
    "doscientos",
    "trescientos",
    "cuatrocientos",
    "quinientos",
    "seiscientos",
    "setecientos",
    "ochocientos",
    "novecientos",
)
_CENTAVOS = Decimal("0.01")


def _menor_de_mil(numero: int) -> str:
    if numero == 100:
        return "cien"
    centenas, resto = divmod(numero, 100)
    partes = []
    if centenas:
        partes.append(_CENTENAS[centenas])
    if resto:
        if resto < 30:
            partes.append(_UNIDADES[resto])
        else:
            decenas, unidades = divmod(resto, 10)
            texto = _DECENAS[decenas]
            if unidades:
                texto += f" y {_UNIDADES[unidades]}"
            partes.append(texto)
    return " ".join(partes)


def _apocopar(texto: str) -> str:
    """'uno' delante de un sustantivo pierde la o: 'veintiún mil', 'un millón'."""
    if texto.endswith("veintiuno"):
        return texto[: -len("veintiuno")] + "veintiún"
    if texto.endswith("uno"):
        return texto[:-1]
    return texto


def _menor_de_millon(numero: int) -> str:
    miles, resto = divmod(numero, 1000)
    partes = []
    if miles == 1:
        partes.append("mil")
    elif miles:
        partes.append(f"{_apocopar(_menor_de_mil(miles))} mil")
    if resto:
        partes.append(_menor_de_mil(resto))
    return " ".join(partes)


def numero_en_letras(numero: int) -> str:
    """Entero no negativo en letras, en minúscula: 1500000 -> 'un millón quinientos mil'."""
    if numero < 0:
        raise ValueError("Solo se escriben en letras cifras no negativas.")
    if numero == 0:
        return "cero"
    billones, resto = divmod(numero, 10**12)
    millones, resto = divmod(resto, 10**6)
    partes = []
    if billones:
        texto = _apocopar(numero_en_letras(billones))
        partes.append("un billón" if billones == 1 else f"{texto} billones")
    if millones:
        texto = _apocopar(_menor_de_millon(millones))
        partes.append("un millón" if millones == 1 else f"{texto} millones")
    if resto:
        partes.append(_menor_de_millon(resto))
    return " ".join(partes)


ESTILOS = ("liquidacion", "escrito")


def monto_en_letras(valor, estilo: str = "liquidacion") -> str:
    """Monto en letras con la cifra entre paréntesis, en uno de dos estilos:

    - `"liquidacion"` (PDF y Word de la liquidación): `Decimal("2000000.50")` ->
      'Dos millones de pesos con 50/100 M/CTE ($2.000.000,50)'.
    - `"escrito"` (demandas y memoriales del gestor, como los escribe el despacho):
      'DOS MILLONES DE PESOS CON CINCUENTA CENTAVOS M/CTE ($2.000.000,50)'; sin centavos no
      se nombran ('UN MILLÓN DE PESOS M/CTE ($1.000.000,00)').
    """
    if estilo not in ESTILOS:
        raise ValueError(f"Estilo de monto en letras desconocido: {estilo}")
    monto = (valor if isinstance(valor, Decimal) else Decimal(str(valor))).quantize(
        _CENTAVOS, rounding=ROUND_HALF_UP
    )
    if monto < 0:
        raise ValueError("Solo se escriben en letras montos no negativos.")
    pesos = int(monto)
    centavos = int((monto - pesos) * 100)

    letras = numero_en_letras(pesos)
    if pesos == 1:
        texto = "un peso"
    elif pesos and pesos % 10**6 == 0:
        # "dos millones de pesos", "un millón de pesos", "mil millones de pesos".
        texto = f"{_apocopar(letras)} de pesos"
    else:
        texto = f"{_apocopar(letras)} pesos"
    if estilo == "escrito":
        if centavos:
            nombre = "centavo" if centavos == 1 else "centavos"
            texto += f" con {_apocopar(numero_en_letras(centavos))} {nombre}"
        return f"{texto.upper()} M/CTE ({formatear_moneda(monto)})"
    texto = texto[0].upper() + texto[1:]
    return f"{texto} con {centavos:02d}/100 M/CTE ({formatear_moneda(monto)})"
