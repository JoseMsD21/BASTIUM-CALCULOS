"""Documento explicado (hallazgo del despacho, 01/12/2026): el PDF y el Word deben
traer datos de la liquidación, total en letras, gráficas, detalle por tramo, método y
convenciones, derivados del resultado real del motor."""

from datetime import date
from decimal import Decimal

from docx import Document

from app.engine.interest.rate_conversion import EffectiveRateConverter
from app.engine.liquidation.engine import LiquidationCore
from app.engine.reports.summary import ReportSummaryBuilder
from app.engine.reports.table_builder import ReportTableBuilder
from app.engine.temporal.schedulers.base import Event
from app.reports.explicacion import (
    composicion_saldo_final,
    fecha_de_corte,
    pasos_hacia_el_total,
    tramos_de_calculo,
)
from app.reports.graficas_liquidacion import (
    grafica_composicion_saldo,
    grafica_evolucion_saldo,
)
from app.reports.pdf import JudicialPDFGenerator
from app.reports.word import WordReportGenerator


def _liquidacion_con_un_abono():
    """$10.000.000 al 6 % anual simple desde el 01/01/2025, abono de $2.000.000 el
    15/09/2025, corte el 30/11/2026."""
    eventos = [
        Event(
            date=date(2025, 1, 1),
            payload={"amount": Decimal("10000000"), "label": "Capital adeudado"},
            event_type="INSTALLMENT",
        ),
        Event(
            date=date(2025, 9, 15),
            payload={"amount": Decimal("2000000"), "label": "Abono"},
            event_type="PAYMENT",
        ),
    ]
    tasa = EffectiveRateConverter.annual_simple_to_daily(Decimal("6"))
    return LiquidationCore(default_daily_rate=tasa).process(eventos, date(2026, 11, 30))


def test_tramos_reproducen_capital_por_tasa_por_dias():
    tramos = tramos_de_calculo(_liquidacion_con_un_abono())

    assert len(tramos) == 2
    primero, segundo = tramos
    assert (primero.desde, primero.hasta, primero.dias) == (
        date(2025, 1, 2),
        date(2025, 9, 15),
        257,
    )
    assert primero.capital_base == Decimal("10000000.00")
    # 10.000.000 x 6 % x 257 / 365 = 422.465,75
    assert primero.interes == Decimal("422465.75")
    # El abono cubre primero el interés; el resto baja el capital del tramo siguiente.
    assert segundo.capital_base == Decimal("8422465.75")
    assert segundo.dias == 441
    assert sum(t.interes for t in tramos) == Decimal("1033036.83")


def test_composicion_y_fecha_de_corte():
    resultado = _liquidacion_con_un_abono()

    assert composicion_saldo_final(resultado) == [
        ("Capital", Decimal("8422465.75")),
        ("Intereses", Decimal("610571.08")),
    ]
    assert fecha_de_corte(resultado) == date(2026, 11, 30)


def test_graficas_son_png():
    resultado = _liquidacion_con_un_abono()

    for png in (grafica_evolucion_saldo(resultado), grafica_composicion_saldo(resultado)):
        assert png is not None
        assert png.startswith(b"\x89PNG")


def _figuras_dibujadas(monkeypatch):
    """Captura las figuras de matplotlib justo antes de convertirlas a PNG."""
    from app.reports import graficas_liquidacion

    figuras = []
    original = graficas_liquidacion._a_png

    def _captura(figura):
        figuras.append(figura)
        return original(figura)

    monkeypatch.setattr(graficas_liquidacion, "_a_png", _captura)
    return figuras


def test_graficas_usan_tinta_hueso_y_borgona_del_despacho(monkeypatch):
    from matplotlib.colors import to_hex

    figuras = _figuras_dibujadas(monkeypatch)
    resultado = _liquidacion_con_un_abono()
    grafica_evolucion_saldo(resultado)
    grafica_composicion_saldo(resultado)

    assert len(figuras) == 2
    for figura in figuras:
        assert to_hex(figura.get_facecolor()).upper() == "#FAF9F6"
        eje = figura.axes[0]
        assert to_hex(eje._left_title.get_color()).upper() == "#18181B"


