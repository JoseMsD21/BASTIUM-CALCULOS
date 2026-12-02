"""Pagos anticipados (Sprint 131, bloque E; respuesta del despacho del 27/11/2026, Sprint 118 P4).

Un abono hecho antes de que haya algo exigible se imputa a la(s) cuota(s) que vencen
despues, por orden de vencimiento (Art. 1552 C.C.), y reduce el capital futuro. Con
`SALDO_A_FAVOR` se registra como saldo a favor y se aplica en la fecha de vencimiento.
"""

from datetime import date
from decimal import Decimal

from app.engine.financial.rate import Rate
from app.engine.interest.provider import MemoryRateProvider
from app.engine.liquidation.engine import LiquidationCore
from app.engine.liquidation.politica import PagoAnticipadoModo
from app.engine.temporal.schedulers.base import Event

D = Decimal
CORTE = date(2026, 12, 31)


def _proveedor() -> MemoryRateProvider:
    proveedor = MemoryRateProvider()
    proveedor.add_rate_period(
        date(2000, 1, 1), date(2100, 12, 31), Rate(D("0.06") / D("365")), "Art. 1617 CC"
    )
    return proveedor


def _cuota(dia: date, monto: str) -> Event:
    payload = {"amount": D(monto), "label": "Cuota"}
    return Event(date=dia, event_type="INSTALLMENT", payload=payload)


def _abono(dia: date, monto: str) -> Event:
    return Event(date=dia, event_type="PAYMENT", payload={"amount": D(monto), "label": "Abono"})


def _eventos() -> list[Event]:
    return [
        _abono(date(2026, 1, 10), "300.00"),
        _cuota(date(2026, 3, 1), "1000.00"),
        _cuota(date(2026, 4, 1), "1000.00"),
    ]


def test_el_default_es_imputar():
    assert LiquidationCore()._pago_anticipado_modo is PagoAnticipadoModo.IMPUTAR


def test_abono_anticipado_reduce_el_capital_de_la_primera_cuota():
    resultado = LiquidationCore(rate_provider=_proveedor()).process(_eventos(), CORTE)
    primera_cuota = resultado.items[1]
    assert primera_cuota.balance.debt.principal == D("700.00")
    assert resultado.final_balance().principal == D("1700.00")


def test_abono_que_supera_la_primera_cuota_sigue_con_la_siguiente_por_orden():
    eventos = [
        _abono(date(2026, 1, 10), "1500.00"),
        _cuota(date(2026, 3, 1), "1000.00"),
        _cuota(date(2026, 4, 1), "1000.00"),
    ]
    resultado = LiquidationCore(rate_provider=_proveedor()).process(eventos, CORTE)
    assert resultado.items[1].balance.debt.principal == D("0.00")
    assert resultado.items[2].balance.debt.principal == D("500.00")


def test_el_interes_se_causa_solo_sobre_el_capital_ya_neto_del_abono():
    resultado = LiquidationCore(rate_provider=_proveedor()).process(
        [_abono(date(2026, 1, 10), "300.00"), _cuota(date(2026, 3, 1), "1000.00")], CORTE
    )
    esperado = LiquidationCore(rate_provider=_proveedor()).process(
        [_cuota(date(2026, 3, 1), "700.00")], CORTE
    )
    assert resultado.total_interest_accrued() == esperado.total_interest_accrued()


def test_el_total_pagado_y_el_saldo_a_favor_cuadran_una_vez_aplicado():
    resultado = LiquidationCore(rate_provider=_proveedor()).process(_eventos(), CORTE)
    assert resultado.total_payments_applied() == D("300.00")
    assert resultado.total_saldo_a_favor() == D("0.00")


def test_abono_anticipado_sin_ninguna_cuota_posterior_queda_como_saldo_a_favor():
    resultado = LiquidationCore(rate_provider=_proveedor()).process(
        [_abono(date(2026, 1, 10), "300.00")], CORTE
    )
    assert resultado.total_saldo_a_favor() == D("300.00")
    assert resultado.final_balance().total() == D("0.00")


def test_modo_saldo_a_favor_aplica_el_abono_en_la_fecha_de_vencimiento():
    nucleo = LiquidationCore(
        rate_provider=_proveedor(), pago_anticipado_modo=PagoAnticipadoModo.SALDO_A_FAVOR
    )
    resultado = nucleo.process(_eventos(), CORTE)
    assert resultado.items[0].saldo_a_favor == D("300.00")
    assert resultado.items[1].balance.debt.principal == D("700.00")
    assert resultado.total_saldo_a_favor() == D("0.00")


def test_alerta_en_modo_imputar():
    resultado = LiquidationCore(rate_provider=_proveedor()).process(_eventos(), CORTE)
    assert resultado.alertas == ["Pago anticipado imputado a la obligación más próxima"]


def test_alerta_de_posible_perjuicio_en_mutuo_con_intereses_pactados():
    nucleo = LiquidationCore(rate_provider=_proveedor(), mutuo_con_intereses_pactados=True)
    resultado = nucleo.process(_eventos(), CORTE)
    assert any("posible perjuicio al acreedor (Art. 1554/2229)" in a for a in resultado.alertas)


def test_sin_pago_anticipado_no_hay_alertas():
    resultado = LiquidationCore(rate_provider=_proveedor()).process(
        [_cuota(date(2026, 3, 1), "1000.00"), _abono(date(2026, 3, 15), "100.00")], CORTE
    )
    assert resultado.alertas == []


def test_sobrepago_a_mitad_del_proceso_queda_como_saldo_a_favor_y_no_reduce_cuotas_futuras():
    eventos = [
        _cuota(date(2026, 3, 1), "1000.00"),
        _abono(date(2026, 3, 15), "1500.00"),
        _cuota(date(2026, 4, 1), "1000.00"),
    ]
    resultado = LiquidationCore(rate_provider=_proveedor()).process(eventos, CORTE)
    abono = resultado.items[1]
    assert abono.saldo_a_favor > D("0.00")
    assert resultado.items[2].balance.debt.principal == D("1000.00")
    assert resultado.alertas == []
