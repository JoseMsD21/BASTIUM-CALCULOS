"""Sprint 131, bloque G: suspension de intereses tributarios (art. 634 par. 2 E.T.).
Respuesta del despacho (27/11/2026, Sprint 120 P1 y 121 P4): intereses hasta el mes
24 inclusive; suspendidos desde el dia siguiente hasta la ejecutoria inclusive; se
reanudan el dia siguiente a la ejecutoria. No hay "11 dias"."""

from datetime import date
from decimal import Decimal

import pytest

from app.engine.financial.rate import Rate
from app.engine.interest.provider import MemoryRateProvider
from app.engine.tax.tope_suspensivo import (
    FUENTE_TOPE_SUSPENSIVO,
    BordeSuspension,
    RateProviderConTopeSuspensivo,
    calcular_fecha_reanudacion_interes,
    calcular_fecha_tope_24m,
    estimar_fecha_ejecutoria,
)


def test_fecha_tope_24m_suma_24_meses_calendario():
    assert calcular_fecha_tope_24m(date(2022, 3, 5)) == date(2024, 3, 5)


def test_fecha_tope_24m_29_de_febrero_se_topa_al_ultimo_dia_del_mes():
    # 2020-02-29 + 24 meses -> febrero de 2022 no tiene dia 29 -> 2022-02-28.
    assert calcular_fecha_tope_24m(date(2020, 2, 29)) == date(2022, 2, 28)


def test_ejemplo_del_despacho_admision_10_03_2024():
    # Respuesta del despacho: admision 10/03/2024 -> mes 24 vence el 10/03/2026;
    # ejecutoria 05/08/2026 -> suspendidos del 11/03 al 05/08; vuelven a correr el 06/08.
    assert calcular_fecha_tope_24m(date(2024, 3, 10)) == date(2026, 3, 10)
    assert calcular_fecha_reanudacion_interes(date(2026, 8, 5)) == date(2026, 8, 6)


def test_reanudacion_con_borde_exclusivo_es_la_propia_ejecutoria():
    assert calcular_fecha_reanudacion_interes(
        date(2026, 8, 5), BordeSuspension.EXCLUSIVO_FIN
    ) == date(2026, 8, 5)


def test_ejecutoria_estimada_es_10_dias_habiles_mas_un_dia_habil():
    # Notificacion lunes 2026-08-03; festivos 7 y 17 de agosto. Habiles: 4, 5, 6, 10, 11,
    # 12, 13, 14, 18, 19 (el 10.o es el 19); +1 habil -> 20.
    assert estimar_fecha_ejecutoria(date(2026, 8, 3)) == date(2026, 8, 20)


def _provider_plano() -> MemoryRateProvider:
    provider = MemoryRateProvider()
    provider.add_rate_period(
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
        rate=Rate(Decimal("0.0001")),
        source="Tasa base",
    )
    return provider


def test_suspende_estrictamente_entre_el_tope_y_la_reanudacion():
    # tope 2024-03-05, reanudacion 2024-03-21: el 5 y el 21 causan interes, del 6
    # al 20 (15 dias) no (ejecutoria 2024-03-20 inclusive).
    provider = RateProviderConTopeSuspensivo(
        _provider_plano(),
        fecha_tope_24m=date(2024, 3, 5),
        fecha_reanudacion_interes=date(2024, 3, 21),
    )
    assert provider.get_rate(date(2024, 3, 5)).value == Decimal("0.0001")
    assert provider.get_rate(date(2024, 3, 6)).value == Decimal("0")
    assert provider.get_rate(date(2024, 3, 20)).value == Decimal("0")
    assert provider.get_rate(date(2024, 3, 21)).value == Decimal("0.0001")
    assert provider.get_rate_source(date(2024, 3, 6)) == FUENTE_TOPE_SUSPENSIVO
    assert provider.get_rate_source(date(2024, 3, 21)) == "Tasa base"
    dias_suspendidos = sum(
        1
        for dia in range(1, 32)
        if provider.get_rate(date(2024, 3, dia)).value == Decimal("0")
    )
    assert dias_suspendidos == 15


def test_sin_reanudacion_conocida_suspende_desde_el_tope_en_adelante():
    provider = RateProviderConTopeSuspensivo(
        _provider_plano(), fecha_tope_24m=date(2024, 3, 5), fecha_reanudacion_interes=None
    )
    assert provider.get_rate(date(2024, 3, 5)).value == Decimal("0.0001")
    assert provider.get_rate(date(2024, 12, 31)).value == Decimal("0")


def test_reanudacion_anterior_o_igual_al_tope_no_suspende_nada():
    # Sentencia notificada antes de cumplirse los 24 meses: el tope nunca se alcanza.
    provider = RateProviderConTopeSuspensivo(
        _provider_plano(),
        fecha_tope_24m=date(2024, 3, 5),
        fecha_reanudacion_interes=date(2024, 3, 1),
    )
    assert all(
        provider.get_rate(date(2024, 3, dia)).value == Decimal("0.0001") for dia in range(1, 32)
    )


def test_dias_fuera_del_provider_base_siguen_lanzando_value_error():
    provider = RateProviderConTopeSuspensivo(
        _provider_plano(),
        fecha_tope_24m=date(2024, 3, 5),
        fecha_reanudacion_interes=date(2024, 3, 21),
    )
    with pytest.raises(ValueError):
        provider.get_rate(date(2025, 1, 1))
