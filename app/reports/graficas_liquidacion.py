"""Gráficas de la liquidación para los documentos PDF y Word.

Hallazgo del despacho (01/12/2026): el documento no traía gráficas. Dos gráficas,
derivadas solo de `LiquidationResult`:

- Evolución de la deuda: capital, intereses, indexación y costas en el tiempo.
- Composición del saldo final: cuánto es capital, intereses, indexación y costas.

Devuelven la imagen PNG en bytes (nada se escribe en disco). Las cifras se convierten a
float solo para dibujar; los valores impresos en las etiquetas salen del Decimal
original con el formato colombiano.
"""

from io import BytesIO

import matplotlib

matplotlib.use("Agg")  # Sin GUI: solo se guardan imágenes.
import matplotlib.pyplot as plt
from matplotlib.dates import DateFormatter
from matplotlib.ticker import FuncFormatter

from app.core.formato import formatear_moneda, formatear_porcentaje
from app.engine.liquidation.result import LiquidationResult
from app.reports.explicacion import composicion_saldo_final, puntos_de_saldo

BORGONA = "#ae1c21"
NEGRO = "#000000"
GRIS = "#8a8580"
CREMA = "#f5f1e9"
DORADO = "#c9a96e"
# Mismo color por rubro en las dos gráficas.
COLOR_RUBRO = {
    "Capital": NEGRO,
    "Intereses": BORGONA,
    "Indexación / sanciones": GRIS,
    "Costas": DORADO,
}


def _pesos_cortos(valor: float, _posicion=None) -> str:
    """Eje Y legible: $12,5 M, $850 mil."""
    if abs(valor) >= 1_000_000:
        return f"${valor / 1_000_000:,.1f} M".replace(".", ",")
    if abs(valor) >= 1_000:
        return f"${valor / 1_000:,.0f} mil"
    return f"${valor:,.0f}"


def _a_png(figura) -> bytes:
    salida = BytesIO()
    figura.savefig(salida, format="png", dpi=150, bbox_inches="tight", facecolor=CREMA)
    plt.close(figura)
    return salida.getvalue()


def grafica_evolucion_saldo(resultado: LiquidationResult) -> bytes | None:
    """Áreas apiladas: de qué está hecha la deuda en cada momento. El interés sube
    entre movimientos y baja cuando un abono lo paga (ver `puntos_de_saldo`)."""
    puntos = puntos_de_saldo(resultado)
    if len(puntos) < 2:
        return None
    fechas = [punto.fecha for punto in puntos]
    capas = [
        ("Capital", [punto.capital for punto in puntos], NEGRO),
        ("Intereses", [punto.intereses for punto in puntos], BORGONA),
        ("Indexación / sanciones", [punto.indexacion for punto in puntos], GRIS),
        ("Costas", [punto.costas for punto in puntos], DORADO),
    ]
    capas = [capa for capa in capas if any(valor > 0 for valor in capa[1])]

    figura, eje = plt.subplots(figsize=(9, 3.4))
    figura.patch.set_facecolor(CREMA)
    eje.set_facecolor(CREMA)
    eje.stackplot(
        fechas,
        *[[float(valor) for valor in valores] for _nombre, valores, _color in capas],
        labels=[nombre for nombre, _valores, _color in capas],
        colors=[color for _nombre, _valores, color in capas],
        alpha=0.9,
        linewidth=0,
    )
    total_final = puntos[-1].capital + puntos[-1].intereses + puntos[-1].indexacion
    total_final += puntos[-1].costas
    eje.annotate(
        f"Total al corte: {formatear_moneda(total_final)}",
        xy=(fechas[-1], float(total_final)),
        xytext=(-8, 8),
        textcoords="offset points",
        ha="right",
        fontsize=8,
        color=NEGRO,
    )
    eje.set_ylim(0, float(max(
        punto.capital + punto.intereses + punto.indexacion + punto.costas for punto in puntos
    )) * 1.15)
    eje.yaxis.set_major_formatter(FuncFormatter(_pesos_cortos))
    eje.xaxis.set_major_formatter(DateFormatter("%m/%Y"))
    eje.set_title("Evolución de la deuda", color=NEGRO, fontsize=11, loc="left")
    for lado in ("top", "right"):
        eje.spines[lado].set_visible(False)
    eje.grid(axis="y", color="#d9d3c7", linewidth=0.6)
    eje.set_axisbelow(True)
    eje.legend(
        frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2),
        ncol=len(capas),
    )
    figura.autofmt_xdate()
    return _a_png(figura)


def grafica_composicion_saldo(resultado: LiquidationResult) -> bytes | None:
    """Barras horizontales con cada rubro del saldo final y su porcentaje."""
    rubros = composicion_saldo_final(resultado)
    if not rubros:
        return None
    nombres = [nombre for nombre, _valor in rubros]
    valores = [valor for _nombre, valor in rubros]
    total = sum(valores)

    figura, eje = plt.subplots(figsize=(9, 0.6 + 0.55 * len(rubros)))
    figura.patch.set_facecolor(CREMA)
    eje.set_facecolor(CREMA)
    colores = [COLOR_RUBRO.get(nombre, GRIS) for nombre in nombres]
    barras = eje.barh(nombres, [float(valor) for valor in valores], color=colores, height=0.55)
    maximo = float(max(valores))
    for barra, valor in zip(barras, valores, strict=True):
        etiqueta = f"{formatear_moneda(valor)}  ({formatear_porcentaje(valor / total * 100)})"
        eje.text(
            barra.get_width() + maximo * 0.02,
            barra.get_y() + barra.get_height() / 2,
            etiqueta, va="center", ha="left", fontsize=8, color=NEGRO,
        )
    eje.set_xlim(0, maximo * 1.6)
    eje.invert_yaxis()
    eje.set_xticks([])
    eje.set_title("Composición del saldo final", color=NEGRO, fontsize=11, loc="left")
    for lado in ("top", "right", "bottom"):
        eje.spines[lado].set_visible(False)
    return _a_png(figura)
