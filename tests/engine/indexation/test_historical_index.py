from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core.exceptions import IPCMensualNoDisponibleError
from app.engine.indexation.historical_index import (
    _IPC_MENSUAL,
    _IPC_VARIACION_ANUAL,
    _TRAMOS_IBC_USURA,
    get_auxilio_transporte_for_year,
    get_ibc_usura_for_date,
    get_ipc_for_date,
    get_ipc_interpolado_for_date,
    get_ipc_interpolado_mensual_for_date,
    get_ipc_mensual_for_month,
    get_smlmv_for_year,
    get_tramos_ibc_usura_between,
    get_ultima_fecha_certificada_ibc_usura,
    get_uvt_for_year,
)
from app.engine.temporal.calendar import CalendarUtils


@pytest.fixture(autouse=True)
def _parametros_legales_en_memoria():
    # El engine en memoria y los parches de database_module.engine /
    # session_module.SessionLocal ya los deja listos el conftest.py raiz
    # (Sprint 28) antes de que esta fixture arranque.
    from database.migraciones.migrate_parametros_legales import migrar

    migrar()


def test_smlmv_2026_valor_conocido():
    assert get_smlmv_for_year(2026) == Decimal("1750905.00")


def test_smlmv_1984_primer_anio_disponible():
    assert get_smlmv_for_year(1984) == Decimal("11298.00")


def test_smlmv_fuera_de_rango_lanza_value_error():
    with pytest.raises(ValueError):
        get_smlmv_for_year(2027)
    with pytest.raises(ValueError):
        get_smlmv_for_year(1983)


def test_smlmv_2010_valor_conocido_interior_del_rango():
    # Chequeo puntual en la mitad de la serie (no solo en los extremos 1984/2026),
    # para detectar un error de transcripcion en un año intermedio.
    assert get_smlmv_for_year(2010) == Decimal("515000.00")


def test_uvt_2006_primer_anio_disponible():
    # Ley 1111 de 2006 crea la UVT; primer valor fijado ($20.000).
    assert get_uvt_for_year(2006) == Decimal("20000.00")


def test_uvt_2026_valor_conocido():
    assert get_uvt_for_year(2026) == Decimal("52374.00")


def test_uvt_2021_valor_conocido_interior_del_rango():
    # Chequeo puntual en un año interior, no solo en los extremos.
    assert get_uvt_for_year(2021) == Decimal("36308.00")


def test_uvt_fuera_de_rango_lanza_value_error():
    with pytest.raises(ValueError):
        get_uvt_for_year(2027)
    with pytest.raises(ValueError):
        get_uvt_for_year(2005)


def test_ipc_variacion_2025_valor_conocido():
    assert _IPC_VARIACION_ANUAL[2025] == Decimal("5.10")


def test_ipc_variacion_1967_primer_anio_disponible():
    assert _IPC_VARIACION_ANUAL[1967] == Decimal("7.90")


def test_ipc_variacion_valores_conocidos_en_anios_interiores():
    # test_ipc_ratio_entre_anios_consecutivos... solo confirma el ultimo eslabon
    # de la cadena (2024->2025), y una entrada intermedia con un digito
    # transpuesto (pero aun positiva) no rompe la monotonicidad -- ninguna de
    # las dos pruebas existentes detectaria un error de transcripcion en, por
    # ejemplo, 1990 o 2008. Estos tres valores se verificaron independientemente
    # contra el PDF (paginas 55-62), repartidos en distintas decadas de la serie.
    assert _IPC_VARIACION_ANUAL[1990] == Decimal("32.36")
    assert _IPC_VARIACION_ANUAL[2008] == Decimal("7.67")
    assert _IPC_VARIACION_ANUAL[2015] == Decimal("6.77")


def test_ipc_ratio_entre_anios_consecutivos_coincide_con_la_variacion_publicada():
    ratio = get_ipc_for_date(date(2025, 12, 31)) / get_ipc_for_date(date(2024, 12, 31))
    assert ratio == Decimal("1") + Decimal("5.10") / Decimal("100")


