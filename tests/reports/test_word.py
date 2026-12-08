from docx import Document
from docx.oxml.ns import qn
from docx.shared import RGBColor

from app.reports.header import build_encabezado
from app.reports.word import WordReportGenerator


def _color_de_sombreado(celda) -> str | None:
    sombreado = celda._tc.get_or_add_tcPr().find(qn("w:shd"))
    if sombreado is None:
        return None
    return sombreado.get(qn("w:fill"))


def _table_data():
    return [
        {
            "fecha": "15/04/2026",
            "concepto": "Abono a capital",
            "base_capital": "$1,500,000.50",
            "tasa": "1.50%",
            "interes": "$10,000.00",
            "indexacion": "$0.00",
            "pago": "$500,000.00",
            "saldo_capital": "$1,500,000.50",
            "saldo_interes": "$125,000.00",
            "saldo_total": "$1,625,000.50",
        }
    ]


def _summary():
    return {
        "total_abonos": "$500,000.00",
        "total_intereses_generados": "$10,000.00",
        "saldo_final_capital": "$1,500,000.50",
        "saldo_final_intereses": "$125,000.00",
        "saldo_final_indexacion": "$0.00",
        "gran_total_adeudado": "$1,625,000.50",
    }


def test_generate_incluye_titulo_encabezado_y_tabla_cronologica(tmp_path):
    ruta = tmp_path / "liquidacion.docx"
    generador = WordReportGenerator(str(ruta))
    encabezado = build_encabezado("2026-030", "Ana", "Luis", "Juzgado 5 Civil del Circuito")

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data(), encabezado
    )

    assert ruta.exists()
    documento = Document(str(ruta))
    texto_completo = "\n".join(parrafo.text for parrafo in documento.paragraphs)

    assert "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA" in texto_completo
    assert "Radicado: 2026-030" in texto_completo
    assert "Ana vs. Luis" in texto_completo
    assert "Juzgado: Juzgado 5 Civil del Circuito" in texto_completo

    tabla_cronologia = documento.tables[1]
    encabezados_columna = [celda.text for celda in tabla_cronologia.rows[0].cells]
    assert encabezados_columna == [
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
    fila_datos = [celda.text for celda in tabla_cronologia.rows[1].cells]
    assert fila_datos[4] == "$10,000.00"


def test_generate_sin_encabezado_no_falla(tmp_path):
    ruta = tmp_path / "liquidacion_sin_encabezado.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data()
    )

    assert ruta.exists()
    assert ruta.stat().st_size > 0


def test_generate_incluye_bloque_de_renta_liquida_cuando_se_provee(tmp_path):
    ruta = tmp_path / "liquidacion_renta.docx"
    generador = WordReportGenerator(str(ruta))
    renta_liquida = {
        "ingresos_netos": "$100,000,000.00",
        "renta_bruta": "$60,000,000.00",
        "renta_liquida": "$40,000,000.00",
        "hubo_perdida_liquida": "No",
        "renta_liquida_gravable": "$35,000,000.00",
    }

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA TRIBUTARIO",
        _summary(),
        _table_data(),
        renta_liquida=renta_liquida,
    )

    documento = Document(str(ruta))
    texto_completo = "\n".join(p.text for p in documento.paragraphs)
    assert "Depuración de Renta Líquida Gravable" in texto_completo
    tabla_renta_liquida = documento.tables[2]
    fila_gravable = [celda.text for celda in tabla_renta_liquida.rows[-1].cells]
    assert "$35,000,000.00" in fila_gravable


def test_generate_sin_renta_liquida_no_agrega_el_bloque(tmp_path):
    ruta = tmp_path / "liquidacion_sin_renta.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data()
    )

    documento = Document(str(ruta))
    assert len(documento.tables) == 2


def test_generate_resalta_en_rojo_las_filas_prescritas(tmp_path):
    # Sprint 42: ReportTableBuilder.build_matrix ya expone "prescrita" por fila
    # (ver tests/engine/reports/test_table_builder.py) -- generate() debe resaltarla en
    # el Word (indicador visual, aqui: texto en rojo) sin excluirla de la tabla
    # ni tocar ningun monto.
    ruta = tmp_path / "liquidacion_prescrita.docx"
    generador = WordReportGenerator(str(ruta))
    datos = _table_data()
    datos[0]["prescrita"] = True

    generador.generate("LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), datos)

    documento = Document(str(ruta))
    tabla_cronologia = documento.tables[1]
    fila_prescrita = tabla_cronologia.rows[1]

    # El texto de cada celda se conserva intacto (nada se excluye ni se pierde).
    assert fila_prescrita.cells[1].text == "Abono a capital"

    run_concepto = fila_prescrita.cells[1].paragraphs[0].runs[0]
    assert run_concepto.font.color.rgb == RGBColor(0xC0, 0x00, 0x00)


def test_generate_no_resalta_filas_sin_marcar(tmp_path):
    ruta = tmp_path / "liquidacion_sin_marca.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data()
    )

    documento = Document(str(ruta))
    tabla_cronologia = documento.tables[1]
    fila_normal = tabla_cronologia.rows[1]
    run_concepto = fila_normal.cells[1].paragraphs[0].runs[0]
    assert run_concepto.font.color.rgb is None


