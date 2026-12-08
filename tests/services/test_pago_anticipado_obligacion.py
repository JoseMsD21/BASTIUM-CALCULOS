"""Sprint 131, bloque E: el modo de pago anticipado y la marca de mutuo con intereses
pactados que se guardan en la obligacion llegan al motor (`_liquidar_por_obligacion`)."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.engine.financial.rate import Rate
from app.engine.interest.provider import MemoryRateProvider
from app.engine.temporal.schedulers.base import Event
from app.services.area_strategy import _liquidar_por_obligacion

D = Decimal
CORTE = date(2026, 12, 31)


def _proveedor() -> MemoryRateProvider:
    proveedor = MemoryRateProvider()
    proveedor.add_rate_period(
        date(2000, 1, 1), date(2100, 12, 31), Rate(D("0.06") / D("365")), "Art. 1617 CC"
    )
    return proveedor


def _obligacion(**extra):
    return SimpleNamespace(id=1, obligacion_padre_id=None, **extra)


def _liquidar(obligacion):
    abono = SimpleNamespace(
        obligacion_id=1, fecha=date(2026, 1, 10), monto=D("300.00"), referencia="Abono"
    )
    eventos = [
        Event(date=date(2026, 3, 1), event_type="INSTALLMENT", payload={"amount": D("1000.00")}),
        Event(date=date(2026, 4, 1), event_type="INSTALLMENT", payload={"amount": D("1000.00")}),
    ]
    return _liquidar_por_obligacion(
        [obligacion],
        [abono],
        CORTE,
        eventos_fn=lambda _o: eventos,
        rate_provider_fn=lambda _o, _c: _proveedor(),
    )


def test_sin_los_campos_se_imputa_por_defecto():
    resultado = _liquidar(_obligacion())
    assert resultado.final_balance().principal == D("1700.00")
    assert resultado.alertas == ["Pago anticipado imputado a la obligación más próxima"]


def test_modo_saldo_a_favor_de_la_obligacion_llega_al_motor():
    resultado = _liquidar(_obligacion(pago_anticipado_modo="SALDO_A_FAVOR"))
    assert resultado.alertas == [
        "Pago anticipado registrado como saldo a favor; se aplica en la fecha de vencimiento"
    ]


def test_mutuo_con_intereses_pactados_agrega_la_alerta():
    resultado = _liquidar(_obligacion(mutuo_con_intereses_pactados=True))
    assert any("Art. 1554/2229" in alerta for alerta in resultado.alertas)


def test_valores_vacios_se_tratan_como_el_default():
    obligacion = _obligacion(pago_anticipado_modo=None, mutuo_con_intereses_pactados=None)
    resultado = _liquidar(obligacion)
    assert resultado.alertas == ["Pago anticipado imputado a la obligación más próxima"]
