"""Pruebas: comun.

Partido de `tests/services/test_area_strategy.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from datetime import date as _date
from decimal import Decimal
from decimal import Decimal as _Decimal

import pytest

from app.engine.liquidation.engine import LiquidationCore
from app.engine.liquidation.registry import AreaRegistry
from app.services.area_strategy import (
    CivilFamiliaStrategy,
    _evento_costas_procesales,
)
from tests.services.area_strategy.ayudas import (
    _obligacion_honorarios,
    _obligacion_puntual,
)


def test_registry_expone_las_6_areas():
    areas = AreaRegistry.get_available_areas()
    assert set(areas.keys()) == {
        "CIVIL_FAMILIA",
        "COMERCIAL",
        "LABORAL",
        "SANCIONATORIO",
        "HONORARIOS",
        "TRIBUTARIO",
    }


def test_civil_familia_usa_civil_annual_rate_cuando_tasa_es_cero():
    # Sprint 61: fallback silencioso -- una obligacion Civil/Familia sin tasa
    # propia (0.00, el mismo criterio ya legitimo que usan Sancionatorio/
    # Honorarios para "no aplica") debe resolver su interes con la tasa legal
    # civil por defecto (CIVIL_ANNUAL_RATE, ya sembrada por la fixture autouse
    # de este archivo como fraccion 0.06 = 6% anual -- ver linea ~145), en vez
    # de generar 0% de interes.
    obligacion = _obligacion_puntual()
    obligacion.tasa_efectiva_anual = Decimal("0.00")

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
    )

    assert resultado.final_balance().interest > Decimal("0.00")


def test_capital_concepts_incluye_los_codigos_comerciales_nuevos():
    core = LiquidationCore()
    assert "CAPITAL_LETRA_CAMBIO" in core._capital_concepts
    assert "CAPITAL_CHEQUE" in core._capital_concepts
    assert "CAPITAL_FACTURA" in core._capital_concepts


def test_capital_concepts_incluye_vacaciones():
    core = LiquidationCore()
    assert "VACACIONES" in core._capital_concepts


def test_capital_concepts_incluye_seguridad_social_e_incapacidad():
    core = LiquidationCore()
    assert "COTIZACION_PENSION" in core._capital_concepts
    assert "COTIZACION_SALUD" in core._capital_concepts
    assert "COTIZACION_ARL" in core._capital_concepts
    assert "COTIZACION_FSP" in core._capital_concepts
    assert "INCAPACIDAD_EMPLEADOR" in core._capital_concepts
    assert "SUSPENSION_INFORMATIVA" in core._capital_concepts
    assert "INCAPACIDAD_INFORMATIVA" in core._capital_concepts


def test_evento_costas_procesales_usa_costas_pct_manual_si_esta_presente():
    obligacion = _obligacion_honorarios(costas_pct_manual=_Decimal("5.00"))
    evento = _evento_costas_procesales(
        obligacion, pretensiones_reconocidas=_Decimal("10000000.00")
    )
    assert evento is not None
    assert evento.payload["amount"] == _Decimal("500000.00")
    assert evento.event_type == "COSTAS_PROCESALES"


def test_evento_costas_procesales_usa_calculo_automatico_si_hay_tipo_e_instancia():
    # fecha_origen se fuerza a 2024-06-01 (SMLMV 2024 = 1.300.000.00) para que
    # 123.500.000 caiga exactamente en el punto medio del tier menor cuantia
    # (52.000.000 a 195.000.000) -> pct = 10 - 0.5*6 = 7%. El default de
    # _obligacion_honorarios (fecha_origen=2026-01-01) tambien funcionaria,
    # pero forzar el año mantiene el mismo caso de referencia usado en el
    # resto del plan (Tasks 4, 12, 13).
    obligacion = _obligacion_honorarios()
    obligacion.fecha_origen = _date(2024, 6, 1)
    obligacion.costas_tipo_proceso = "declarativo_general"
    obligacion.costas_instancia = "primera"
    evento = _evento_costas_procesales(
        obligacion, pretensiones_reconocidas=_Decimal("123500000.00")
    )
    assert evento is not None
    assert evento.payload["amount"] == _Decimal("8645000.00")


def test_evento_costas_procesales_manual_gana_sobre_automatico():
    # 5% (no 7%, el automatico) -- dentro del rango permitido para menor cuantia
    # (3%-7%, respuesta del despacho Sprint 18) para que la validacion nueva no falle.
    obligacion = _obligacion_honorarios(costas_pct_manual=_Decimal("5.00"))
    obligacion.fecha_origen = _date(2024, 6, 1)
    obligacion.costas_tipo_proceso = "declarativo_general"
    obligacion.costas_instancia = "primera"
    evento = _evento_costas_procesales(
        obligacion, pretensiones_reconocidas=_Decimal("123500000.00")
    )
    assert evento.payload["amount"] == _Decimal("6175000.00")  # 5% manual, no el 7% automatico


def test_evento_costas_procesales_manual_fuera_de_rango_lanza_error():
    # Respuesta del despacho (docs/despacho/Preguntas-Para-Abogado-Respondidas.md, Sprint 18):
    # mayor cuantia
    # (>150 SMMLV) permite 1%-5% -- el sistema debe rechazar, no truncar, un valor
    # fuera de ese rango (ejemplo textual del despacho: "el usuario no podra ingresar
    # un 8% de agencias en derecho" en un proceso de Mayor Cuantia).
    from app.core.exceptions import CostasFueraDeRangoError

    obligacion = _obligacion_honorarios(
        costas_pct_manual=_Decimal("8.00"), fecha_origen=_date(2026, 1, 1)
    )
    # SMLMV 2026 = 1.750.905 -> 300.000.000 / 1.750.905 = ~171 SMMLV -> Mayor Cuantia.
    with pytest.raises(CostasFueraDeRangoError, match=r"8,00\u00a0%.*1,00\u00a0%-5,00\u00a0%"):
        _evento_costas_procesales(obligacion, pretensiones_reconocidas=_Decimal("300000000.00"))


def test_evento_costas_procesales_manual_dentro_de_rango_no_lanza_error():
    obligacion = _obligacion_honorarios(
        costas_pct_manual=_Decimal("3.00"), fecha_origen=_date(2026, 1, 1)
    )

    evento = _evento_costas_procesales(
        obligacion, pretensiones_reconocidas=_Decimal("300000000.00")
    )

    assert evento is not None
    assert evento.payload["amount"] == _Decimal("9000000.00")


def test_evento_costas_procesales_sin_ninguno_de_los_dos_retorna_none():
    obligacion = _obligacion_honorarios()
    evento = _evento_costas_procesales(
        obligacion, pretensiones_reconocidas=_Decimal("10000000.00")
    )
    assert evento is None


def test_evento_costas_procesales_providencia_pre_cgp_lanza_error():
    # Sprint 18 (ultraactividad CPC->CGP, Art. 624 CGP): la providencia que
    # impone costas es anterior al 1/1/2016 -- el sistema no tiene tabla de
    # tarifas pre-CGP, debe rechazar en vez de aproximar.
    from app.core.exceptions import TarifaPreCGPNoDisponibleError

    obligacion = _obligacion_honorarios()
    obligacion.fecha_origen = _date(2024, 6, 1)
    obligacion.costas_tipo_proceso = "declarativo_general"
    obligacion.costas_instancia = "primera"
    obligacion.fecha_providencia_costas = _date(2015, 6, 1)

    with pytest.raises(TarifaPreCGPNoDisponibleError):
        _evento_costas_procesales(obligacion, pretensiones_reconocidas=_Decimal("123500000.00"))


def test_evento_costas_procesales_providencia_none_no_cambia_el_comportamiento():
    # Regresion: fecha_providencia_costas=None (default del modelo, campo
    # aditivo no capturado hoy) da exactamente el mismo resultado que antes
    # de este sprint.
    obligacion = _obligacion_honorarios()
    obligacion.fecha_origen = _date(2024, 6, 1)
    obligacion.costas_tipo_proceso = "declarativo_general"
    obligacion.costas_instancia = "primera"
    assert obligacion.fecha_providencia_costas is None

    evento = _evento_costas_procesales(
        obligacion, pretensiones_reconocidas=_Decimal("123500000.00")
    )
    assert evento is not None
    assert evento.payload["amount"] == _Decimal("8645000.00")


def test_evento_costas_procesales_providencia_posterior_a_cgp_no_cambia_el_resultado():
    obligacion = _obligacion_honorarios()
    obligacion.fecha_origen = _date(2024, 6, 1)
    obligacion.costas_tipo_proceso = "declarativo_general"
    obligacion.costas_instancia = "primera"
    obligacion.fecha_providencia_costas = _date(2024, 5, 1)

    evento = _evento_costas_procesales(
        obligacion, pretensiones_reconocidas=_Decimal("123500000.00")
    )
    assert evento is not None
    assert evento.payload["amount"] == _Decimal("8645000.00")


def test_horas_extra_promedio_entra_en_cesantias_y_prima_pero_no_en_vacaciones():
    from datetime import date
    from decimal import Decimal

    from app.engine.temporal.schedulers.labor import LaborScheduler

    eventos = LaborScheduler(
        salario_base=Decimal("3000000.00"),
        dias_trabajados=360,
        fecha_liquidacion=date(2020, 12, 31),
        horas_extra_promedio=Decimal("16250.00"),
    ).generate()
    montos = {e.event_type: e.payload["amount"] for e in eventos}

    assert montos["CESANTIAS"] == Decimal("3016250.00")
    assert montos["INTERESES_CESANTIAS"] == Decimal("361950.00")
    assert montos["PRIMA_JUNIO"] == Decimal("1508125.00")
    assert montos["VACACIONES"] == Decimal("1500000.00")