def test_generate_incluye_columna_de_indexacion_sanciones(tmp_path):
    ruta = tmp_path / "liquidacion.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate("LIQUIDACIÓN DE OBLIGACIONES — ÁREA TRIBUTARIO", _summary(), _table_data())

    documento = Document(str(ruta))
    tabla_cronologia = documento.tables[1]
    encabezados = [celda.text for celda in tabla_cronologia.rows[0].cells]
    assert "Indexación/Sanciones" in encabezados
    fila_datos = [celda.text for celda in tabla_cronologia.rows[1].cells]
    assert "$0.00" in fila_datos


def test_generate_muestra_saldo_a_favor_en_el_resumen_cuando_esta_presente(tmp_path):
    # Sprint 46: cuando ReportSummaryBuilder.build_summary agrega la clave
    # "saldo_a_favor" (solo si hay sobrepago), el Word debe mostrar una linea
    # "Saldo a favor del deudor" en la tabla de resumen ejecutivo.
    ruta = tmp_path / "liquidacion_saldo_a_favor.docx"
    generador = WordReportGenerator(str(ruta))
    summary = _summary()
    summary["saldo_a_favor"] = "$3,000,000.00"

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", summary, _table_data()
    )

    documento = Document(str(ruta))
    tabla_resumen = documento.tables[0]
    filas = [(fila.cells[0].text, fila.cells[1].text) for fila in tabla_resumen.rows]
    assert ("Saldo a favor del deudor", "$3,000,000.00") in filas


def test_generate_no_muestra_saldo_a_favor_en_el_resumen_cuando_no_hay_sobrepago(tmp_path):
    ruta = tmp_path / "liquidacion_sin_saldo_a_favor.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data()
    )

    documento = Document(str(ruta))
    tabla_resumen = documento.tables[0]
    etiquetas = [fila.cells[0].text for fila in tabla_resumen.rows]
    assert "Saldo a favor del deudor" not in etiquetas


def test_generate_muestra_columna_de_saldo_a_favor_en_la_cronologia_cuando_hay_sobrepago(tmp_path):
    # ReportTableBuilder.build_matrix (Sprint 46) agrega "saldo_a_favor" a cada
    # fila -- el Word agrega la columna solo cuando el resumen indica que hubo
    # sobrepago, para no romper el layout de las liquidaciones normales.
    ruta = tmp_path / "liquidacion_cronologia_saldo_a_favor.docx"
    generador = WordReportGenerator(str(ruta))
    summary = _summary()
    summary["saldo_a_favor"] = "$3,000,000.00"
    datos = _table_data()
    datos[0]["saldo_a_favor"] = "$3,000,000.00"

    generador.generate("LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", summary, datos)

    documento = Document(str(ruta))
    tabla_cronologia = documento.tables[1]
    encabezados = [celda.text for celda in tabla_cronologia.rows[0].cells]
    assert "Saldo a favor" in encabezados
    indice_columna = encabezados.index("Saldo a favor")
    fila_datos = [celda.text for celda in tabla_cronologia.rows[1].cells]
    assert fila_datos[indice_columna] == "$3,000,000.00"


def test_generate_no_agrega_columna_de_saldo_a_favor_sin_sobrepago(tmp_path):
    ruta = tmp_path / "liquidacion_cronologia_sin_saldo_a_favor.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data()
    )

    documento = Document(str(ruta))
    tabla_cronologia = documento.tables[1]
    encabezados = [celda.text for celda in tabla_cronologia.rows[0].cells]
    assert "Saldo a favor" not in encabezados
    assert len(encabezados) == 10


def _diferencia_recalculo():
    return {
        "audit_log_anterior": "AuditLog #12",
        "monto_anterior": "$7,830,000.00",
        "monto_recalculado": "$7,860,000.00",
        "diferencia_monto": "+$30,000.00 pesos",
        "dias_cubiertos_anterior": "1",
        "dias_cubiertos_recalculado": "1",
        "resumen": "Diferencia recuperada: +$30,000.00 pesos",
    }


