"""Gráficas de la liquidación para los documentos PDF y Word.

Hallazgo del despacho (01/12/2026): el documento no traía gráficas. Dos gráficas,
derivadas solo de `LiquidationResult`:

- Cómo se llega al total: capital + intereses + costas − abonos = total adeudado.
- Composición del saldo final: cuánto es capital, intereses, indexación y costas.

Devuelven la imagen PNG en bytes (nada se escribe en disco). Las cifras se convierten a
float solo para dibujar; los valores impresos en las etiquetas salen del Decimal
original con el formato colombiano.
"""

from decimal import Decimal
from io import BytesIO

import matplotlib

matplotlib.use("Agg")  # Sin GUI: solo se guardan imágenes.
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from app.core.formato import formatear_moneda, formatear_porcentaje
from app.core.paleta_documentos import BORGONA, HUESO, TINTA
from app.engine.liquidation.result import LiquidationResult
from app.reports.explicacion import composicion_saldo_final, pasos_hacia_el_total

NEGRO = TINTA
GRIS = "#8a8580"
CREMA = HUESO
DORADO = "#c9a96e"
VERDE = "#4f7a5a"  # lo que resta: abonos
ROJO_CLARO = "#d9646a"  # intereses; el borgoña queda para el total
# Mismo color por rubro en las dos gráficas.
COLOR_RUBRO = {
    "Capital": NEGRO,
    "Intereses": ROJO_CLARO,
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


def _tabla_al_pie(eje, encabezados: list[str], filas: list[list[str]], desplazamiento: float):
    """Tabla con las cifras exactas de la gráfica, debajo del eje (regla del despacho:
    la gráfica del juzgado nunca va sola). `desplazamiento` baja la tabla, en alto de eje."""
    alto = 0.16 * (len(filas) + 1)
    tabla = eje.table(
        cellText=filas,
        colLabels=encabezados,
        cellLoc="center",
        bbox=[0, -desplazamiento - alto, 1, alto],
    )
    tabla.auto_set_font_size(False)
    tabla.set_fontsize(8)
    for (fila, _columna), celda in tabla.get_celld().items():
        celda.set_edgecolor(TINTA)
        celda.set_linewidth(0.5)
        celda.set_facecolor(HUESO)
        celda.get_text().set_color(TINTA)
        if fila == 0:
            celda.get_text().set_fontweight("bold")
    return tabla


def _a_png(figura) -> bytes:
    salida = BytesIO()
    figura.savefig(salida, format="png", dpi=150, bbox_inches="tight", facecolor=CREMA)
    plt.close(figura)
    return salida.getvalue()


def grafica_evolucion_saldo(resultado: LiquidationResult) -> bytes | None:
    """Gráfica de puente "Cómo se llega al total": cada barra suma o resta desde la
    anterior (capital + intereses + costas − abonos = total), con su valor encima.
    Se conserva el nombre de la función por compatibilidad con los llamadores."""
    pasos = pasos_hacia_el_total(resultado)
    if len(pasos) < 2:
        return None

    figura, eje = plt.subplots(figsize=(9, 3.6))
    figura.patch.set_facecolor(CREMA)
    eje.set_facecolor(CREMA)
    acumulado = Decimal("0")
    maximo = Decimal("0")
    for indice, (nombre, valor) in enumerate(pasos):
        es_total = indice == len(pasos) - 1
        if es_total:
            base, alto, color = Decimal("0"), valor, BORGONA
            texto = formatear_moneda(valor)
        else:
            base = acumulado if valor >= 0 else acumulado + valor
            alto = abs(valor)
            color = VERDE if valor < 0 else COLOR_RUBRO.get(nombre, GRIS)
            signo = "" if indice == 0 else ("+ " if valor >= 0 else "− ")
            texto = f"{signo}{formatear_moneda(abs(valor))}"
            acumulado += valor
        maximo = max(maximo, base + alto)
        eje.bar(indice, float(alto), bottom=float(base), color=color, width=0.6)
        eje.text(
            indice,
            float(base + alto),
            texto,
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold" if es_total else "normal",
            color=NEGRO,
        )
        if not es_total:
            # Línea punteada que une el nivel alcanzado con la barra siguiente.
            eje.plot(
                [indice + 0.3, indice + 0.7],
                [float(acumulado)] * 2,
                color=GRIS,
                linewidth=0.8,
                linestyle=":",
            )
    eje.set_xticks(range(len(pasos)))
    eje.set_xticklabels([nombre for nombre, _valor in pasos], fontsize=9)
    eje.set_ylim(0, float(maximo) * 1.15)
    eje.yaxis.set_major_formatter(FuncFormatter(_pesos_cortos))
    eje.set_title("Cómo se llega al total adeudado", color=NEGRO, fontsize=11, loc="left")
    for lado in ("top", "right"):
        eje.spines[lado].set_visible(False)
    eje.grid(axis="y", color="#d9d3c7", linewidth=0.6)
    eje.set_axisbelow(True)
    valores_pie = [
        formatear_moneda(valor)
        if indice == 0 or indice == len(pasos) - 1
        else ("+ " if valor >= 0 else "− ") + formatear_moneda(abs(valor))
        for indice, (_nombre, valor) in enumerate(pasos)
    ]
    _tabla_al_pie(eje, [nombre for nombre, _valor in pasos], [valores_pie], desplazamiento=0.14)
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
            etiqueta,
            va="center",
            ha="left",
            fontsize=8,
            color=NEGRO,
        )
    eje.set_xlim(0, maximo * 1.6)
    eje.invert_yaxis()
    eje.set_xticks([])
    eje.set_title("Composición del saldo final", color=NEGRO, fontsize=11, loc="left")
    for lado in ("top", "right", "bottom"):
        eje.spines[lado].set_visible(False)
    filas_pie = [
        [nombre, formatear_moneda(valor), formatear_porcentaje(valor / total * 100)]
        for nombre, valor in rubros
    ]
    _tabla_al_pie(eje, ["Rubro", "Valor", "Participación"], filas_pie, desplazamiento=0.05)
    return _a_png(figura)
