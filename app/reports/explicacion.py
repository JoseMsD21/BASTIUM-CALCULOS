"""Explicación del cálculo para los documentos PDF y Word.

Hallazgo del despacho (01/12/2026): el documento traía cifras pero no explicaba cómo se
obtuvieron. Este módulo deriva la explicación SOLO de `LiquidationResult` (lo que el
motor realmente hizo), sin recalcular nada:

- `tramos_de_calculo`: de qué fecha a qué fecha corrió el interés, sobre qué capital,
  con qué tasa y cuánto dio.
- `composicion_saldo_final`: de qué está hecho el saldo que se cobra.
- `fuentes_de_tasa`: de dónde salió cada tasa (certificación, decreto, pacto).
- `METODO` y `CONVENCIONES`: textos fijos que describen el motor tal como está
  programado (`app/engine/liquidation/engine.py` y `allocation.py`).

Si cambia el motor, estos textos se actualizan en el mismo PR.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.engine.liquidation.result import LiquidationResult

_CERO = Decimal("0.00")


@dataclass(frozen=True)
class TramoDeCalculo:
    desde: date
    hasta: date
    dias: int
    capital_base: Decimal
    tasa: Decimal
    interes: Decimal
    fuente: str


def tramos_de_calculo(resultado: LiquidationResult) -> list[TramoDeCalculo]:
    """Un tramo por cada fila en la que se causó interés.

    El motor causa el interés entre el día siguiente al movimiento anterior y la fecha
    del movimiento actual (ambos incluidos), sobre el capital que quedó después del
    movimiento anterior (`LiquidationItem.capital_base` de la fila anterior)."""
    tramos = []
    items = resultado.items
    for anterior, actual in zip(items, items[1:], strict=False):
        if actual.interest_amount <= _CERO:
            continue
        dias = (actual.date - anterior.date).days
        if dias <= 0:
            continue
        tramos.append(
            TramoDeCalculo(
                desde=anterior.date + timedelta(days=1),
                hasta=actual.date,
                dias=dias,
                capital_base=anterior.capital_base,
                tasa=actual.interest_rate,
                interes=actual.interest_amount,
                fuente=actual.rate_source if actual.rate_source != "N/A" else "",
            )
        )
    return tramos


@dataclass(frozen=True)
class PuntoDeSaldo:
    fecha: date
    capital: Decimal
    intereses: Decimal
    indexacion: Decimal
    costas: Decimal


def puntos_de_saldo(resultado: LiquidationResult) -> list[PuntoDeSaldo]:
    """Saldo por rubro a lo largo del tiempo, para la gráfica de evolución.

    El motor anota el interés de un tramo en el movimiento que lo cierra. Para que la
    gráfica muestre cómo crece la deuda, cada movimiento aporta dos puntos: el saldo
    JUSTO ANTES (saldo anterior más el interés causado en el tramo) y el saldo
    después del movimiento. Entre un movimiento y el siguiente el interés crece de
    forma lineal (exacto con tasa fija; aproximado si la tasa cambia en el tramo)."""
    puntos: list[PuntoDeSaldo] = []
    anterior = None
    for item in resultado.items:
        deuda = item.balance.debt
        if anterior is not None and (item.interest_amount > _CERO) and item.date > anterior.fecha:
            puntos.append(
                PuntoDeSaldo(
                    fecha=item.date,
                    capital=anterior.capital,
                    intereses=anterior.intereses + item.interest_amount,
                    indexacion=anterior.indexacion,
                    costas=anterior.costas,
                )
            )
        actual = PuntoDeSaldo(
            fecha=item.date,
            capital=deuda.principal,
            intereses=deuda.interest,
            indexacion=deuda.indexation,
            costas=deuda.costas,
        )
        puntos.append(actual)
        anterior = actual
    return puntos


def composicion_saldo_final(resultado: LiquidationResult) -> list[tuple[str, Decimal]]:
    """Rubros del saldo final con valor mayor que cero, en el orden en que se cobran."""
    if resultado.is_empty():
        return []
    deuda = resultado.final_balance()
    rubros = [
        ("Capital", deuda.principal),
        ("Intereses", deuda.interest),
        ("Indexación / sanciones", deuda.indexation),
        ("Costas", deuda.costas),
    ]
    return [(nombre, valor) for nombre, valor in rubros if valor > _CERO]


def fuentes_de_tasa(resultado: LiquidationResult) -> list[str]:
    """Fuentes distintas de las tasas usadas, en orden de aparición."""
    fuentes: list[str] = []
    for item in resultado.items:
        fuente = item.rate_source
        if fuente and fuente != "N/A" and fuente not in fuentes:
            fuentes.append(fuente)
    return fuentes


def fecha_de_corte(resultado: LiquidationResult) -> date | None:
    return resultado.items[-1].date if resultado.items else None


METODO = [
    (
        "Interés por tramos",
        "La liquidación avanza en orden cronológico. Entre un movimiento y el siguiente "
        "(cuota, abono, costas, indexación o corte) se causa interés día por día: cada día "
        "suma el capital base por la tasa diaria vigente ese día. El tramo va desde el día "
        "siguiente al movimiento anterior hasta la fecha del movimiento, ambos incluidos.",
    ),
    (
        "Tasa diaria",
        "La tasa anual se convierte a diaria según su naturaleza: el interés legal civil "
        "(6 %) y las tasas pactadas sin capitalización se dividen entre 365; las tasas "
        "efectivas anuales, como la tasa de usura certificada o la DTF, se convierten con "
        "(1 + tasa efectiva anual)^(1/365) − 1. Se cuentan días reales del calendario.",
    ),
    (
        "Redondeo",
        "Los cálculos se hacen con precisión decimal completa, sin aproximaciones de "
        "computador, y se redondean una sola vez al final de cada tramo, al centavo, "
        "hacia arriba desde la mitad (ROUND_HALF_UP).",
    ),
    (
        "Imputación de abonos",
        "Cada abono se aplica en su fecha, primero a las costas aprobadas, luego a la "
        "indexación o sanciones, luego a los intereses y por último al capital. En la "
        "liquidación tramo a tramo de suma única los intereses se pagan antes que la "
        "indexación. Si el abono supera la deuda, el excedente queda como saldo a favor "
        "del deudor.",
    ),
    (
        "Costas",
        "Las costas procesales se suman al total pero nunca generan interés.",
    ),
    (
        "Prescripción",
        "Las obligaciones cuyo plazo de prescripción o caducidad ya venció a la fecha de "
        "corte se siguen liquidando, pero se marcan en rojo como no exigibles para que el "
        "abogado decida.",
    ),
]


CONVENCIONES = [
    ("Fecha", "Fecha del movimiento (día/mes/año)."),
    ("Concepto", "Cuota, obligación, abono, costas, indexación o corte de la liquidación."),
    (
        "Base capital",
        "Capital que genera interés después del movimiento. No incluye costas ni "
        "intereses.",
    ),
    (
        "Tasa",
        "Tasa DIARIA aplicada en la fecha del movimiento, con seis decimales (un 6 % "
        "anual simple es 0,016438 % diario). En la liquidación tramo a tramo es la tasa "
        "mensual.",
    ),
    ("Interés", "Interés causado en el tramo que termina en esa fecha."),
    (
        "Indexación / sanciones",
        "Actualización del capital por IPC, o sanción tributaria, causada en ese "
        "movimiento.",
    ),
    ("Pago", "Valor del abono efectivamente aplicado a la deuda."),
    ("Saldo capital / interés / total", "Lo que se debe justo después del movimiento."),
    ("Fila en rojo", "Obligación prescrita o caducada: se muestra pero no es exigible."),
    (
        "Cifras",
        "Pesos colombianos con punto de miles y coma decimal ($1.500.000,00); "
        "porcentajes con coma decimal (6,00 %).",
    ),
]