def test_generate_incluye_bloque_de_diferencia_recalculo_cuando_se_provee(tmp_path):
    # Sprint 47: log de diferencias del recalculo historico post-Sprint-30,
    # mismo patron aditivo que renta_liquida (Sprint 15) -- una tabla nueva
    # que solo aparece cuando se provee el dato.
    ruta = tmp_path / "memorial_diferencia.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "MEMORIAL DE ACTUALIZACIÓN/CORRECCIÓN DE LIQUIDACIÓN",
        _summary(),
        _table_data(),
        diferencia_recalculo=_diferencia_recalculo(),
    )

    documento = Document(str(ruta))
    texto_completo = "\n".join(p.text for p in documento.paragraphs)
    assert "Diferencia recuperada: +$30,000.00 pesos" in texto_completo
    tabla_diferencia = documento.tables[2]
    filas = [(fila.cells[0].text, fila.cells[1].text) for fila in tabla_diferencia.rows]
    assert ("Valor Anterior (Sprint 30, pre-corrección)", "$7,830,000.00") in filas
    assert ("Valor Recalculado", "$7,860,000.00") in filas
    assert ("Diferencia Recuperada", "+$30,000.00 pesos") in filas


def test_generate_sin_diferencia_recalculo_no_agrega_el_bloque(tmp_path):
    ruta = tmp_path / "liquidacion_sin_diferencia.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data()
    )

    documento = Document(str(ruta))
    assert len(documento.tables) == 2


def test_generate_incluye_bloque_de_alertas_cuando_se_provee(tmp_path):
    # Sprint 77: LiquidationResult.alertas (Sprint 43) no llegaba al PDF/Word --
    # un abogado que exportara sin volver a abrir la app nunca veia advertencias
    # como "Doble Actualización Prohibida" o "Techo de usura alcanzado".
    ruta = tmp_path / "liquidacion_alertas.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA LABORAL",
        _summary(),
        _table_data(),
        alertas=["Doble Actualización Prohibida", "Techo de usura alcanzado"],
    )

    documento = Document(str(ruta))
    texto_completo = "\n".join(p.text for p in documento.paragraphs)
    assert "Doble Actualización Prohibida" in texto_completo
    assert "Techo de usura alcanzado" in texto_completo


def test_generate_sin_alertas_no_agrega_el_bloque(tmp_path):
    ruta = tmp_path / "liquidacion_sin_alertas.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data()
    )

    documento = Document(str(ruta))
    texto_completo = "\n".join(p.text for p in documento.paragraphs)
    assert "Advertencias" not in texto_completo


def test_generate_con_alertas_vacia_no_agrega_el_bloque(tmp_path):
    ruta = tmp_path / "liquidacion_alertas_vacias.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data(), alertas=[]
    )

    documento = Document(str(ruta))
    texto_completo = "\n".join(p.text for p in documento.paragraphs)
    assert "Advertencias" not in texto_completo


def _renta_liquida():
    return {
        "ingresos_netos": "$100,000,000.00",
        "renta_bruta": "$60,000,000.00",
        "renta_liquida": "$40,000,000.00",
        "hubo_perdida_liquida": "No",
        "renta_liquida_gravable": "$35,000,000.00",
    }


def test_generate_encabezados_de_columna_en_negro_con_texto_crema_extrabold(tmp_path):
    # Sprint 108 (pedido del despacho, 2026-08-22): mismo criterio de
    # identidad visual que app/reports/pdf.py -- antes las tablas de Word no
    # tenian ningun fondo/color en el encabezado (estilo "Table Grid" puro).
    ruta = tmp_path / "liquidacion_encabezados.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA TRIBUTARIO",
        _summary(),
        _table_data(),
        renta_liquida=_renta_liquida(),
        diferencia_recalculo=_diferencia_recalculo(),
    )

    documento = Document(str(ruta))
    for tabla in documento.tables:
        for celda in tabla.rows[0].cells:
            assert _color_de_sombreado(celda) == "000000"
            run_encabezado = celda.paragraphs[0].runs[0]
            assert run_encabezado.font.color.rgb == RGBColor(0xF5, 0xF1, 0xE9)
            assert run_encabezado.bold is True
            assert run_encabezado.font.name == "Ancizar Sans ExtraBold"


def test_generate_fila_de_totales_en_borgona_negrita(tmp_path):
    # Sprint 108: la fila de totales/gran-total/renta-gravable debe quedar en
    # borgoña de marca -- antes no tenia ningun color ni negrita en Word.
    ruta = tmp_path / "liquidacion_totales.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA TRIBUTARIO",
        _summary(),
        _table_data(),
        renta_liquida=_renta_liquida(),
        diferencia_recalculo=_diferencia_recalculo(),
    )

    documento = Document(str(ruta))
    # tables[0] resumen ejecutivo, [2] renta liquida, [3] diferencia de
    # recalculo -- las 3 tablas de 2 columnas con fila de totales/gran-total.
    for indice_tabla in (0, 2, 3):
        fila_total = documento.tables[indice_tabla].rows[-1]
        for celda in fila_total.cells:
            run = celda.paragraphs[0].runs[0]
            assert run.font.color.rgb == RGBColor(0xAE, 0x1C, 0x21)
            assert run.bold is True