def test_ipc_indice_acumulado_es_estrictamente_creciente():
    anios = sorted(_IPC_VARIACION_ANUAL)
    valores = [get_ipc_for_date(date(anio, 12, 31)) for anio in anios]
    assert valores == sorted(valores)
    assert len(set(valores)) == len(valores)


def test_ipc_fuera_de_rango_lanza_value_error():
    with pytest.raises(ValueError):
        get_ipc_for_date(date(1966, 12, 31))
    with pytest.raises(ValueError):
        get_ipc_for_date(date(2026, 1, 1))


def test_ibc_usura_primer_tramo_1997():
    ibc, usura = get_ibc_usura_for_date(date(1997, 7, 1))
    assert ibc == Decimal("36.50")
    assert usura == Decimal("54.75")


def test_ibc_usura_ultimo_tramo_2026():
    ibc, usura = get_ibc_usura_for_date(date(2026, 7, 31))
    assert ibc == Decimal("19.19")
    assert usura == Decimal("28.79")


def test_ibc_usura_limite_tramo_ordinario_fin_de_2016():
    # Frontera comun entre dos tramos con tasas distintas, sin ninguna
    # anomalia de fuente involucrada -- complementa el test del solape de
    # septiembre 2017 (que si es un caso especial) con el caso base.
    ibc_2016, _ = get_ibc_usura_for_date(date(2016, 12, 31))
    assert ibc_2016 == Decimal("21.99")

    ibc_2017, _ = get_ibc_usura_for_date(date(2017, 1, 1))
    assert ibc_2017 == Decimal("22.34")


def test_ibc_usura_limite_solape_septiembre_2017():
    # La SFC transiciono de certificacion trimestral a mensual en sep-2017; la
    # fuente trae un tramo trimestral (jul-sep, 21.98%) y uno mensual nuevo
    # (solo sep, 21.48%) que se solapan en la tabla original. Se resolvio
    # truncando el tramo trimestral al 31-ago y dejando el mensual como
    # autoritativo para septiembre (ver spec, seccion "Hallazgo relevante").
    ibc_agosto, _ = get_ibc_usura_for_date(date(2017, 8, 31))
    assert ibc_agosto == Decimal("21.98")

    ibc_septiembre, _ = get_ibc_usura_for_date(date(2017, 9, 1))
    assert ibc_septiembre == Decimal("21.48")


def test_ibc_usura_fuera_de_rango_lanza_value_error():
    # Sprint 81: 1997-06-30 paso a estar DENTRO del rango (la serie ahora
    # arranca en 1971-10-29) -- el limite inferior real ahora es un dia antes
    # de esa fecha.
    with pytest.raises(ValueError):
        get_ibc_usura_for_date(date(1971, 10, 28))
    with pytest.raises(ValueError):
        get_ibc_usura_for_date(date(2026, 8, 1))


def test_ultima_fecha_certificada_ibc_usura_es_el_fin_del_ultimo_tramo_cargado():
    # Sprint 110 (respuesta del despacho, 26/08/2026: "NUNCA extrapolar"): la
    # tabla sembrada termina el 2026-07-31 -- ultimo dia con tasa de usura
    # certificada por la Superfinanciera.
    assert get_ultima_fecha_certificada_ibc_usura() == date(2026, 7, 31)


def test_tramos_ibc_usura_sin_vacios_ni_solapes():
    tramos = sorted(_TRAMOS_IBC_USURA, key=lambda t: t.inicio)
    for anterior, actual in zip(tramos, tramos[1:], strict=False):
        assert actual.inicio == anterior.fin + timedelta(days=1), (
            f"Vacio o solape entre {anterior} y {actual}"
        )


