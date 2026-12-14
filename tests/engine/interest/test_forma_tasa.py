from decimal import Decimal

from app.engine.interest.forma_tasa import (
    FormaTasa,
    normalizar_forma_tasa,
    porcentaje_anual_equivalente,
    tasa_diaria,
)
from app.engine.interest.rate_conversion import EffectiveRateConverter


def test_efectiva_anual_usa_la_conversion_compuesta_de_siempre():
    esperada = EffectiveRateConverter.annual_to_daily(Decimal("6"))
    assert tasa_diaria(FormaTasa.EFECTIVA_ANUAL, Decimal("6")).value == esperada.value


def test_efectiva_anual_6_por_ciento_en_365_dias_da_60000_exactos():
    diaria = tasa_diaria("EFECTIVA_ANUAL", Decimal("6")).value
    factor = (Decimal("1") + diaria) ** 365 - Decimal("1")
    assert round(Decimal("1000000") * factor, 2) == Decimal("60000.00")


def test_nominal_periodo_es_nominal_por_dias_sobre_360():
    diaria = tasa_diaria(FormaTasa.NOMINAL_PERIODO, Decimal("36")).value
    assert diaria * 30 == Decimal("0.03")


def test_simple_mensual_no_capitaliza_y_es_mensual_por_dias_sobre_30():
    diaria = tasa_diaria(FormaTasa.SIMPLE_MENSUAL, Decimal("2")).value
    assert diaria * 30 == Decimal("0.02")
    assert diaria * 60 == Decimal("0.04")


def test_vacio_o_desconocido_cae_en_efectiva_anual():
    assert normalizar_forma_tasa(None) is FormaTasa.EFECTIVA_ANUAL
    assert normalizar_forma_tasa("") is FormaTasa.EFECTIVA_ANUAL
    assert normalizar_forma_tasa("OTRA") is FormaTasa.EFECTIVA_ANUAL


def test_porcentaje_equivalente_para_comparar_con_usura():
    assert porcentaje_anual_equivalente(FormaTasa.EFECTIVA_ANUAL, Decimal("20")) == Decimal("20")
    simple = porcentaje_anual_equivalente(FormaTasa.SIMPLE_MENSUAL, Decimal("2"))
    assert round(simple, 4) == Decimal("24.3333")
