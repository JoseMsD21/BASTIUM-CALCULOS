"""Dinero del gestor: leer montos escritos y convertir a Decimal sin float."""

from decimal import Decimal

import pytest

from app.gestor.nucleo.dinero import a_decimal, leer_monto
from app.gestor.nucleo.errores import DatoInvalido


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("1.500.000", "1500000"),
        ("$ 1.500.000,50", "1500000.50"),
        ("1500000", "1500000"),
        ("1500000,5", "1500000.5"),
        ("1.500", "1500"),
        ("1,500,000.50", "1500000.50"),
        ("COP 350.017,10", "350017.10"),
        ("-2.000", "-2000"),
    ],
)
def test_leer_monto_valido(texto, esperado):
    assert leer_monto(texto) == Decimal(esperado)


@pytest.mark.parametrize("texto", ["1500.5", "1.50.000", "1,500", "abc", "", "1,2,3", "1.500,123"])
def test_leer_monto_rechaza_ambiguos(texto):
    with pytest.raises(DatoInvalido):
        leer_monto(texto)


def test_a_decimal_rechaza_float():
    with pytest.raises(TypeError):
        a_decimal(0.1)
