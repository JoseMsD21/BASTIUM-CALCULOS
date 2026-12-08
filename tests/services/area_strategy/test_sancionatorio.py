"""Pruebas: sancionatorio.

Partido de `tests/services/test_area_strategy.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from decimal import Decimal
from decimal import Decimal as _Decimal

import pytest

from app.engine.indexation.historical_index import (
    get_ipc_interpolado_for_date,
)
from app.engine.indexation.ipc import IPCIndexation
from app.services.area_strategy import (
    SancionatorioStrategy,
)
from database.models import (
    TipoObligacion,
)
from tests.services.area_strategy.ayudas import (
    _obligacion_sancionatoria,
    _sembrar_prescripcion_ejecutiva,
)


class TestSancionatorioStrategy:
    def test_liquida_multa_pre_2020_convirtiendo_smlmv_a_pesos(self):
        obligacion = _obligacion_sancionatoria()

        resultado = SancionatorioStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2019, 6, 1)
        )

        # SMLMV 2019 = 828116.00 (ver historical_index.py); 2 SMLMV = 1656232.00.
        assert resultado.final_balance().principal == Decimal("1656232.00")

    def test_liquida_multa_posterior_a_2020_convirtiendo_uvt_a_pesos(self):
        obligacion = _obligacion_sancionatoria(fecha_origen=date(2021, 1, 1))

        resultado = SancionatorioStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        # UVT 2021 = 36308.00; cantidad_smlmv_uvt por defecto en el factory es 2.
        assert resultado.final_balance().principal == Decimal("72616.00")

    def test_falta_cantidad_smlmv_uvt_lanza_value_error(self):
        obligacion = _obligacion_sancionatoria(cantidad_smlmv_uvt=None)

        with pytest.raises(ValueError):
            SancionatorioStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2019, 6, 1)
            )

    def test_obligacion_recurrente_lanza_value_error(self):
        obligacion = _obligacion_sancionatoria()
        obligacion.tipo = TipoObligacion.RECURRENTE

        with pytest.raises(ValueError):
            SancionatorioStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2019, 6, 1)
            )

    def test_multa_impaga_acumula_interes_moratorio_si_se_pacto_tasa(self):
        obligacion = _obligacion_sancionatoria(tasa_efectiva_anual=Decimal("24.00"))

        resultado = SancionatorioStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2020, 6, 1)
        )

        assert resultado.final_balance().interest > Decimal("0.00")

    def test_soporta_indexacion_ipc_es_true(self):
        # Sprint 43: SancionatorioStrategy ahora SI soporta IPC (condicional,
        # la conversion SMLMV/UVT ya anclada a la fecha del hecho es siempre la
        # excepcion del despacho con el motor actual -- ver docstring de la clase).
        assert SancionatorioStrategy().soporta_indexacion_ipc is True

    def test_sin_indexacion_ipc_no_genera_evento_indexation(self):
        obligacion = _obligacion_sancionatoria()  # aplica_indexacion_ipc no seteado -> falsy

        resultado = SancionatorioStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2020, 6, 1)
        )

        assert resultado.final_balance().indexation == Decimal("0.00")
        assert all(item.balance.event_type != "INDEXATION" for item in resultado.items)

    def test_aplica_indexacion_ipc_indexa_el_capital_ya_convertido_a_pesos(self):
        # Sprint 43: la excepcion del despacho (multa anclada a SMLMV/UVT a la fecha
        # DEL HECHO) siempre aplica con este motor -- ver docstring de la clase. El
        # capital que se indexa es el YA CONVERTIDO a pesos (2 SMLMV 2019 =
        # 1,656,232.00, ver test_liquida_multa_pre_2020_convirtiendo_smlmv_a_pesos),
        # desde fecha_origen (exigibilidad) hasta la fecha de corte (pago efectivo).

        fecha_origen = date(2019, 6, 1)
        fecha_corte = date(2020, 6, 1)
        obligacion = _obligacion_sancionatoria(fecha_origen=fecha_origen)
        obligacion.aplica_indexacion_ipc = True

        resultado = SancionatorioStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
        )

        capital_convertido = Decimal("1656232.00")
        monto_esperado = IPCIndexation.calculate(
            capital=capital_convertido,
            initial_index=get_ipc_interpolado_for_date(fecha_origen),
            final_index=get_ipc_interpolado_for_date(fecha_corte),
        )
        eventos_indexacion = [
            item for item in resultado.items if item.balance.event_type == "INDEXATION"
        ]
        assert len(eventos_indexacion) == 1
        assert monto_esperado > Decimal("0.00")
        assert eventos_indexacion[0].indexation_amount == monto_esperado
        assert resultado.final_balance().indexation == monto_esperado
        assert resultado.final_balance().principal == capital_convertido

    def test_sancionatorio_genera_evento_de_costas_si_esta_configurado(self):
        # cantidad_smlmv_uvt=1000 con el fecha_origen por defecto del fixture
        # (2019-06-01, pre-2020 -> usa SMLMV, no UVT): monto_pesos = 1000 *
        # 828116.00 = 828.116.000,00 -- muy por encima de 150 SMLMV(2019) =
        # 124.217.400,00, cae en el tier "mayor cuantia" (sin techo), que siempre
        # usa el porcentaje minimo del rango (3%) sin necesidad de interpolar.
        # costas = 828.116.000 * 3% = 24.843.480,00, pero el tope de 20 SMLMV(2019)
        # = 16.562.320,00 es menor -> se aplica el tope. Este caso ademas ejercita
        # el tope de la Task 4 con un ejemplo end-to-end real.
        obligacion = _obligacion_sancionatoria(cantidad_smlmv_uvt=_Decimal("1000"))
        obligacion.costas_tipo_proceso = "declarativo_general"
        obligacion.costas_instancia = "primera"

        resultado = SancionatorioStrategy().liquidar(
            [obligacion], [], fecha_corte=obligacion.fecha_origen
        )
        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "COSTAS_PROCESALES" in tipos_evento
        # Sprint 79: costas fuera de principal (nunca generan interes).
        assert resultado.final_balance().principal == _Decimal("828116000.00")
        assert resultado.final_balance().costas == _Decimal("16562320.00")
        assert resultado.final_balance().total() == _Decimal(
            "844678320.00"
        )  # 828.116.000 + 16.562.320

    def test_dos_obligaciones_tasas_distintas_fechas_solapadas_liquidan_con_su_propia_tasa(self):
        fecha_corte = date(2019, 6, 11)
        obligacion_a = _obligacion_sancionatoria(tasa_efectiva_anual=Decimal("12.00"))
        obligacion_a.id = 121
        obligacion_b = _obligacion_sancionatoria(tasa_efectiva_anual=Decimal("24.00"))
        obligacion_b.id = 122

        resultado_combinado = SancionatorioStrategy().liquidar(
            obligaciones=[obligacion_a, obligacion_b], abonos=[], fecha_corte=fecha_corte
        )
        resultado_solo_a = SancionatorioStrategy().liquidar(
            obligaciones=[obligacion_a], abonos=[], fecha_corte=fecha_corte
        )
        resultado_solo_b = SancionatorioStrategy().liquidar(
            obligaciones=[obligacion_b], abonos=[], fecha_corte=fecha_corte
        )

        interes_esperado = (
            resultado_solo_a.final_balance().interest + resultado_solo_b.final_balance().interest
        )
        assert resultado_combinado.final_balance().interest == interes_esperado
        assert (
            resultado_combinado.final_balance().interest
            != Decimal("2") * resultado_solo_a.final_balance().interest
        )


def test_sancionatorio_marca_obligacion_prescrita_sin_cambiar_el_total():
    obligacion = _obligacion_sancionatoria(fecha_origen=date(2015, 6, 1))
    fecha_corte = date(2026, 6, 1)

    referencia = SancionatorioStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )
    assert all(not item.prescrita for item in referencia.items)

    _sembrar_prescripcion_ejecutiva()
    marcado = SancionatorioStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )

    assert any(item.prescrita for item in marcado.items)
    assert marcado.final_balance() == referencia.final_balance()


def test_sprint76_sancionatorio_no_cambia_de_formula():
    from app.engine.interest.rate_conversion import EffectiveRateConverter

    obligacion = _obligacion_sancionatoria()
    provider = SancionatorioStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2026, 6, 1)
    )
    assert provider.get_rate(obligacion.fecha_origen) == EffectiveRateConverter.annual_to_daily(
        obligacion.tasa_efectiva_anual
    )
