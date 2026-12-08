from decimal import Decimal

import pytest

from app.core.letras import monto_en_letras, numero_en_letras


@pytest.mark.parametrize(
    ("numero", "esperado"),
    [
        (0, "cero"),
        (1, "uno"),
        (15, "quince"),
        (16, "dieciséis"),
        (21, "veintiuno"),
        (22, "veintidós"),
        (30, "treinta"),
        (31, "treinta y uno"),
        (100, "cien"),
        (101, "ciento uno"),
        (500, "quinientos"),
        (999, "novecientos noventa y nueve"),
        (1000, "mil"),
        (1001, "mil uno"),
        (21000, "veintiún mil"),
        (101000, "ciento un mil"),
        (1000000, "un millón"),
        (2000000, "dos millones"),
        (1500000, "un millón quinientos mil"),
        (21000000, "veintiún millones"),
        (1000000000, "mil millones"),
        (2500000000, "dos mil quinientos millones"),
        (1000000000000, "un billón"),
        (3000007, "tres millones siete"),
    ],
)
def test_numero_en_letras(numero, esperado):
    assert numero_en_letras(numero) == esperado


@pytest.mark.parametrize(
    ("monto", "esperado"),
    [
        (
            Decimal("1500000"),
            "Un millón quinientos mil pesos con 00/100 M/CTE ($1.500.000,00)",
        ),
        (
            Decimal("2000000.50"),
            "Dos millones de pesos con 50/100 M/CTE ($2.000.000,50)",
        ),
        (Decimal("1"), "Un peso con 00/100 M/CTE ($1,00)"),
        (Decimal("0.99"), "Cero pesos con 99/100 M/CTE ($0,99)"),
        (
            Decimal("9033040.20"),
            "Nueve millones treinta y tres mil cuarenta pesos con 20/100 M/CTE ($9.033.040,20)",
        ),
        (Decimal("21000"), "Veintiún mil pesos con 00/100 M/CTE ($21.000,00)"),
        (Decimal("1000.005"), "Mil pesos con 01/100 M/CTE ($1.000,01)"),
    ],
)
def test_monto_en_letras(monto, esperado):
    assert monto_en_letras(monto) == esperado


def test_monto_negativo_no_se_escribe_en_letras():
    with pytest.raises(ValueError):
        monto_en_letras(Decimal("-1"))


@pytest.mark.parametrize(
    ("monto", "esperado"),
    [
        ("1500000", "UN MILLÓN QUINIENTOS MIL PESOS M/CTE ($1.500.000,00)"),
        ("1000000", "UN MILLÓN DE PESOS M/CTE ($1.000.000,00)"),
        ("1", "UN PESO M/CTE ($1,00)"),
        ("21", "VEINTIÚN PESOS M/CTE ($21,00)"),
        ("249095", "DOSCIENTOS CUARENTA Y NUEVE MIL NOVENTA Y CINCO PESOS M/CTE ($249.095,00)"),
        (
            "350017.10",
            "TRESCIENTOS CINCUENTA MIL DIECISIETE PESOS CON DIEZ CENTAVOS M/CTE ($350.017,10)",
        ),
        ("0.01", "CERO PESOS CON UN CENTAVO M/CTE ($0,01)"),
        ("2000000.21", "DOS MILLONES DE PESOS CON VEINTIÚN CENTAVOS M/CTE ($2.000.000,21)"),
    ],
)
def test_monto_en_letras_estilo_escrito(monto, esperado):
    """El estilo de los escritos del despacho (suite del gestor, Sprint 132)."""
    assert monto_en_letras(Decimal(monto), "escrito") == esperado


def test_estilo_desconocido_se_rechaza():
    with pytest.raises(ValueError, match="Estilo"):
        monto_en_letras(Decimal("1"), "notarial")
