import os
from datetime import date
from decimal import Decimal
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app._version import __version__
from app.assets.logos import LOGO_HORIZONTAL
from app.core.formato import formatear_moneda, formatear_tasa_periodo
from app.core.letras import monto_en_letras
from app.engine.liquidation.result import LiquidationResult
from app.reports.explicacion import (
    CONVENCIONES,
    METODO,
    fecha_de_corte,
    fuentes_de_tasa,
    tramos_de_calculo,
)
from app.reports.graficas_liquidacion import (
    grafica_composicion_saldo,
    grafica_evolucion_saldo,
)

# Sprint 108: encabezados de columna en extrabold color crema sobre fondo negro
# (pedido del despacho, 2026-08-22) -- la fuente ya existia en
# app/assets/fonts/ desde el Sprint 31 pero nunca se habia registrado como
# fuente de reportlab, asi que el encabezado seguia corriendo con
# Helvetica/Helvetica-Bold. Se registra una sola vez al importar el modulo.
FONT_HEADER = "AncizarSans-ExtraBold"
_RUTA_FONT_HEADER = os.path.join(
    os.path.dirname(__file__), "..", "assets", "fonts", "AncizarSans-ExtraBold.ttf"
)
pdfmetrics.registerFont(TTFont(FONT_HEADER, _RUTA_FONT_HEADER))

# Sprint 122: membrete con el logo oficial (mascota + "Bastium." + lema) en la
# esquina superior izquierda de cada pagina, como pide la guia de identidad
# (docs/identidad/GUIA_DE_IDENTIDAD.md, "Layout del PDF generado"). Se dibuja en
# el canvas (onFirstPage/onLaterPages), fuera del flujo de contenido, asi que no
# altera tablas ni textos del dictamen.
ALTO_MEMBRETE = 30
_SEPARACION_MEMBRETE = 12
_ANCHO_LOGO_PX, _ALTO_LOGO_PX = ImageReader(str(LOGO_HORIZONTAL)).getSize()
ANCHO_MEMBRETE = ALTO_MEMBRETE * _ANCHO_LOGO_PX / _ALTO_LOGO_PX


def dibujar_membrete(canvas, doc) -> None:
    """Dibuja el logo horizontal arriba a la izquierda, dentro del margen superior."""
    _ancho_pagina, alto_pagina = doc.pagesize
    canvas.saveState()
    canvas.drawImage(
        str(LOGO_HORIZONTAL),
        doc.leftMargin,
        alto_pagina - _SEPARACION_MEMBRETE - ALTO_MEMBRETE,
        width=ANCHO_MEMBRETE,
        height=ALTO_MEMBRETE,
        mask="auto",
    )
    canvas.restoreState()


# Peso relativo de cada columna de la tabla de cronologia -- "Concepto" pesa mas
# porque es la unica columna con texto largo (ej. "Indexacion IPC -- Reparacion
# vehiculo por accidente de transito"); el resto son fechas/montos cortos. Usado
# por _anchos_columnas_cronologia para repartir el ancho disponible de la pagina
# proporcionalmente, en vez de dejar que reportlab infiera el ancho de cada
# columna del contenido sin wrap (causaba que la tabla se saliera de los margenes
# -- ver docs/plan/Pendientes.md, hallazgo de la prueba practica Civil/Familia).
_PESO_COLUMNA_CRONOLOGIA = {
    "Fecha": 0.7,
    "Concepto": 1.7,
    "Base Capital": 0.95,
    "Tasa": 0.85,
    "Interés": 0.85,
    "Indexación/Sanciones": 1.05,
    "Pago": 0.85,
    "Saldo Capital": 0.95,
    "Saldo Interés": 0.9,
    "Saldo Total": 0.95,
    "Saldo a favor": 0.85,
}


