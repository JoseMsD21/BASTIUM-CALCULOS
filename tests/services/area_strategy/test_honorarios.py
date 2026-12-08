"""Pruebas: honorarios.

Partido de `tests/services/test_area_strategy.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from decimal import Decimal

import pytest

from app.core.exceptions import CuotaLitisExcedeTopeError
from app.engine.liquidation.engine import LiquidationCore
from app.services.area_strategy import (
    HonorariosStrategy,
)
from database.models import (
    TipoObligacion,
)
from tests.services.area_strategy.ayudas import (
    _TASA_LINEAL_6,
    _obligacion_honorarios,
    _sembrar_prescripcion_ejecutiva,
)


def test_capital_concepts_incluye_los_codigos_sancionatorio_y_honorarios():
    core = LiquidationCore()
    assert "MULTA_SANCIONATORIA" in core._capital_concepts
    assert "HONORARIOS_PROFESIONALES" in core._capital_concepts
    # Sprint 79: COSTAS_PROCESALES salio de _capital_concepts (componente propio).
    assert "COSTAS_PROCESALES" not in core._capital_concepts


def test_honorarios_liquidar_reutiliza_honorarios_total_pct_entre_obligaciones_con_la_misma_fecha(
    monkeypatch,
):
    from app.services import parametro_service

    llamadas = []
    original = parametro_service._resolver_fila

    def _contando(clave, fecha):
        llamadas.append((clave, fecha))
        return original(clave, fecha)

    monkeypatch.setattr(parametro_service, "_resolver_fila", _contando)

    obligaciones = [
        _obligacion_honorarios(fecha_origen=date(2026, 1, 1)),
        _obligacion_honorarios(fecha_origen=date(2026, 1, 1)),
        _obligacion_honorarios(fecha_origen=date(2026, 1, 1)),
    ]
    for indice, obligacion in enumerate(obligaciones, start=1):
        obligacion.id = indice

    HonorariosStrategy().liquidar(
        obligaciones=obligaciones, abonos=[], fecha_corte=date(2026, 1, 1)
    )

    llamadas_honorarios = [llamada for llamada in llamadas if llamada[0] == "HONORARIOS_TOTAL_PCT"]
    assert len(llamadas_honorarios) == 1


class TestHonorariosStrategy:
    def test_liquida_honorarios_dentro_del_tope_total(self):
        # cuota litis = 10M * 20% = 2M. total = 1M + 2M = 3M (30% <= 50% tope total, OK).
        obligacion = _obligacion_honorarios()

        resultado = HonorariosStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
        )

        assert resultado.final_balance().principal == Decimal("3000000.00")

    def test_cuota_litis_sola_por_encima_de_30_por_ciento_no_lanza_error_si_el_total_no_excede_50(
        self,
    ):
        # Respuesta del despacho (docs/despacho/Preguntas-Para-Abogado-Respondidas.md, Sprint 4):
        # no se
        # aplican dos topes en cascada -- el unico tope legal es el 50% acumulado. cuota litis =
        # 10M * 35% = 3.5M (35% individual, por encima de lo que antes era un tope
        # propio de 30%), pero honorarios_fijos=0 asi que el total (3.5M) sigue por
        # debajo del 50% (5M) -> ya no debe fallar.
        obligacion = _obligacion_honorarios(
            honorarios_fijos_pactados=Decimal("0.00"), cuota_litis_pactada_pct=Decimal("35.00")
        )

        resultado = HonorariosStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
        )

        assert resultado.final_balance().principal == Decimal("3500000.00")

    def test_suma_total_excede_50_por_ciento_lanza_error_citando_ley_1123_de_2007(self):
        # cuota litis = 10M * 45% = 4.5M. total = 1M + 4.5M = 5.5M > 5M (50% de 10M).
        obligacion = _obligacion_honorarios(
            honorarios_fijos_pactados=Decimal("1000000.00"),
            cuota_litis_pactada_pct=Decimal("45.00"),
        )

        with pytest.raises(CuotaLitisExcedeTopeError, match=r"Ley 1123/2007.*\$.*\u00a0%"):
            HonorariosStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
            )

    def test_genera_evento_de_costas_si_costas_pct_manual_esta_seteado(self):
        # honorarios = 1M + (10M*10%=1M) = 2M. costas = 10M * 5% = 500000.
        obligacion = _obligacion_honorarios(
            cuota_litis_pactada_pct=Decimal("10.00"), costas_pct_manual=Decimal("5.00")
        )

        resultado = HonorariosStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
        )

        # Sprint 79: costas (500000) en su propio componente, no en principal.
        assert resultado.final_balance().principal == Decimal("2000000.00")
        assert resultado.final_balance().costas == Decimal("500000.00")
        assert resultado.final_balance().total() == Decimal("2500000.00")

    def test_sin_costas_pct_manual_no_genera_evento_de_costas(self):
        obligacion = _obligacion_honorarios(cuota_litis_pactada_pct=Decimal("10.00"))

        resultado = HonorariosStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
        )

        # honorarios = 1M + (10M*10%=1M) = 2M, sin costas.
        assert resultado.final_balance().principal == Decimal("2000000.00")

    @pytest.mark.parametrize(
        "campo", ["honorarios_fijos_pactados", "cuota_litis_pactada_pct", "beneficio_obtenido"]
    )
    def test_falta_un_campo_obligatorio_lanza_value_error(self, campo):
        obligacion = _obligacion_honorarios()
        setattr(obligacion, campo, None)

        with pytest.raises(ValueError):
            HonorariosStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
            )

    def test_obligacion_recurrente_lanza_value_error(self):
        obligacion = _obligacion_honorarios()
        obligacion.tipo = TipoObligacion.RECURRENTE

        with pytest.raises(ValueError):
            HonorariosStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
            )

    def test_soporta_indexacion_ipc_es_true(self):
        # Sprint 43: HonorariosStrategy ahora SI soporta IPC, habilitado por
        # defecto (incondicional, compatible con el interes civil).
        assert HonorariosStrategy().soporta_indexacion_ipc is True

    def test_sin_indexacion_ipc_usa_la_tasa_pactada_sin_indexar(self):
        # Regresion: sin el checkbox marcado, comportamiento identico a antes del
        # Sprint 43 (tasa pactada, capital nominal, sin evento INDEXATION).
        obligacion = _obligacion_honorarios(
            honorarios_fijos_pactados=Decimal("1000000.00"),
            cuota_litis_pactada_pct=Decimal("0.00"),
            fecha_origen=date(2024, 7, 1),
            tasa_efectiva_anual=Decimal("12.00"),
        )

        resultado = HonorariosStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 12, 31)
        )

        assert resultado.final_balance().indexation == Decimal("0.00")
        assert all(item.balance.event_type != "INDEXATION" for item in resultado.items)

    def test_aplica_indexacion_ipc_sigue_la_formula_exacta_del_despacho(self):
        # Sprint 43, formula EXACTA:
        #   Capital_Honorarios x (IPC_Final / IPC_Inicial)
        #     + Interés_Civil_6%_Anual(Capital_Actualizado)
        # honorarios_fijos_pactados=1,000,000 + cuota_litis 0% = total_honorarios
        # 1,000,000. Reutiliza tal cual AreaStrategy._evento_indexacion_ipc (anual) --
        # Honorarios no cambio en el Sprint 80 (solo CivilFamiliaStrategy tiene su
        # propia implementacion mensual desde entonces, ver el comentario del test
        # del modo (b) de Comercial mas arriba en este archivo -- clase
        # TestComercialStrategy, metodo test_modo_ipc_con_pacto_expreso... -- para
        # el detalle completo de por que ya no se compara en vivo contra
        # CivilFamiliaStrategy para este rango de fechas). Los valores de abajo
        # (77,633.53 / mismo interes que la version pre-Sprint-80 de
        # test_civil_familia_suma_unica_activa_interes_es_mayor_que_legado) siguen
        # siendo la referencia correcta porque el modo Suma Unica + tasa civil
        # plana de Honorarios no cambio.
        # tasa_efectiva_anual=99.00 (deliberadamente distinta del 6% civil) prueba que la
        # formula usa la tasa civil FIJA, no la tasa pactada de esta obligacion.
        obligacion = _obligacion_honorarios(
            honorarios_fijos_pactados=Decimal("1000000.00"),
            cuota_litis_pactada_pct=Decimal("0.00"),
            fecha_origen=date(2024, 7, 1),
            tasa_efectiva_anual=Decimal("99.00"),
        )
        obligacion.aplica_indexacion_ipc = True

        resultado = HonorariosStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 12, 31)
        )

        assert resultado.final_balance().principal == Decimal("1000000.00")
        assert resultado.final_balance().indexation == Decimal("77633.53")
        # Sprint 76: interes civil 6 % lineal (tasa / 365) sobre Va = 1.077.633,53:
        # 1.077.633,53 x 0,000164383562 = 177,15/dia x 548 dias = 97.078,20
        # (antes, efectiva compuesta: 172,05 x 548 = 94.283,40).
        # Sprint 131 (bloque B): un solo redondeo por tramo; antes 97078.20.
        assert resultado.final_balance().interest == Decimal("97075.59")

    def test_dos_obligaciones_tasas_distintas_fechas_solapadas_liquidan_con_su_propia_tasa(self):
        fecha_corte = date(2026, 1, 11)
        obligacion_a = _obligacion_honorarios(
            cuota_litis_pactada_pct=Decimal("10.00"), tasa_efectiva_anual=Decimal("12.00")
        )
        obligacion_a.id = 131
        obligacion_b = _obligacion_honorarios(
            cuota_litis_pactada_pct=Decimal("10.00"), tasa_efectiva_anual=Decimal("24.00")
        )
        obligacion_b.id = 132

        resultado_combinado = HonorariosStrategy().liquidar(
            obligaciones=[obligacion_a, obligacion_b], abonos=[], fecha_corte=fecha_corte
        )
        resultado_solo_a = HonorariosStrategy().liquidar(
            obligaciones=[obligacion_a], abonos=[], fecha_corte=fecha_corte
        )
        resultado_solo_b = HonorariosStrategy().liquidar(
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


def test_honorarios_marca_obligacion_prescrita_sin_cambiar_el_total():
    obligacion = _obligacion_honorarios(fecha_origen=date(2015, 1, 1))
    fecha_corte = date(2026, 1, 1)

    referencia = HonorariosStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )
    assert all(not item.prescrita for item in referencia.items)

    _sembrar_prescripcion_ejecutiva()
    marcado = HonorariosStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )

    assert any(item.prescrita for item in marcado.items)
    assert marcado.final_balance() == referencia.final_balance()


def test_sprint76_honorarios_tasa_pactada_usa_formula_lineal():
    obligacion = _obligacion_honorarios(tasa_efectiva_anual=Decimal("6.00"))
    provider = HonorariosStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2026, 2, 1)
    )
    assert provider.get_rate(date(2026, 1, 15)).value == _TASA_LINEAL_6


def test_sprint76_honorarios_10_millones_capital_30_dias_lineal():
    # Capital = 1.000.000 fijos + 20 % de 10.000.000 = 3.000.000.
    # 3.000.000 x 0,000164383562 = 493,150686 -> 493,15/dia x 30 = 14.794,50.
    obligacion = _obligacion_honorarios(tasa_efectiva_anual=Decimal("6.00"))
    resultado = HonorariosStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 31)
    )
    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 14794.50.
    assert resultado.final_balance().interest == Decimal("14794.52")


def test_sprint76_honorarios_con_ipc_usa_civil_lineal():
    obligacion = _obligacion_honorarios()
    obligacion.aplica_indexacion_ipc = True
    provider = HonorariosStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2026, 2, 1)
    )
    assert provider.get_rate(date(2026, 1, 15)).value == _TASA_LINEAL_6


@pytest.mark.parametrize("suma_unica", [False, True])
def test_sprint79_honorarios_costas_no_generan_interes_con_o_sin_suma_unica(suma_unica):
    # Honorarios = 1M + 10M*10% = 2M; costas = 10M*5% = 500.000,00.
    def _obligacion(costas_pct):
        obligacion = _obligacion_honorarios(
            cuota_litis_pactada_pct=Decimal("10.00"),
            costas_pct_manual=costas_pct,
            tasa_efectiva_anual=Decimal("12.00"),
            fecha_origen=date(2025, 1, 1),
        )
        obligacion.aplica_indexacion_ipc = suma_unica
        return obligacion

    fecha_corte = date(2025, 7, 1)
    sin = HonorariosStrategy().liquidar([_obligacion(None)], [], fecha_corte=fecha_corte)
    con = HonorariosStrategy().liquidar(
        [_obligacion(Decimal("5.00"))], [], fecha_corte=fecha_corte
    )

    assert sin.final_balance().interest > Decimal("0.00")
    assert con.final_balance().interest == sin.final_balance().interest
    assert con.final_balance().costas == Decimal("500000.00")
    assert con.final_balance().total() - sin.final_balance().total() == Decimal("500000.00")
