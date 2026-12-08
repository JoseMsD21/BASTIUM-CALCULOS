from datetime import date
from decimal import Decimal

import pytest

from app.engine.labor.aportes_por_periodo import (
    ALERTA_TARIFA_ANTERIOR_2003,
    calcular_aportes_periodo,
    tarifa_pension_total,
    tarifa_salud_total,
)


@pytest.mark.parametrize(
    ("anio", "esperada"),
    [
        (2003, "0.135"),
        (2004, "0.145"),
        (2005, "0.150"),
        (2006, "0.155"),
        (2007, "0.155"),
        (2008, "0.160"),
        (2026, "0.160"),
    ],
)
def test_tarifa_de_pension_depende_del_periodo(anio, esperada):
    assert tarifa_pension_total(date(anio, 6, 1)) == Decimal(esperada)


@pytest.mark.parametrize(
    ("anio", "esperada"),
    [(2003, "0.120"), (2006, "0.120"), (2007, "0.125"), (2026, "0.125")],
)
def test_tarifa_de_salud_cambia_en_2007(anio, esperada):
    assert tarifa_salud_total(date(anio, 12, 31)) == Decimal(esperada)


def test_antes_de_2003_no_hay_tarifa():
    assert tarifa_pension_total(date(2002, 12, 31)) is None
    assert tarifa_salud_total(date(2002, 12, 31)) is None


def test_periodo_anterior_a_2003_queda_bloqueado_con_alerta():
    r = calcular_aportes_periodo(Decimal("1000000"), date(2002, 6, 1))
    assert r.bloqueado is True
    assert r.alertas == (ALERTA_TARIFA_ANTERIOR_2003,)
    assert r.pension_total == Decimal("0.00")
    assert r.salud_total == Decimal("0.00")


def test_mes_completo_2005_separa_empleador_y_trabajador():
    r = calcular_aportes_periodo(Decimal("1000000"), date(2005, 3, 1))
    assert r.bloqueado is False
    assert r.pension_total == Decimal("150000.00")
    assert r.pension_trabajador == Decimal("37500.00")
    assert r.pension_empleador == Decimal("112500.00")
    assert r.salud_total == Decimal("120000.00")
    assert r.salud_trabajador == Decimal("40000.00")
    assert r.salud_empleador == Decimal("80000.00")
    assert r.total == Decimal("270000.00")


def test_salud_desde_2007_empleador_85_trabajador_4():
    r = calcular_aportes_periodo(Decimal("1000000"), date(2007, 1, 1))
    assert r.salud_total == Decimal("125000.00")
    assert r.salud_trabajador == Decimal("40000.00")
    assert r.salud_empleador == Decimal("85000.00")


def test_dias_parciales_proporcionales_sobre_30():
    r = calcular_aportes_periodo(Decimal("1750905"), date(2026, 2, 1), dias=15)
    assert r.pension_total == Decimal("140072.40")
    assert r.salud_total == Decimal("109431.56")


def test_la_tarifa_la_fija_el_periodo_no_la_fecha_de_pago():
    antiguo = calcular_aportes_periodo(Decimal("1000000"), date(2004, 5, 1))
    nuevo = calcular_aportes_periodo(Decimal("1000000"), date(2024, 5, 1))
    assert antiguo.pension_total == Decimal("145000.00")
    assert nuevo.pension_total == Decimal("160000.00")


def test_dias_invalidos():
    with pytest.raises(ValueError):
        calcular_aportes_periodo(Decimal("1000000"), date(2020, 1, 1), dias=31)