class JudicialPDFGenerator:
    def __init__(self, output_path: str):
        self.output_path = output_path
        self.styles = getSampleStyleSheet()
        self.c_burgundy = colors.HexColor("#ae1c21")
        self.c_black = colors.HexColor("#000000")
        self.c_cream = colors.HexColor("#f5f1e9")
        self.c_advertencia = colors.HexColor("#ED6C02")

        self.styles.add(
            ParagraphStyle(
                name="BastiumTitle",
                fontSize=16,
                textColor=self.c_burgundy,
                spaceAfter=20,
                alignment=1,  # Centro
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="CeldaConcepto",
                fontSize=8,
                leading=9.5,
                textColor=self.c_black,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="Advertencia",
                fontSize=10,
                textColor=self.c_advertencia,
                spaceAfter=4,
            )
        )
        # Titulo que nunca queda solo al final de una pagina: viaja con su tabla.
        self.styles.add(
            ParagraphStyle(
                name="BastiumTitleConTabla",
                parent=self.styles["BastiumTitle"],
                keepWithNext=1,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="BastiumSeccion",
                keepWithNext=1,
                fontSize=12,
                leading=15,
                textColor=self.c_burgundy,
                spaceBefore=6,
                spaceAfter=8,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="BastiumSeccionCentro", parent=self.styles["BastiumSeccion"], alignment=1
            )
        )
        self.styles.add(
            ParagraphStyle(name="LetrasCentro", parent=self.styles["Normal"], alignment=1)
        )
        self.styles.add(
            ParagraphStyle(name="Explicacion", fontSize=9, leading=12, spaceAfter=6)
        )

    def _estilo_tabla_simple(self, alinear_derecha_desde: int | None = 1) -> TableStyle:
        estilo = TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), self.c_black),
                ("TEXTCOLOR", (0, 0), (-1, 0), self.c_cream),
                ("FONTNAME", (0, 0), (-1, 0), FONT_HEADER),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 1), (-1, -1), self.c_cream),
                ("TEXTCOLOR", (0, 1), (-1, -1), self.c_black),
                ("GRID", (0, 0), (-1, -1), 0.5, self.c_black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
        if alinear_derecha_desde is not None:
            estilo.add("ALIGN", (alinear_derecha_desde, 1), (-1, -1), "RIGHT")
        return estilo

    def _datos_de_la_liquidacion(self, resultado: LiquidationResult) -> list:
        corte = fecha_de_corte(resultado)
        abonos = sum(1 for item in resultado.items if item.payment_amount > 0)
        filas = [
            ["Dato", "Valor"],
            ["Fecha de corte", corte.strftime("%d/%m/%Y") if corte else "—"],
            ["Fecha de elaboración", date.today().strftime("%d/%m/%Y")],
            ["Movimientos liquidados", str(len(resultado.items))],
            ["Abonos aplicados", str(abonos)],
            ["Versión de BASTIUM", __version__],
        ]
        # Mismo ancho y alineación que la tabla de resumen que va debajo.
        tabla = Table(filas, colWidths=[250, 150])
        tabla.setStyle(self._estilo_tabla_simple())
        elementos = [
            Paragraph("<b>Datos de la liquidación</b>", self.styles["BastiumSeccionCentro"])
        ]
        if resultado.is_empty():
            elementos.append(
                Paragraph(
                    "⚠ La liquidación no tiene movimientos: revise que el expediente tenga "
                    "obligaciones con fecha y valor, y que la fecha de corte sea posterior "
                    "a ellas.",
                    self.styles["Advertencia"],
                )
            )
        elementos += [tabla, Spacer(1, 12)]
        return elementos

    def _graficas(self, resultado: LiquidationResult, ancho_disponible: float) -> list:
        elementos = []
        for png in (grafica_evolucion_saldo(resultado), grafica_composicion_saldo(resultado)):
            if png is None:
                continue
            ancho_px, alto_px = ImageReader(BytesIO(png)).getSize()
            ancho = min(ancho_disponible, 620)
            elementos.append(Spacer(1, 10))
            elementos.append(Image(BytesIO(png), width=ancho, height=ancho * alto_px / ancho_px))
        return elementos

    def _detalle_por_tramo(self, resultado: LiquidationResult, ancho_disponible: float) -> list:
        tramos = tramos_de_calculo(resultado)
        if not tramos:
            return []
        filas = [["Desde", "Hasta", "Días", "Capital base", "Tasa del período", "Interés"]]
        for tramo in tramos:
            filas.append(
                [
                    tramo.desde.strftime("%d/%m/%Y"),
                    tramo.hasta.strftime("%d/%m/%Y"),
                    str(tramo.dias),
                    formatear_moneda(tramo.capital_base),
                    formatear_tasa_periodo(tramo.tasa),
                    formatear_moneda(tramo.interes),
                ]
            )
        total = sum((tramo.interes for tramo in tramos), Decimal("0.00"))
        filas.append(["", "", "", "", "Total intereses", formatear_moneda(total)])
        tabla = Table(filas, colWidths=[ancho_disponible / 6] * 6, repeatRows=1)
        estilo = self._estilo_tabla_simple(alinear_derecha_desde=2)
        estilo.add("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold")
        estilo.add("TEXTCOLOR", (0, -1), (-1, -1), self.c_burgundy)
        tabla.setStyle(estilo)
        return [
            Spacer(1, 24),
            Paragraph(
                "<b>Detalle del cálculo de intereses por tramo</b>", self.styles["BastiumSeccion"]
            ),
            Paragraph(
                "Cada fila es un período sin movimientos. El interés del tramo es la suma, "
                "día por día, del capital base por la tasa diaria vigente, redondeada una "
                "sola vez al centavo. Con tasa fija coincide con capital base × tasa × días.",
                self.styles["Explicacion"],
            ),
            tabla,
        ]

    def _metodo_y_convenciones(
        self, resultado: LiquidationResult, ancho_disponible: float
    ) -> list:
        elementos = [
            Spacer(1, 24),
            Paragraph("<b>Cómo se hizo el cálculo</b>", self.styles["BastiumSeccion"]),
        ]
        for titulo, texto in METODO:
            elementos.append(Paragraph(f"<b>{titulo}.</b> {texto}", self.styles["Explicacion"]))

        fuentes = fuentes_de_tasa(resultado)
        if fuentes:
            elementos.append(
                Paragraph("<b>Fuentes de las tasas usadas</b>", self.styles["BastiumSeccion"])
            )
            for fuente in fuentes:
                elementos.append(Paragraph(f"• {fuente}", self.styles["Explicacion"]))

        filas = [["Término", "Qué significa"]]
        for termino, definicion in CONVENCIONES:
            filas.append(
                [
                    Paragraph(f"<b>{termino}</b>", self.styles["CeldaConcepto"]),
                    Paragraph(definicion, self.styles["CeldaConcepto"]),
                ]
            )
        tabla = Table(filas, colWidths=[ancho_disponible * 0.25, ancho_disponible * 0.75])
        tabla.setStyle(self._estilo_tabla_simple(alinear_derecha_desde=None))
        elementos.append(
            KeepTogether(
                [
                    Paragraph("<b>Convenciones</b>", self.styles["BastiumSeccion"]),
                    tabla,
                ]
            )
        )
        return elementos

    def _anchos_columnas_cronologia(
        self, encabezados: list[str], ancho_disponible: float
    ) -> list[float]:
        pesos = [_PESO_COLUMNA_CRONOLOGIA.get(encabezado, 0.85) for encabezado in encabezados]
        total_pesos = sum(pesos)
        return [(peso / total_pesos) * ancho_disponible for peso in pesos]

    def generar_documento(self, datos_rubros: list, ruta_grafica: str):
        # Crear documento con fondo crema (se simula mediante el canvas)
        doc = SimpleDocTemplate(self.output_path, pagesize=letter)
        elementos = []

        # Título
        elementos.append(
            Paragraph("<b>LIQUIDACIÓN PROVISIONAL DE ALIMENTOS</b>", self.styles["BastiumTitle"])
        )

        # Preparar datos para la tabla
        datos_tabla = [["CONCEPTO", "CAPITAL EXIGIBLE", "DÍAS MORA", "INTERESES", "TOTAL"]]

        total_capital = Decimal("0.00")
        total_intereses = Decimal("0.00")

        for rubro in datos_rubros:
            datos_tabla.append(
                [
                    rubro["concepto"],
                    f"{formatear_moneda(rubro['capital'])}",
                    str(rubro["dias_mora"]),
                    f"{formatear_moneda(rubro['intereses'])}",
                    f"{formatear_moneda(rubro['total_rubro'])}",
                ]
            )
            total_capital += Decimal(str(rubro["capital"]))
            total_intereses += Decimal(str(rubro["intereses"]))

        # Fila de totales
        datos_tabla.append(
            [
                "TOTALES",
                f"{formatear_moneda(total_capital)}",
                "-",
                f"{formatear_moneda(total_intereses)}",
                f"{formatear_moneda(total_capital + total_intereses)}",
            ]
        )

        # Estilo estricto de la tabla
        tabla = Table(datos_tabla, colWidths=[150, 100, 70, 100, 100])
        tabla.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.c_black),
                    ("TEXTCOLOR", (0, 0), (-1, 0), self.c_cream),
                    ("FONTNAME", (0, 0), (-1, 0), FONT_HEADER),
                    ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                    ("BACKGROUND", (0, 1), (-1, -1), self.c_cream),
                    ("TEXTCOLOR", (0, 1), (-1, -1), self.c_black),
                    ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                    ("GRID", (0, 0), (-1, -1), 1, self.c_black),
                    ("TEXTCOLOR", (0, -1), (-1, -1), self.c_burgundy),
                    (
                        "FONTNAME",
                        (0, -1),
                        (-1, -1),
                        "Helvetica-Bold",
                    ),  # Fila de totales en negrita
                ]
            )
        )

        elementos.append(tabla)
        elementos.append(Spacer(1, 30))

        # Subtítulo de Gráfica
        elementos.append(
            Paragraph(
                "<b>DISTRIBUCIÓN ESTADÍSTICA DE CAPITAL ADEUDADO</b>", self.styles["BastiumTitle"]
            )
        )

        # Insertar Gráfica
        if ruta_grafica:
            img = Image(ruta_grafica, width=450, height=225)
            elementos.append(img)

        # Compilar el PDF
        doc.build(elementos, onFirstPage=dibujar_membrete, onLaterPages=dibujar_membrete)

    def generate(
        self,
        title: str,
        summary: dict,
        table_data: list,
        encabezado: dict | None = None,
        renta_liquida: dict | None = None,
        diferencia_recalculo: dict | None = None,
        cuerpo_legal: str | None = None,
        alertas: list[str] | None = None,
        resultado: LiquidationResult | None = None,
    ):
        """Genera el dictamen a partir de la salida del motor LiquidationCore
        (ReportSummaryBuilder.build_summary + ReportTableBuilder.build_matrix).

        `resultado` (hallazgo del despacho, 01/12/2026): con él, el documento agrega
        los datos de la liquidación, el total en letras, las gráficas, el detalle del
        cálculo por tramo, el método y las convenciones. Sin él, el documento sale
        como antes (memoriales de recálculo y llamadores antiguos)."""
        # Horizontal (Sprint 50, hallazgo de la prueba practica Civil/Familia): la
        # tabla de cronologia tiene 10-11 columnas de fechas/montos/texto -- en
        # vertical (Letter portrait, ~468pt utiles) no cabe ni con wrap; en
        # horizontal (~720pt utiles con margenes de 36pt) si.
        doc = SimpleDocTemplate(
            self.output_path,
            pagesize=landscape(letter),
            leftMargin=36,
            rightMargin=36,
            # Sprint 122: 36 -> margen que deja espacio al membrete con logo.
            topMargin=_SEPARACION_MEMBRETE + ALTO_MEMBRETE + 14,
            bottomMargin=36,
        )
        ancho_disponible = doc.width
        elementos = []

        elementos.append(Paragraph(f"<b>{title}</b>", self.styles["BastiumTitle"]))

        if encabezado:
            if encabezado.get("radicado"):
                elementos.append(
                    Paragraph(f"Radicado: {encabezado['radicado']}", self.styles["Normal"])
                )
            if encabezado.get("partes"):
                elementos.append(Paragraph(encabezado["partes"], self.styles["Normal"]))
            if encabezado.get("juzgado"):
                elementos.append(
                    Paragraph(f"Juzgado: {encabezado['juzgado']}", self.styles["Normal"])
                )
            elementos.append(Spacer(1, 12))

        if resultado is not None:
            elementos.extend(self._datos_de_la_liquidacion(resultado))

        # Sprint 47: parrafo de fundamento legal para los memoriales de
        # recalculo historico (Art. 53 C.P. / Art. 151 CPACA) -- mismo patron
        # aditivo que diferencia_recalculo/renta_liquida, opcional y sin
        # efecto en ningun reporte de liquidacion normal.
        if cuerpo_legal:
            elementos.append(Paragraph(cuerpo_legal, self.styles["Normal"]))
            elementos.append(Spacer(1, 12))

        # Sprint 77: LiquidationResult.alertas (Sprint 43) -- advertencias no
        # bloqueantes ("Doble Actualización Prohibida", "Techo de usura
        # alcanzado") que ya se muestran en pantalla (banner en
        # ResultadoLiquidacionView) pero no llegaban al PDF/Word exportado.
        # Mismo patron aditivo que cuerpo_legal/renta_liquida: solo aparece
        # cuando el llamador provee una lista no vacia.
        if alertas:
            elementos.append(
                Paragraph("<b>Advertencias</b>", self.styles["BastiumTitle"])
            )
            for alerta in alertas:
                elementos.append(Paragraph(f"⚠ {alerta}", self.styles["Advertencia"]))
            elementos.append(Spacer(1, 12))

        # Tabla de resumen ejecutivo
        filas_resumen = [
            ("Total Abonos Aplicados", summary["total_abonos"]),
            ("Intereses Generados", summary["total_intereses_generados"]),
            ("Saldo Final Capital", summary["saldo_final_capital"]),
            ("Saldo Final Intereses", summary["saldo_final_intereses"]),
            ("Saldo Final Indexación/Sanciones", summary["saldo_final_indexacion"]),
        ]
        # Sprint 100: fruto civil (Art. 964 C.C.) como rubro propio -- discrimina
        # cuanto del capital es fruto civil causado (sin intereses); solo cuando
        # build_summary lo agrego.
        if "total_fruto_civil" in summary:
            filas_resumen.insert(
                3,
                (
                    "Fruto Civil Causado (Art. 964 C.C., sin intereses)",
                    summary["total_fruto_civil"],
                ),
            )
        # Sprint 79: costas procesales como rubro propio (no generan interes, se
        # suman en seco al gran total) -- solo cuando build_summary lo agrego.
        if "saldo_final_costas" in summary:
            filas_resumen.append(
                ("Costas Procesales (no generan interés)", summary["saldo_final_costas"])
            )
        filas_resumen.append(("GRAN TOTAL ADEUDADO", summary["gran_total_adeudado"]))
        # Sprint 46: el saldo a favor de un sobrepago (Sprint 23) solo se muestra
        # cuando ReportSummaryBuilder.build_summary lo agrego al diccionario (es
        # decir, cuando efectivamente hubo un sobrepago).
        if "saldo_a_favor" in summary:
            filas_resumen.append(("Saldo a favor del deudor", summary["saldo_a_favor"]))
        datos_resumen = [["Rubro Financiero", "Monto Liquidado"]]
        datos_resumen.extend(list(fila) for fila in filas_resumen)

        tabla_resumen = Table(datos_resumen, colWidths=[250, 150])
        if resultado is not None:
            elementos.append(
                Paragraph("<b>Resumen de la liquidación</b>", self.styles["BastiumSeccionCentro"])
            )
        tabla_resumen.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.c_black),
                    ("TEXTCOLOR", (0, 0), (-1, 0), self.c_cream),
                    ("FONTNAME", (0, 0), (-1, 0), FONT_HEADER),
                    ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                    ("BACKGROUND", (0, 1), (-1, -1), self.c_cream),
                    ("TEXTCOLOR", (0, 1), (-1, -1), self.c_black),
                    ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                    ("GRID", (0, 0), (-1, -1), 1, self.c_black),
                    ("TEXTCOLOR", (0, -1), (-1, -1), self.c_burgundy),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ]
            )
        )
        elementos.append(tabla_resumen)
        if resultado is not None and not resultado.is_empty():
            elementos.append(Spacer(1, 8))
            elementos.append(
                Paragraph(
                    "<b>Total adeudado en letras:</b> "
                    f"{monto_en_letras(max(resultado.final_balance().total(), Decimal('0')))}",
                    self.styles["LetrasCentro"],
                )
            )
            elementos.extend(self._graficas(resultado, ancho_disponible))
        elementos.append(Spacer(1, 30))

        # Tabla de cronología detallada
        elementos.append(
            Paragraph(
                "<b>Cronología Detallada de Imputaciones y Saldos</b>",
                self.styles["BastiumTitleConTabla"],
            )
        )

        # Sprint 46: la columna "Saldo a favor" solo se agrega cuando el resumen
        # ya indico que hubo un sobrepago (mismo criterio que la linea del
        # resumen ejecutivo) -- asi el layout de las 6 areas no cambia para la
        # inmensa mayoria de liquidaciones, que nunca tienen sobrepago.
        mostrar_saldo_a_favor = "saldo_a_favor" in summary

        encabezados_cronologia = [
            "Fecha",
            "Concepto",
            "Base Capital",
            "Tasa",
            "Interés",
            "Indexación/Sanciones",
            "Pago",
            "Saldo Capital",
            "Saldo Interés",
            "Saldo Total",
        ]
        if mostrar_saldo_a_favor:
            encabezados_cronologia.append("Saldo a favor")
        datos_cronologia = [encabezados_cronologia]
        for fila in table_data:
            # "Concepto" envuelto en Paragraph (Sprint 50): a diferencia de las demas
            # columnas (fechas/montos cortos), el concepto puede ser texto largo (ej.
            # "Indexación IPC — Reparación vehículo por accidente de tránsito") -- una
            # celda con texto plano no hace word-wrap en reportlab y reportlab
            # ensancha la columna para que quepa en una sola linea, lo que era la
            # causa real de que la tabla se saliera de los margenes de la pagina.
            fila_cronologia = [
                fila["fecha"],
                Paragraph(fila["concepto"], self.styles["CeldaConcepto"]),
                fila["base_capital"],
                fila.get("tasa_periodo", fila["tasa"]),
                fila["interes"],
                fila["indexacion"],
                fila["pago"],
                fila["saldo_capital"],
                fila["saldo_interes"],
                fila["saldo_total"],
            ]
            if mostrar_saldo_a_favor:
                fila_cronologia.append(fila.get("saldo_a_favor", "$0.00"))
            datos_cronologia.append(fila_cronologia)

        anchos_cronologia = self._anchos_columnas_cronologia(
            encabezados_cronologia, ancho_disponible
        )
        tabla_cronologia = Table(datos_cronologia, colWidths=anchos_cronologia, repeatRows=1)
        estilo_cronologia = [
            ("BACKGROUND", (0, 0), (-1, 0), self.c_black),
            ("TEXTCOLOR", (0, 0), (-1, 0), self.c_cream),
            ("FONTNAME", (0, 0), (-1, 0), FONT_HEADER),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BACKGROUND", (0, 1), (-1, -1), self.c_cream),
            ("TEXTCOLOR", (0, 1), (-1, -1), self.c_black),
            ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
            ("GRID", (0, 0), (-1, -1), 0.5, self.c_black),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
        # Sprint 42: indicador visual (texto en rojo/negrita) para las filas cuya
        # obligacion de origen ya vencio su plazo de prescripcion/caducidad
        # (ReportTableBuilder.build_matrix ya expone "prescrita" por fila) -- no
        # se excluyen de la tabla, solo se resaltan.
        for indice_fila, fila in enumerate(table_data, start=1):
            if fila.get("prescrita"):
                estilo_cronologia.append(
                    ("TEXTCOLOR", (0, indice_fila), (-1, indice_fila), colors.red)
                )
                estilo_cronologia.append(
                    ("FONTNAME", (0, indice_fila), (-1, indice_fila), "Helvetica-Bold")
                )
        tabla_cronologia.setStyle(TableStyle(estilo_cronologia))
        elementos.append(tabla_cronologia)

        if resultado is not None:
            elementos.extend(self._detalle_por_tramo(resultado, ancho_disponible))
            elementos.extend(self._metodo_y_convenciones(resultado, ancho_disponible))

        if renta_liquida is not None:
            elementos.append(Spacer(1, 30))
            elementos.append(
                Paragraph(
                    "<b>Depuración de Renta Líquida Gravable</b>", self.styles["BastiumTitle"]
                )
            )
            datos_renta_liquida = [
                ["Rubro", "Monto"],
                ["Ingresos Netos", renta_liquida["ingresos_netos"]],
                ["Renta Bruta", renta_liquida["renta_bruta"]],
                ["Renta Líquida", renta_liquida["renta_liquida"]],
                ["¿Hubo Pérdida Líquida?", renta_liquida["hubo_perdida_liquida"]],
                ["RENTA LÍQUIDA GRAVABLE", renta_liquida["renta_liquida_gravable"]],
            ]
            tabla_renta_liquida = Table(datos_renta_liquida, colWidths=[250, 150])
            tabla_renta_liquida.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), self.c_black),
                        ("TEXTCOLOR", (0, 0), (-1, 0), self.c_cream),
                        ("FONTNAME", (0, 0), (-1, 0), FONT_HEADER),
                        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                        ("BACKGROUND", (0, 1), (-1, -1), self.c_cream),
                        ("TEXTCOLOR", (0, 1), (-1, -1), self.c_black),
                        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                        ("GRID", (0, 0), (-1, -1), 1, self.c_black),
                        ("TEXTCOLOR", (0, -1), (-1, -1), self.c_burgundy),
                        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ]
                )
            )
            elementos.append(tabla_renta_liquida)

        # Sprint 47: log de diferencias del recalculo historico post-Sprint-30
        # (memoriales de actualizacion/correccion y de correccion de error
        # aritmetico Art. 151 CPACA, ver app/engine/reports/memoriales.py) --
        # mismo patron aditivo que renta_liquida arriba (Sprint 15): un bloque
        # nuevo que solo aparece cuando el llamador lo provee.
        if diferencia_recalculo is not None:
            elementos.append(Spacer(1, 30))
            elementos.append(
                Paragraph(
                    "<b>Log de Diferencias — Recálculo Histórico (Sprint 30)</b>",
                    self.styles["BastiumTitle"],
                )
            )
            datos_diferencia = [
                ["Rubro", "Valor"],
                [
                    "Liquidación Anterior",
                    diferencia_recalculo["audit_log_anterior"],
                ],
                [
                    "Valor Anterior (Sprint 30, pre-corrección)",
                    diferencia_recalculo["monto_anterior"],
                ],
                ["Valor Recalculado", diferencia_recalculo["monto_recalculado"]],
                ["Diferencia Recuperada", diferencia_recalculo["diferencia_monto"]],
                [
                    "Días Cubiertos (Anterior → Recalculado)",
                    f"{diferencia_recalculo['dias_cubiertos_anterior']} → "
                    f"{diferencia_recalculo['dias_cubiertos_recalculado']}",
                ],
            ]
            tabla_diferencia = Table(datos_diferencia, colWidths=[250, 150])
            tabla_diferencia.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), self.c_black),
                        ("TEXTCOLOR", (0, 0), (-1, 0), self.c_cream),
                        ("FONTNAME", (0, 0), (-1, 0), FONT_HEADER),
                        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                        ("BACKGROUND", (0, 1), (-1, -1), self.c_cream),
                        ("TEXTCOLOR", (0, 1), (-1, -1), self.c_black),
                        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                        ("GRID", (0, 0), (-1, -1), 1, self.c_black),
                        ("TEXTCOLOR", (0, -1), (-1, -1), self.c_burgundy),
                        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ]
                )
            )
            elementos.append(tabla_diferencia)
            elementos.append(Spacer(1, 12))
            elementos.append(Paragraph(diferencia_recalculo["resumen"], self.styles["Normal"]))

        doc.build(elementos, onFirstPage=dibujar_membrete, onLaterPages=dibujar_membrete)