def test_usura_es_1_5_veces_ibc_en_todos_los_tramos():
    for tramo in _TRAMOS_IBC_USURA:
        esperado = tramo.ibc_anual * Decimal("1.5")
        assert abs(tramo.usura_anual - esperado) <= Decimal("0.01"), (
            f"{tramo}: usura {tramo.usura_anual} no es ~1.5x ibc {tramo.ibc_anual} "
            f"(esperado {esperado})"
        )


def test_ipc_interpolado_en_cierre_de_anio_coincide_con_get_ipc_for_date():
    assert get_ipc_interpolado_for_date(date(2025, 12, 31)) == get_ipc_for_date(date(2025, 12, 31))


def test_ipc_interpolado_en_2024_07_01_es_promedio_ponderado_por_dias():
    v_2023 = get_ipc_for_date(date(2023, 12, 31))
    v_2024 = get_ipc_for_date(date(2024, 12, 31))
    # 2024 es bisiesto (366 dias): del 31-dic-2023 al 1-jul-2024 hay 183 dias (t1),
    # del 1-jul-2024 al 31-dic-2024 hay otros 183 dias (t2).
    t1 = Decimal(183)
    t2 = Decimal(183)
    esperado = (t1 * v_2024 + t2 * v_2023) / (t1 + t2)
    assert get_ipc_interpolado_for_date(date(2024, 7, 1)) == esperado


def test_ipc_interpolado_fecha_posterior_al_ultimo_anio_usa_el_ultimo_indice_disponible():
    # La serie no tiene 2026 (la fuente del PDF no lo trae). Cualquier fecha de 2026
    # en adelante usa el indice de 2025 como aproximacion.
    assert get_ipc_interpolado_for_date(date(2026, 7, 19)) == get_ipc_for_date(date(2025, 12, 31))
    assert get_ipc_interpolado_for_date(date(2030, 1, 1)) == get_ipc_for_date(date(2025, 12, 31))


def test_ipc_interpolado_fecha_anterior_a_1967_lanza_value_error():
    with pytest.raises(ValueError):
        get_ipc_interpolado_for_date(date(1966, 12, 31))


def test_ipc_interpolado_antes_de_1954_08_01_retorna_indice_uno():
    # Limite de vacio absoluto (Sprint 8, respuesta del despacho 22/08/2026):
    # antes de que existiera estadistica nacional de IPC, el indice se fija en
    # 1.000000 en vez de lanzar ValueError.
    assert get_ipc_interpolado_for_date(date(1954, 7, 31)) == Decimal("1.000000")
    assert get_ipc_interpolado_for_date(date(1900, 1, 1)) == Decimal("1.000000")


def test_ipc_interpolado_en_1954_08_01_no_aplica_el_limite_de_vacio():
    # El limite del despacho cubre solo el vacio ANTERIOR a 1954-08-01 -- esa
    # fecha en adelante sigue el flujo normal, que para este año en particular
    # todavia no tiene serie de variacion anual cargada (_IPC_VARIACION_ANUAL
    # empieza en 1967) y por lo tanto sigue lanzando ValueError; el limite no
    # inventa dato donde tampoco lo hay, solo resuelve el hueco anterior a la
    # existencia misma del indice.
    with pytest.raises(ValueError):
        get_ipc_interpolado_for_date(date(1954, 8, 1))


def test_ipc_interpolado_primer_anio_usa_ancla_implicita_de_100():
    # 1967 es el primer año de la serie; el año anterior (1966) no está en el
    # diccionario, así que v1 debe ser el ancla implícita 100 (misma convención
    # que _construir_indice_ipc_acumulado, ver docstring del módulo).
    v_1967 = get_ipc_for_date(date(1967, 12, 31))
    t1 = Decimal(181)  # 31-dic-1966 -> 30-jun-1967
    t2 = Decimal(184)  # 30-jun-1967 -> 31-dic-1967
    esperado = (t1 * v_1967 + t2 * Decimal("100")) / (t1 + t2)
    assert get_ipc_interpolado_for_date(date(1967, 6, 30)) == esperado