def test_graficas_traen_tabla_de_datos_al_pie_con_las_mismas_cifras(monkeypatch):
    from app.core.formato import formatear_moneda

    figuras = _figuras_dibujadas(monkeypatch)
    resultado = _liquidacion_con_un_abono()
    grafica_evolucion_saldo(resultado)
    grafica_composicion_saldo(resultado)

    tablas = [figura.axes[0].tables for figura in figuras]
    assert all(len(t) == 1 for t in tablas)
    textos_puente = {c.get_text().get_text() for c in tablas[0][0].get_celld().values()}
    for nombre, valor in pasos_hacia_el_total(resultado):
        assert nombre in textos_puente
        # Los pasos que suman o restan llevan su signo ("+ $1.033.036,83", "− $2.000.000,00").
        assert any(formatear_moneda(abs(valor)) in texto for texto in textos_puente)
    textos_composicion = {c.get_text().get_text() for c in tablas[1][0].get_celld().values()}
    for nombre, valor in composicion_saldo_final(resultado):
        assert nombre in textos_composicion
        assert formatear_moneda(valor) in textos_composicion


def test_graficas_no_truncan_el_eje_de_valores(monkeypatch):
    figuras = _figuras_dibujadas(monkeypatch)
    resultado = _liquidacion_con_un_abono()
    grafica_evolucion_saldo(resultado)
    grafica_composicion_saldo(resultado)

    puente, composicion = (figura.axes[0] for figura in figuras)
    assert puente.get_ylim()[0] == 0
    assert composicion.get_xlim()[0] == 0


def test_graficas_no_usan_trazo_a_mano():
    import matplotlib

    assert matplotlib.rcParams["path.sketch"] is None


def _datos(resultado):
    return (
        ReportSummaryBuilder().build_summary(resultado),
        ReportTableBuilder().build_matrix(resultado),
    )


def test_pdf_con_resultado_es_mas_completo_que_sin_resultado(tmp_path):
    resultado = _liquidacion_con_un_abono()
    resumen, tabla = _datos(resultado)
    sin = tmp_path / "sin.pdf"
    con = tmp_path / "con.pdf"

    JudicialPDFGenerator(str(sin)).generate("LIQUIDACIÓN", resumen, tabla)
    JudicialPDFGenerator(str(con)).generate("LIQUIDACIÓN", resumen, tabla, resultado=resultado)

    # Las dos gráficas y las secciones nuevas agregan páginas y peso.
    assert con.read_bytes().count(b"/Type /Page") > sin.read_bytes().count(b"/Type /Page")
    assert con.stat().st_size > sin.stat().st_size + 20_000


def test_word_con_resultado_trae_secciones_y_letras(tmp_path):
    resultado = _liquidacion_con_un_abono()
    resumen, tabla = _datos(resultado)
    ruta = tmp_path / "liquidacion.docx"

    WordReportGenerator(str(ruta)).generate("LIQUIDACIÓN", resumen, tabla, resultado=resultado)

    documento = Document(str(ruta))
    texto = "\n".join(parrafo.text for parrafo in documento.paragraphs)
    for seccion in (
        "Datos de la liquidación",
        "Total adeudado en letras: Nueve millones treinta y tres mil treinta y seis pesos "
        "con 83/100 M/CTE ($9.033.036,83)",
        "Detalle del cálculo de intereses por tramo",
        "Cómo se hizo el cálculo",
        "Convenciones",
    ):
        assert seccion in texto
    # Las dos gráficas (el logo del membrete vive en el encabezado, no en el cuerpo).
    assert len(documento.inline_shapes) == 2


def test_tabla_trae_tasa_con_seis_decimales():
    resultado = _liquidacion_con_un_abono()
    _resumen, tabla = _datos(resultado)

    assert tabla[0]["tasa_periodo"] == "0,016438 %"


def test_pasos_hacia_el_total_cierran_exacto():
    pasos = pasos_hacia_el_total(_liquidacion_con_un_abono())

    assert pasos == [
        ("Capital", Decimal("10000000.00")),
        ("Intereses", Decimal("1033036.83")),
        ("Abonos", Decimal("-2000000.00")),
        ("Total adeudado", Decimal("9033036.83")),
    ]
    assert sum(valor for _nombre, valor in pasos[:-1]) == pasos[-1][1]
