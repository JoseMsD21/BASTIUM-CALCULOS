"""Núcleo: lectura de cifras, cifras en letras, calendario judicial y huellas."""

from datetime import date
from decimal import Decimal

import pytest

from bastium.nucleo.calendario import (
    CalendarioJudicial,
    PerfilCalendario,
    domingo_de_pascua,
    festivos,
)
from bastium.nucleo.dinero import a_decimal, leer_monto
from bastium.nucleo.errores import DatoInvalido
from bastium.nucleo.huella import huella_contenido, json_canonico
from bastium.nucleo.letras import fecha_en_letras, monto_en_letras, numero_en_letras
from bastium.nucleo.texto import fechas_en

CAL = CalendarioJudicial()
P = PerfilCalendario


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


@pytest.mark.parametrize(
    ("n", "letras"),
    [
        (0, "cero"),
        (1, "uno"),
        (16, "dieciséis"),
        (21, "veintiuno"),
        (100, "cien"),
        (101, "ciento uno"),
        (1001, "mil uno"),
        (21000, "veintiún mil"),
        (101000, "ciento un mil"),
        (1_000_000, "un millón"),
        (21_000_000, "veintiún millones"),
        (2_000_000_000, "dos mil millones"),
        (1_500_000, "un millón quinientos mil"),
        (3_501_810, "tres millones quinientos un mil ochocientos diez"),
    ],
)
def test_numero_en_letras(n, letras):
    assert numero_en_letras(n) == letras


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
    ],
)
def test_monto_en_letras(monto, esperado):
    assert monto_en_letras(Decimal(monto)) == esperado


def test_fecha_en_letras():
    assert fecha_en_letras(date(2026, 11, 30)) == (
        "treinta (30) de noviembre de dos mil veintiséis (2026)"
    )
    assert fecha_en_letras(date(2026, 1, 1)).startswith("primero (1) de enero")


def test_pascua_conocida():
    assert domingo_de_pascua(2026) == date(2026, 4, 5)
    assert domingo_de_pascua(2027) == date(2027, 3, 28)


def test_festivos_2026_emiliani_y_moviles():
    fechas = {f.fecha for f in festivos(2026)}
    for esperado in [
        date(2026, 1, 12),  # Reyes (6 ene, martes) -> lunes 12
        date(2026, 3, 23),  # San José
        date(2026, 4, 2), date(2026, 4, 3),  # Jueves y Viernes Santo
        date(2026, 5, 18),  # Ascensión
        date(2026, 6, 8),  # Corpus Christi
        date(2026, 6, 15),  # Sagrado Corazón
        date(2026, 6, 29),  # San Pedro (lunes)
        date(2026, 7, 13),  # Chiquinquirá (Ley 2578 de 2026)
        date(2026, 11, 2), date(2026, 11, 16),
    ]:
        assert esperado in fechas, esperado
    assert len(festivos(2025)) == 18  # sin Chiquinquirá antes de 2026


def test_chiquinquira_fechas_del_despacho():
    por_nombre = {f.fecha for a in (2026, 2027, 2028) for f in festivos(a) if not f.verificado}
    assert por_nombre == {date(2026, 7, 13), date(2027, 7, 12), date(2028, 7, 10)}


def test_vacancia_hasta_el_10_de_enero():
    # Plazo que vence en vacancia pasa al primer hábil después del 10 de enero.
    v = CAL.sumar_dias(date(2026, 12, 18), 1)
    assert v.fecha == date(2027, 1, 12)  # 11 ene 2027 es lunes festivo (Reyes)
    assert CAL.es_habil(date(2028, 1, 11))  # martes 11 de enero de 2028: hábil


def test_semana_santa_suspende_ordinario_no_tutela():
    assert not CAL.es_habil(date(2026, 3, 30), P.JUDICIAL_ORDINARIO)  # lunes santo
    assert CAL.es_habil(date(2026, 3, 30), P.TUTELA)


def test_traza_explica_dias_saltados():
    v = CAL.sumar_dias(date(2026, 11, 13), 3)  # viernes; lunes 16 festivo
    assert v.fecha == date(2026, 11, 19)
    motivos = dict(v.traza)
    assert "festivo" in motivos[date(2026, 11, 16)]


def test_festivo_por_verificar_toma_la_fecha_mas_temprana():
    v = CAL.sumar_dias(date(2026, 7, 10), 1)  # viernes; lunes 13 Chiquinquirá
    assert v.fecha == date(2026, 7, 13)
    assert v.fecha_sin_festivos_por_verificar == date(2026, 7, 13)
    assert any("pendiente de verificación" in a for a in v.alertas)


def test_meses_fecha_a_fecha_y_cierre_en_habil():
    v = CAL.sumar_meses(date(2026, 1, 31), 1)
    assert v.fecha == date(2026, 3, 2)  # 28 feb sábado -> lunes 2 de marzo
    assert any("último día del mes" in a for a in v.alertas)


def test_mercantil_dias_comunes_cierre_en_habil():
    v = CAL.sumar_dias(date(2026, 11, 13), 2, P.MERCANTIL_CONVENCIONAL)
    assert v.fecha == date(2026, 11, 17)  # 15 dom -> 16 festivo -> 17


def test_notificacion_ley_2213():
    surtida, inicio, alertas = CAL.notificacion_mensaje_datos(date(2026, 11, 23))
    assert surtida == date(2026, 11, 25)
    assert inicio == date(2026, 11, 26)
    assert alertas


def test_json_canonico_y_huella_estables():
    a = {"b": Decimal("1.50"), "a": date(2026, 1, 1)}
    assert json_canonico(a) == '{"a":"2026-01-01","b":"1.50"}'
    assert huella_contenido(a) == huella_contenido(dict(reversed(list(a.items()))))
    with pytest.raises(TypeError):
        json_canonico({"x": 1.5})


def test_fechas_en_texto_y_fecha_imposible():
    hallazgos = fechas_en("El 15 de marzo de 2024 y el 31/02/2025 y 2026-11-30.")
    assert [h[0] for h in hallazgos] == [date(2024, 3, 15), None, date(2026, 11, 30)]