_IPC_MENSUAL_FIXTURE = {
    (2025, 10): Decimal("1180.50"),
    (2025, 11): Decimal("1183.20"),
    (2025, 12): Decimal("1186.00"),
}


@pytest.fixture
def _ipc_mensual_de_prueba(monkeypatch):
    # Valores de ejemplo, NO datos reales del DANE -- Sprint 8 dejo la tabla
    # real (historical_index._IPC_MENSUAL) vacia a proposito hasta que el
    # despacho aporte la fuente (ver docs/despacho/Preguntas-Para-Abogado-Respondidas.md). Esta
    # fixture
    # solo prueba que la matematica de interpolacion por dias es correcta.
    import app.engine.indexation.historical_index as historical_index_module

    monkeypatch.setattr(historical_index_module, "_IPC_MENSUAL", _IPC_MENSUAL_FIXTURE)


def test_ipc_mensual_no_disponible_lanza_error_explicito():
    # Antes de enero de 2003 la tabla (_IPC_MENSUAL) no tiene dato real ni forma
    # de estimarlo (no es un mes "futuro", es un hueco historico) -- sigue
    # lanzando IPCMensualNoDisponibleError. Los meses posteriores al ultimo
    # certificado por el DANE ya NO lanzan: se estiman (Sprint 8, respuesta del
    # despacho 22/08/2026 -- ver test_ipc_mensual_futuro_se_estima_con_media_geometrica).
    with pytest.raises(IPCMensualNoDisponibleError):
        get_ipc_mensual_for_month(2002, 12)


def test_ipc_mensual_futuro_se_estima_con_media_geometrica_de_ultimos_12_meses():
    # Sprint 8 (respuesta del despacho 22/08/2026, "Sprint 8 (seguimiento 2)"):
    # un mes que el DANE todavia no certifica no debe bloquear la liquidacion --
    # se estima con la media geometrica de la variacion MENSUAL (no anual) de
    # los ultimos 12 meses conocidos, formula exacta que exigio el despacho:
    # VIPC_Estimada = [prod(1 + VIPC_m/100)^(1/12) - 1] * 100, aplicada de forma
    # compuesta sobre el ultimo indice real conocido.
    ultimo_anio, ultimo_mes = max(_IPC_MENSUAL)
    ultimo_valor = _IPC_MENSUAL[(ultimo_anio, ultimo_mes)]

    meses = sorted(_IPC_MENSUAL)[-13:]
    producto = Decimal("1")
    for anterior, actual in zip(meses, meses[1:], strict=False):
        v_anterior = _IPC_MENSUAL[anterior]
        v_actual = _IPC_MENSUAL[actual]
        producto *= Decimal("1") + (v_actual - v_anterior) / v_anterior
    tasa_esperada = producto ** (Decimal("1") / Decimal("12")) - Decimal("1")

    siguiente_anio, siguiente_mes = (
        (ultimo_anio, ultimo_mes + 1) if ultimo_mes < 12 else (ultimo_anio + 1, 1)
    )
    esperado_1_mes = ultimo_valor * (Decimal("1") + tasa_esperada)
    assert get_ipc_mensual_for_month(siguiente_anio, siguiente_mes) == esperado_1_mes

    # 2 meses adelante: la tasa se compone (no se suma linealmente).
    anio_2, mes_2 = (
        (siguiente_anio, siguiente_mes + 1)
        if siguiente_mes < 12
        else (siguiente_anio + 1, 1)
    )
    esperado_2_meses = ultimo_valor * (Decimal("1") + tasa_esperada) ** 2
    assert get_ipc_mensual_for_month(anio_2, mes_2) == esperado_2_meses


