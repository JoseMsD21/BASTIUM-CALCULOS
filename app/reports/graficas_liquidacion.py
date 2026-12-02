"""Gráficas de la liquidación para los documentos PDF y Word.

Hallazgo del despacho (01/12/2026): el documento no traía gráficas. Dos gráficas,
derivadas solo de `LiquidationResult`:

- Evolución del saldo: capital, intereses y total después de cada movimiento.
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
from app.reports.explicacion import composicion_saldo_final

BORGONA = "#ae1c21"
NEGRO = "#000000"
GRIS = "#8a8580"
CREMA = "#f5f1e9"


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
    """Saldo de capital, de intereses y total después de cada movimiento."""
    if len(resultado.items) < 2:
        return None
    fechas = [item.date for item in resultado.items]
    capital = [float(item.balance.debt.principal) for item in resultado.items]
    intereses = [float(item.balance.debt.interest) for item in resultado.items]
    total = [float(item.balance.debt.total()) for item in resultado.items]

    figura, eje = plt.subplots(figsize=(9, 3.2))
    figura.patch.set_facecolor(CREMA)
    eje.set_facecolor(CREMA)
    eje.step(fechas, total, where="post", color=BORGONA, linewidth=2.2, label="Saldo total")
    eje.step(fechas, capital, where="post", color=NEGRO, linewidth=1.4, label="Capital")
    eje.step(
        fechas, intereses, where="post", color=GRIS, linewidth=1.4, linestyle="--",
        label="Intereses",
    )
    eje.yaxis.set_major_formatter(FuncFormatter(_pesos_cortos))
    eje.xaxis.set_major_formatter(DateFormatter("%m/%Y"))
    eje.set_title("Evolución del saldo", color=NEGRO, fontsize=11, loc="left")
    eje.spines["top"].set_visible(False)
    eje.spines["right"].set_visible(False)
    eje.grid(axis="y", color="#d9d3c7", linewidth=0.6)
    eje.legend(
        frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=3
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
    colores = [BORGONA if indice == 0 else NEGRO for indice in range(len(rubros))]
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
