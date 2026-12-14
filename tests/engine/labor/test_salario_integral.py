from decimal import Decimal

import pytest

from app.engine.labor.salario_integral import (
    FACTOR_PRESTACIONAL,
    SMMLV_BASE_INTEGRAL,
    calcular_salario_integral,
)

SMMLV = Decimal("1423500.00")


def test_el_piso_es_trece_salarios_minimos():
    assert SMMLV_BASE_INTEGRAL == Decimal("10")
    assert FACTOR_PRESTACIONAL == Decimal("0.30")
    r = calcular_salario_integral(Decimal("20000000.00"), SMMLV)
    assert r.piso_mensual == Decimal("18505500.00")  # 13 x 1.423.500
    assert r.salario_minimo_ordinario == Decimal("14235000.00")  # 10 x 1.423.500
    assert r.factor_prestacional_minimo == Decimal("4270500.00")  # 30 % de lo anterior


def test_cumple_el_piso():
    r = calcular_salario_integral(Decimal("18505500.00"), SMMLV)
    assert r.cumple_piso is True
    assert r.faltante == Decimal("0.00")
    assert r.alertas == ()


def test_no_cumple_el_piso_y_avisa_el_faltante():
    r = calcular_salario_integral(Decimal("15000000.00"), SMMLV)
    assert r.cumple_piso is False
    assert r.faltante == Decimal("3505500.00")
    assert len(r.alertas) == 1
    assert "13 SMMLV" in r.alertas[0]


def test_rechaza_valores_no_positivos():
    with pytest.raises(ValueError):
        calcular_salario_integral(Decimal("0"), SMMLV)
    with pytest.raises(ValueError):
        calcular_salario_integral(Decimal("1000"), Decimal("-1"))