def test_ipc_interpolado_mensual_con_fecha_futura_usa_meses_estimados():
    # Una fecha a mitad de un mes futuro (no certificado) debe interpolar entre
    # dos meses estimados igual que lo hace entre dos meses reales.
    ultimo_anio, ultimo_mes = max(_IPC_MENSUAL)
    siguiente_anio, siguiente_mes = (
        (ultimo_anio, ultimo_mes + 1) if ultimo_mes < 12 else (ultimo_anio + 1, 1)
    )
    fecha_mitad_mes = date(siguiente_anio, siguiente_mes, 15)

    v_mes_anterior = get_ipc_mensual_for_month(ultimo_anio, ultimo_mes)
    v_mes_actual = get_ipc_mensual_for_month(siguiente_anio, siguiente_mes)
    ultimo_dia = CalendarUtils.safe_create_date(siguiente_anio, siguiente_mes, 31)
    t1 = (fecha_mitad_mes - CalendarUtils.safe_create_date(ultimo_anio, ultimo_mes, 31)).days
    t2 = (ultimo_dia - fecha_mitad_mes).days
    esperado = (Decimal(t1) * v_mes_actual + Decimal(t2) * v_mes_anterior) / Decimal(t1 + t2)

    assert get_ipc_interpolado_mensual_for_date(fecha_mitad_mes) == esperado


def test_ipc_interpolado_mensual_en_cierre_de_mes_coincide_con_el_indice_del_mes(
    _ipc_mensual_de_prueba,
):
    assert get_ipc_interpolado_mensual_for_date(date(2025, 11, 30)) == Decimal("1183.20")


def test_ipc_interpolado_mensual_a_mitad_de_mes_es_promedio_ponderado_por_dias(
    _ipc_mensual_de_prueba,
):
    # 15 de noviembre: entre el cierre de octubre (31-oct) y el cierre de
    # noviembre (30-nov). t1 = dias desde 31-oct hasta 15-nov = 15;
    # t2 = dias desde 15-nov hasta 30-nov = 15.
    v_oct = Decimal("1180.50")
    v_nov = Decimal("1183.20")
    t1 = Decimal(15)
    t2 = Decimal(15)
    esperado = (t1 * v_nov + t2 * v_oct) / (t1 + t2)
    assert get_ipc_interpolado_mensual_for_date(date(2025, 11, 15)) == esperado


def test_ipc_interpolado_mensual_cruza_cambio_de_anio(_ipc_mensual_de_prueba):
    # 10 de diciembre: entre el cierre de noviembre (30-nov) y el cierre de
    # diciembre (31-dic). t1 = 10, t2 = 21.
    v_nov = Decimal("1183.20")
    v_dic = Decimal("1186.00")
    t1 = Decimal(10)
    t2 = Decimal(21)
    esperado = (t1 * v_dic + t2 * v_nov) / (t1 + t2)
    assert get_ipc_interpolado_mensual_for_date(date(2025, 12, 10)) == esperado


def test_ipc_interpolado_mensual_sin_mes_anterior_cargado_lanza_error(_ipc_mensual_de_prueba):
    # 15 de octubre necesita el cierre de septiembre, que no esta en la fixture.
    with pytest.raises(IPCMensualNoDisponibleError):
        get_ipc_interpolado_mensual_for_date(date(2025, 10, 15))


def test_ipc_mensual_tiene_279_entradas_2003_01_a_2026_03():
    # 23 años completos (2003-2025) x 12 meses + 3 meses de 2026 (ene-mar,
    # los unicos certificados por el DANE al momento de esta carga -- ver
    # docs/Archivos de referencia abogado/_markdown/Historico IPC.md, que trae
    # abril-diciembre de 2026 en blanco).
    assert len(_IPC_MENSUAL) == 23 * 12 + 3
    assert min(_IPC_MENSUAL) == (2003, 1)
    assert max(_IPC_MENSUAL) == (2026, 3)


def test_ipc_mensual_primer_valor_de_la_serie_enero_2003():
    assert get_ipc_mensual_for_month(2003, 1) == Decimal("50.42")


