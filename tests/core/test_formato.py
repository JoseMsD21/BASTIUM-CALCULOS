"""Sprint 131-A: formato colombiano de moneda y porcentaje (pantalla + PDF + Word)."""

from decimal import Decimal

from app.core.formato import formatear_moneda, formatear_porcentaje, formatear_tasa_tecnica
from app.engine.reports.summary import ReportSummaryBuilder
from app.engine.reports.table_builder import ReportTableBuilder

MENOS = "\u2212"
NBSP = "\u00a0"


def test_moneda_punto_de_miles_y_coma_decimal():
    assert formatear_moneda(Decimal("1500000")) == "$1.500.000,00"
    assert formatear_moneda(Decimal("427900.5")) == "$427.900,50"
    assert formatear_moneda(0) == "$0,00"


def test_moneda_redondea_half_up_solo_al_mostrar():
    assert formatear_moneda(Decimal("0.125")) == "$0,13"


def test_moneda_negativa_con_signo_menos():
    assert formatear_moneda(Decimal("-1500000")) == f"{MENOS}$1.500.000,00"
    assert formatear_moneda(Decimal("-0.004")) == "$0,00"


def test_porcentaje_con_coma_y_espacio_duro():
    assert formatear_porcentaje(Decimal("6")) == f"6,00{NBSP}%"
    assert formatear_porcentaje(Decimal("12.345")) == f"12,35{NBSP}%"


def test_tasa_tecnica_con_diez_decimales():
    assert formatear_tasa_tecnica(Decimal("0.4867550565")) == f"0,4867550565{NBSP}%"
    assert formatear_tasa_tecnica(Decimal("2")) == f"2,0000000000{NBSP}%"


def test_los_reportes_usan_el_mismo_formato_que_la_pantalla():
    valor = Decimal("1500000.5")
    assert formatear_moneda(valor) == "$1.500.000,50"
    assert ReportTableBuilder()._format_currency(valor) == formatear_moneda(valor)
    assert ReportSummaryBuilder()._format(valor) == "$1.500.000,50"


def test_str_de_porcentaje_y_tasa_usan_el_formato_colombiano():
    from app.engine.financial.rate import Rate
    from app.engine.math.percentage import Percentage

    assert str(Percentage(Decimal("0.125"))) == f"12,50{NBSP}%"
    assert str(Rate(Decimal("0.06"))) == f"6,00{NBSP}%"