def test_generate_cuerpo_de_tabla_tiene_fondo_crema(tmp_path):
    # Sprint 108: "EL RESTO DE LA TABLA DEBE SER COLOR CREMA IGUAL QUE EL
    # FONDO DEL DOCUMENTO" -- antes el cuerpo de las tablas de Word quedaba
    # blanco por defecto (sin sombreado propio).
    ruta = tmp_path / "liquidacion_cuerpo_crema.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data()
    )

    documento = Document(str(ruta))
    for tabla in documento.tables:
        for fila in list(tabla.rows)[1:]:
            for celda in fila.cells:
                assert _color_de_sombreado(celda) == "F5F1E9"


def test_generate_incluye_cuerpo_legal_cuando_se_provee(tmp_path):
    # Sprint 47: parrafo de fundamento legal para los memoriales de
    # recalculo (Art. 53 C.P. / Art. 151 CPACA), mismo patron aditivo.
    ruta = tmp_path / "memorial_cuerpo_legal.docx"
    generador = WordReportGenerator(str(ruta))

    generador.generate(
        "MEMORIAL DE CORRECCIÓN DE ERROR ARITMÉTICO (ART. 151 CPACA)",
        _summary(),
        _table_data(),
        cuerpo_legal="Solicito la corrección del error aritmético, Art. 151 CPACA.",
    )

    documento = Document(str(ruta))
    texto_completo = "\n".join(p.text for p in documento.paragraphs)
    assert "Solicito la corrección del error aritmético, Art. 151 CPACA." in texto_completo


def test_generate_muestra_costas_como_rubro_propio_antes_del_gran_total(tmp_path):
    # Sprint 79: mismo criterio que el PDF.
    ruta = tmp_path / "liquidacion_costas.docx"
    summary = _summary()
    summary["saldo_final_costas"] = "$200,000.00"

    WordReportGenerator(str(ruta)).generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", summary, _table_data()
    )

    filas = [(f.cells[0].text, f.cells[1].text) for f in Document(str(ruta)).tables[0].rows]
    etiquetas = [fila[0] for fila in filas]
    indice = etiquetas.index("Costas Procesales (no generan interés)")
    assert filas[indice][1] == "$200,000.00"
    assert etiquetas[indice + 1] == "GRAN TOTAL ADEUDADO"


def test_generate_no_muestra_costas_sin_costas(tmp_path):
    ruta = tmp_path / "liquidacion_sin_costas.docx"

    WordReportGenerator(str(ruta)).generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data()
    )

    etiquetas = [f.cells[0].text for f in Document(str(ruta)).tables[0].rows]
    assert not any(e.startswith("Costas Procesales") for e in etiquetas)


def test_generate_muestra_fruto_civil_como_rubro_propio(tmp_path):
    # Sprint 100: mismo criterio que el PDF.
    ruta = tmp_path / "liquidacion_fruto_civil.docx"
    summary = _summary()
    summary["total_fruto_civil"] = "$2,731,013.92"

    WordReportGenerator(str(ruta)).generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", summary, _table_data()
    )

    filas = {f.cells[0].text: f.cells[1].text for f in Document(str(ruta)).tables[0].rows}
    assert filas["Fruto Civil Causado (Art. 964 C.C., sin intereses)"] == "$2,731,013.92"


def test_generate_no_muestra_fruto_civil_sin_fruto_civil(tmp_path):
    ruta = tmp_path / "liquidacion_sin_fruto_civil.docx"

    WordReportGenerator(str(ruta)).generate(
        "LIQUIDACIÓN DE OBLIGACIONES — ÁREA CIVIL / FAMILIA", _summary(), _table_data()
    )

    etiquetas = [f.cells[0].text for f in Document(str(ruta)).tables[0].rows]
    assert not any(e.startswith("Fruto Civil") for e in etiquetas)


def test_generate_pone_el_logo_en_el_encabezado_de_pagina(tmp_path):
    # Sprint 122: membrete con el logo oficial en el encabezado del .docx.
    ruta = tmp_path / "liquidacion_membrete.docx"

    WordReportGenerator(str(ruta)).generate("LIQUIDACIÓN CON MEMBRETE", _summary(), _table_data())

    documento = Document(str(ruta))
    encabezado = documento.sections[0].header
    assert not encabezado.is_linked_to_previous
    dibujos = encabezado._element.findall(".//" + qn("w:drawing"))
    assert len(dibujos) == 1