def test_ipc_mensual_base_diciembre_2018_es_100():
    # La fuente certifica "Base Diciembre de 2018 = 100,00" -- confirma que la
    # tabla se transcribio con el mes/columna correctos.
    assert get_ipc_mensual_for_month(2018, 12) == Decimal("100.00")


def test_ipc_mensual_ultimo_valor_certificado_marzo_2026():
    assert get_ipc_mensual_for_month(2026, 3) == Decimal("156.94")


def test_ipc_mensual_valor_interior_abril_2025():
    assert get_ipc_mensual_for_month(2025, 4) == Decimal("149.66")


def test_ipc_mensual_valor_interior_junio_2015():
    assert get_ipc_mensual_for_month(2015, 6) == Decimal("85.21")


def test_ipc_interpolado_mensual_real_a_mitad_de_mes_es_promedio_ponderado_por_dias():
    # 15 de junio de 2020, con datos reales de la serie (no la fixture) -- entre
    # el cierre de mayo/2020 (105.36) y el cierre de junio/2020 (104.97), 15
    # dias a cada lado del mes.
    v_mayo = get_ipc_mensual_for_month(2020, 5)
    v_junio = get_ipc_mensual_for_month(2020, 6)
    t1 = Decimal(15)
    t2 = Decimal(15)
    esperado = (t1 * v_junio + t2 * v_mayo) / (t1 + t2)
    assert get_ipc_interpolado_mensual_for_date(date(2020, 6, 15)) == esperado


def test_tramos_entre_rango_dentro_de_un_solo_tramo():
    tramos = get_tramos_ibc_usura_between(date(2026, 6, 5), date(2026, 6, 20))
    assert len(tramos) == 1
    assert tramos[0].inicio == date(2026, 6, 1)
    assert tramos[0].fin == date(2026, 6, 30)
    assert tramos[0].usura_anual == Decimal("28.79")


def test_tramos_entre_rango_que_cruza_dos_meses():
    tramos = get_tramos_ibc_usura_between(date(2026, 4, 29), date(2026, 5, 2))
    assert len(tramos) == 2
    assert tramos[0].inicio == date(2026, 4, 1) and tramos[0].fin == date(2026, 4, 30)
    assert tramos[0].usura_anual == Decimal("26.76")
    assert tramos[1].inicio == date(2026, 5, 1) and tramos[1].fin == date(2026, 5, 31)
    assert tramos[1].usura_anual == Decimal("28.17")


def test_tramos_fin_anterior_a_inicio_lanza_value_error():
    with pytest.raises(ValueError):
        get_tramos_ibc_usura_between(date(2026, 5, 2), date(2026, 4, 29))


def test_tramos_fuera_de_rango_disponible_lanza_value_error():
    # Sprint 81: 1990 paso a estar DENTRO del rango (la serie ahora arranca
    # en 1971-10-29) -- se usa un rango anterior a eso para seguir probando
    # "fuera de rango" de verdad.
    with pytest.raises(ValueError):
        get_tramos_ibc_usura_between(date(1960, 1, 1), date(1960, 1, 5))


def test_auxilio_transporte_2026_valor_conocido():
    # Sprint 96 (seguimiento): SMMLV 2026 1.750.905 + auxilio 249.095 = 2.000.000.
    assert get_auxilio_transporte_for_year(2026) == Decimal("249095.00")


def test_auxilio_transporte_2010_primer_anio_disponible():
    assert get_auxilio_transporte_for_year(2010) == Decimal("61500.00")


def test_auxilio_transporte_2020_valor_conocido_interior_del_rango():
    assert get_auxilio_transporte_for_year(2020) == Decimal("102854.00")


def test_auxilio_transporte_fuera_de_rango_lanza_value_error():
    with pytest.raises(ValueError):
        get_auxilio_transporte_for_year(2027)
    with pytest.raises(ValueError):
        get_auxilio_transporte_for_year(2009)
