"""Pruebas: tributario.

Partido de `tests/services/test_area_strategy.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from decimal import Decimal

import pytest

from app.services.area_strategy import (
    TributarioStrategy,
)
from database.models import (
    Abono,
    TipoObligacion,
)
from tests.services.area_strategy.ayudas import (
    _obligacion_tributaria,
    _sembrar_prescripcion_ejecutiva,
)


class TestTributarioStrategy:
    def test_impuesto_a_cargo_sin_sanciones_ni_abonos_liquida_el_valor(self):
        obligacion = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO", valor=Decimal("10000000.00")
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2024, 3, 1)
        )

        assert resultado.final_balance().principal == Decimal("10000000.00")

    def test_sancion_extemporaneidad_liquida_el_monto_calculado(self):
        obligacion = _obligacion_tributaria(
            categoria="SANCION_EXTEMPORANEIDAD",
            base_sancion_tributaria=Decimal("10000000.00"),
            meses_extemporaneidad=2,
            fecha_origen=date(2024, 3, 1),
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2024, 3, 1)
        )

        # 5% x 2 meses = 10% de 10,000,000 = 1,000,000 (por encima del piso de 10 UVT).
        assert resultado.final_balance().indexation == Decimal("1000000.00")

    def test_falta_categoria_no_reconocida_lanza_value_error(self):
        obligacion = _obligacion_tributaria(categoria="CATEGORIA_INEXISTENTE")

        with pytest.raises(ValueError):
            TributarioStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2024, 3, 1)
            )

    def test_falta_base_sancion_en_extemporaneidad_lanza_value_error(self):
        obligacion = _obligacion_tributaria(
            categoria="SANCION_EXTEMPORANEIDAD",
            base_sancion_tributaria=None,
            meses_extemporaneidad=2,
        )

        with pytest.raises(ValueError):
            TributarioStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2024, 3, 1)
            )

    def test_obligacion_recurrente_lanza_value_error(self):
        obligacion = _obligacion_tributaria(categoria="IMPUESTO_A_CARGO", valor=Decimal("100.00"))
        obligacion.tipo = TipoObligacion.RECURRENTE

        with pytest.raises(ValueError):
            TributarioStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2024, 3, 1)
            )

    def test_orden_de_imputacion_sanciones_intereses_impuesto(self):
        # Desde el Sprint 15 (correccion del Art. 867-1 E.T., 2026-08-01), TributarioStrategy
        # liquida cada obligacion en su propio LiquidationCore aislado (mismo patron que
        # Comercial/CivilFamilia desde el Sprint 21, ver _liquidar_por_obligacion) -- es la
        # unica forma de darle 0% de interes a una sancion con mora > 3 anios mientras el
        # impuesto sigue acumulando el interes E.T. 635. Efecto secundario aceptado y
        # documentado (docs/plan/Pendientes.md, Sprint 15): un abono ya no se imputa
        # automaticamente
        # contra el saldo combinado del expediente (sanciones primero, impuesto despues) --
        # cada abono debe indicar explicitamente, via `obligacion_id`, cual obligacion paga,
        # igual que en las demas areas desde el Sprint 21. Dentro de CADA obligacion, desde
        # el Sprint 84 (seguimiento) el abono se imputa proporcionalmente (Art. 804 E.T.);
        # aqui no cambia nada porque cada obligacion tiene un solo concepto con saldo
        # (mismo dia, sin intereses) -- los valores esperados son los mismos de antes.
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("1000000.00"),
            fecha_origen=date(2024, 3, 1),
        )
        impuesto.id = 1
        sancion = _obligacion_tributaria(
            categoria="SANCION_EXTEMPORANEIDAD",
            base_sancion_tributaria=Decimal("1000000.00"),
            meses_extemporaneidad=1,
            fecha_origen=date(2024, 3, 1),
        )
        sancion.id = 2
        # Sancion efectiva: 5% x 1 mes = 50,000, muy por debajo del piso de 10 UVT 2024
        # (470,650.00) -> queda en 470,650.00. El abono a la sancion la paga por completo
        # y sobra 29,350 (que en la liquidacion aislada de esa obligacion no tiene a donde
        # ir, ya que no hay otro bucket dentro de la misma obligacion).
        abono_sancion = Abono(
            id=1,
            obligacion_id=2,
            fecha=date(2024, 3, 1),
            monto=Decimal("500000.00"),
            referencia="Abono a la sancion",
        )
        abono_impuesto = Abono(
            id=2,
            obligacion_id=1,
            fecha=date(2024, 3, 1),
            monto=Decimal("200000.00"),
            referencia="Abono al impuesto",
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[impuesto, sancion],
            abonos=[abono_sancion, abono_impuesto],
            fecha_corte=date(2024, 3, 1),
        )

        saldo = resultado.final_balance()
        # Sin intereses (mismo dia, cero dias transcurridos): impuesto 1,000,000 - 200,000 =
        # 800,000 (bucket 'principal'); sancion 470,650 - 470,650 = 0 (pagada de sobra, el
        # exceso de 29,350 no reduce el impuesto porque ya no comparten balance).
        assert saldo.indexation == Decimal("0.00")
        assert saldo.interest == Decimal("0.00")
        assert saldo.principal == Decimal("800000.00")

    def test_renta_liquida_no_genera_evento_y_queda_en_resultado_renta_liquida(self):
        obligacion = _obligacion_tributaria(
            categoria="RENTA_LIQUIDA",
            ingresos_brutos=Decimal("100000000.00"),
            devoluciones_rebajas_descuentos=Decimal("0.00"),
            costos=Decimal("40000000.00"),
            deducciones=Decimal("20000000.00"),
            rentas_exentas=Decimal("5000000.00"),
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2024, 3, 1)
        )

        assert resultado.is_empty()
        assert resultado.renta_liquida is not None
        assert resultado.renta_liquida.renta_liquida_gravable == Decimal("35000000.00")
        assert resultado.final_balance().total() == Decimal("0.00")

    def test_impuesto_con_mora_mayor_a_3_anios_indexa_y_topa_al_interes_de_usura_plena(self):
        # Caso real del despacho (docs/despacho/Preguntas-Para-Abogado-Respondidas.md, Sprint 15):
        # impuesto de $100.000.000 vencido el 2018-05-10, liquidado el 2023-05-10 (5 anios
        # de mora).
        # Sprint 84 (respuesta del despacho, 22/08/2026): el interes E.T. 635 y el techo de
        # usura plena ahora usan division lineal 365/366 (no la formula compuesta anterior)
        # -- el interes E.T. 635 (140.031.700,20) mas la indexacion IPC sin topar
        # (32.814.627,80) superarian el techo de usura plena (150.031.700,86) -- la
        # indexacion debe recortarse a 10.000.000,66 (verificado independientemente en
        # tests/engine/tax/test_actualizacion_867_1.py, mismo caso).
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("100000000.00"),
            fecha_origen=date(2018, 5, 10),
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[impuesto], abonos=[], fecha_corte=date(2023, 5, 10)
        )

        saldo = resultado.final_balance()
        assert saldo.principal == Decimal("100000000.00")
        # Sprint 131 (bloque B): un solo redondeo por tramo; antes 140031700.20.
        assert saldo.interest == Decimal("140031700.13")
        assert saldo.indexation == Decimal("10000000.66")
        assert saldo.interest + saldo.indexation == Decimal(
            # Sprint 131 (bloque B): un solo redondeo por tramo; antes 150031700.86.
            "150031700.79"
        )  # == techo de usura plena
        # Sprint 43: el recorte anterior ya existia desde el Sprint 15 -- lo nuevo es la
        # alerta no bloqueante que pide el despacho cuando el techo realmente recorta.
        assert len(resultado.alertas) == 1
        assert "Techo de usura alcanzado" in resultado.alertas[0]

    def test_impuesto_protegido_por_uvr_bloquea_indexacion_867_1_con_error(self):
        # Sprint 43, prohibicion de doble cobro: mismo caso de mora > 3 anios de arriba,
        # pero la obligacion ya trae su propia proteccion inflacionaria (ej. UVR) -- no se
        # puede aplicar ADEMAS la indexacion IPC del Art. 867-1 sobre el mismo capital.
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("100000000.00"),
            fecha_origen=date(2018, 5, 10),
        )
        impuesto.protegida_inflacion_uvr = True

        with pytest.raises(ValueError, match="protección inflacionaria"):
            TributarioStrategy().liquidar(
                obligaciones=[impuesto], abonos=[], fecha_corte=date(2023, 5, 10)
            )

    def test_impuesto_protegido_por_uvr_sin_mora_larga_liquida_normal(self):
        # protegida_inflacion_uvr no bloquea nada si el Art. 867-1 nunca se dispara
        # (mora <= 3 anios) -- no hay indexacion IPC con la que colisionar.
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("100000000.00"),
            fecha_origen=date(2020, 5, 10),
        )
        impuesto.protegida_inflacion_uvr = True

        resultado = TributarioStrategy().liquidar(
            obligaciones=[impuesto], abonos=[], fecha_corte=date(2023, 5, 10)
        )

        assert resultado.final_balance().principal == Decimal("100000000.00")
        assert resultado.alertas == []

    def test_impuesto_con_mora_de_3_anios_o_menos_no_indexa(self):
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("100000000.00"),
            fecha_origen=date(2020, 5, 10),
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[impuesto],
            abonos=[],
            fecha_corte=date(2023, 5, 10),  # exactamente 3 anios
        )

        assert resultado.final_balance().indexation == Decimal("0.00")

    def test_sancion_con_mora_mayor_a_3_anios_no_acumula_interes_solo_indexacion(self):
        # Respuesta del despacho (Sprint 15): "para el pago extemporaneo de sanciones, no
        # se liquida interes de mora, sino que se aplica exclusivamente la actualizacion
        # inflacionaria".
        sancion = _obligacion_tributaria(
            categoria="SANCION_EXTEMPORANEIDAD",
            base_sancion_tributaria=Decimal("10000000.00"),
            meses_extemporaneidad=2,
            fecha_origen=date(2018, 5, 10),
        )
        # Sancion efectiva: 5% x 2 meses = 10% de 10.000.000 = 1.000.000.

        resultado = TributarioStrategy().liquidar(
            obligaciones=[sancion], abonos=[], fecha_corte=date(2023, 5, 10)
        )

        saldo = resultado.final_balance()
        # Las sanciones caen en el bucket 'indexation', nunca 'principal' -- estructuralmente
        # nunca acumulan interes por si solas (ver nota del siguiente test). El efecto
        # verificable de la correccion es que la indexacion queda por encima del monto
        # nominal de la sancion (1.000.000), por el 867-1 adicional.
        assert saldo.interest == Decimal("0.00")
        assert saldo.indexation > Decimal("1000000.00")

    def test_sancion_con_mora_de_3_anios_o_menos_no_agrega_indexacion(self):
        # Nota: las sanciones caen en el bucket 'indexation' (no 'principal'), asi que
        # nunca acumulan interes por si solas (LiquidationCore._accrue_time_passage solo
        # acumula interes sobre 'principal', salvo Suma Unica -- comportamiento estructural
        # del motor, no algo que este sprint cambie). El unico efecto verificable de la
        # correccion del Art. 867-1 sobre una sancion es si se agrega o no el evento de
        # indexacion adicional.
        sancion = _obligacion_tributaria(
            categoria="SANCION_EXTEMPORANEIDAD",
            base_sancion_tributaria=Decimal("10000000.00"),
            meses_extemporaneidad=2,
            fecha_origen=date(2020, 5, 10),
        )
        # Sancion efectiva: 5% x 2 meses = 10% de 10.000.000 = 1.000.000.

        resultado = TributarioStrategy().liquidar(
            obligaciones=[sancion],
            abonos=[],
            fecha_corte=date(2023, 5, 10),  # exactamente 3 anios
        )

        saldo = resultado.final_balance()
        assert saldo.interest == Decimal("0.00")
        assert saldo.indexation == Decimal("1000000.00")  # sin el 867-1 adicional

    def test_dos_obligaciones_renta_liquida_en_el_mismo_expediente_lanza_value_error(self):
        renta_1 = _obligacion_tributaria(
            categoria="RENTA_LIQUIDA",
            ingresos_brutos=Decimal("1.00"),
            devoluciones_rebajas_descuentos=Decimal("0.00"),
            costos=Decimal("0.00"),
            deducciones=Decimal("0.00"),
            rentas_exentas=Decimal("0.00"),
        )
        renta_2 = _obligacion_tributaria(
            categoria="RENTA_LIQUIDA",
            ingresos_brutos=Decimal("2.00"),
            devoluciones_rebajas_descuentos=Decimal("0.00"),
            costos=Decimal("0.00"),
            deducciones=Decimal("0.00"),
            rentas_exentas=Decimal("0.00"),
        )

        with pytest.raises(ValueError):
            TributarioStrategy().liquidar(
                obligaciones=[renta_1, renta_2], abonos=[], fecha_corte=date(2024, 3, 1)
            )

    def test_soporta_indexacion_ipc_es_true(self):
        # Sprint 43: TributarioStrategy ahora SI soporta IPC -- ligada al Art.
        # 867-1 E.T. (automatica por el trigger de mora, sin checkbox propio).
        assert TributarioStrategy().soporta_indexacion_ipc is True

    def test_impuesto_con_corte_posterior_a_la_tabla_de_usura_causa_hasta_el_ultimo_dia(
        self,
    ):
        # Sprint 110 (respuesta del despacho, 26/08/2026: "NUNCA extrapolar"):
        # antes, cualquier IMPUESTO_A_CARGO con fecha_corte > 2026-07-31
        # lanzaba ValueError en _construir_rate_provider_obligacion. Ahora el
        # interes E.T. 635 corre solo hasta el 2026-07-31: julio completo
        # (31 dias) a 26.79% lineal /365 = 733.97 por dia -> 22.753,07; del 1
        # de agosto al 15 de septiembre, $0 y alerta "Pendiente de
        # Certificación Oficial".
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("1000000.00"),
            fecha_origen=date(2026, 6, 30),
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[impuesto], abonos=[], fecha_corte=date(2026, 9, 15)
        )

        assert resultado.final_balance().principal == Decimal("1000000.00")
        # Sprint 131 (bloque B): un solo redondeo por tramo; antes 22753.07.
        assert resultado.final_balance().interest == Decimal("22753.15")
        alertas_pendientes = [
            alerta
            for alerta in resultado.alertas
            if "Pendiente de Certificación Oficial" in alerta
        ]
        assert len(alertas_pendientes) == 1
        assert "31/07/2026" in alertas_pendientes[0]
        assert "Impuesto de renta 2024" in alertas_pendientes[0]
        assert "E.T." in alertas_pendientes[0]

    def test_impuesto_con_corte_dentro_de_la_tabla_no_agrega_alerta_de_certificacion(self):
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("1000000.00"),
            fecha_origen=date(2026, 6, 30),
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[impuesto], abonos=[], fecha_corte=date(2026, 7, 31)
        )

        # Sprint 131 (bloque B): un solo redondeo por tramo; antes 22753.07.
        assert resultado.final_balance().interest == Decimal("22753.15")
        assert not any(
            "Pendiente de Certificación Oficial" in alerta for alerta in resultado.alertas
        )

    def test_impuesto_con_mora_mayor_a_3_anios_y_corte_posterior_a_la_tabla_no_lanza(self):
        # Sprint 110: mismo escenario que reproducia el hallazgo 3 (mora > 3
        # años, Art. 867-1) mas el hallazgo nuevo del cierre parcial (interes
        # base E.T. 635). Ni el interes ni la actualizacion 867-1 del rubro
        # Impuesto (topada por la usura plena) pueden calcularse mas alla del
        # ultimo dia certificado: ambos quedan iguales a los de un corte el
        # 2026-07-31, sin omitir el rubro (en el cierre parcial quedaba en $0,00).
        def _impuesto():
            return _obligacion_tributaria(
                categoria="IMPUESTO_A_CARGO",
                valor=Decimal("100000000.00"),
                fecha_origen=date(2018, 5, 10),
            )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[_impuesto()], abonos=[], fecha_corte=date(2026, 8, 25)
        )
        resultado_al_ultimo_dia_certificado = TributarioStrategy().liquidar(
            obligaciones=[_impuesto()], abonos=[], fecha_corte=date(2026, 7, 31)
        )

        assert resultado.final_balance().interest == (
            resultado_al_ultimo_dia_certificado.final_balance().interest
        )
        assert resultado.final_balance().indexation == (
            resultado_al_ultimo_dia_certificado.final_balance().indexation
        )
        assert resultado.final_balance().indexation > Decimal("0.00")
        assert not any("no se pudo calcular" in alerta for alerta in resultado.alertas)
        alertas_pendientes = [
            alerta
            for alerta in resultado.alertas
            if "Pendiente de Certificación Oficial" in alerta
        ]
        assert len(alertas_pendientes) == 1
        assert "Art. 867-1" in alertas_pendientes[0]

    def test_sancion_con_mora_corta_y_corte_posterior_a_la_tabla_alerta_pendiente(self):
        # Sancion con mora <= 3 años: sigue causando interes E.T. 635, asi que
        # tambien queda suspendido despues del 2026-07-31.
        sancion = _obligacion_tributaria(
            categoria="SANCION_ERROR_ARITMETICO",
            base_sancion_tributaria=Decimal("10000000.00"),
            fecha_origen=date(2026, 6, 30),
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[sancion], abonos=[], fecha_corte=date(2026, 9, 15)
        )

        assert any("Pendiente de Certificación Oficial" in alerta for alerta in resultado.alertas)

    def test_sancion_con_mora_mayor_a_3_anios_no_alerta_certificacion_de_usura(self):
        # Sancion con mora > 3 años: sin interes moratorio (solo IPC, Art.
        # 867-1), no depende de la tabla de usura -- no hay nada suspendido.
        sancion = _obligacion_tributaria(
            categoria="SANCION_ERROR_ARITMETICO",
            base_sancion_tributaria=Decimal("10000000.00"),
            fecha_origen=date(2018, 5, 10),
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[sancion], abonos=[], fecha_corte=date(2026, 9, 15)
        )

        assert not any(
            "Pendiente de Certificación Oficial" in alerta for alerta in resultado.alertas
        )

    # --- Sprint 84 (seguimiento): imputacion proporcional Art. 804 E.T. ---

    def test_abono_parcial_se_imputa_proporcionalmente_entre_impuesto_e_intereses(self):
        # Calculo a mano. Marzo 2024: usura 33,30% - 2 puntos = 31,30% anual;
        # 2024 es bisiesto -> tasa diaria lineal = 0,3130 / 366 = 0,000855191257.
        # Interes diario sobre 10.000.000 = 8.551,91 (redondeo diario).
        # Mora del 2024-03-02 al 2024-03-11 = 10 dias -> intereses = 85.519,10.
        # Deuda total al dia del abono = 10.000.000 + 85.519,10 = 10.085.519,10.
        # Abono 1.000.000 (Art. 804: proporcional, NO intereses primero):
        #   a intereses = 1.000.000 x 85.519,10 / 10.085.519,10 = 8.479,39
        #   a impuesto  = 1.000.000 - 8.479,39                  = 991.520,61
        # Saldo: impuesto 9.008.479,39; intereses 77.039,71.
        # (Con la regla civil el saldo seria impuesto 9.085.519,10 e intereses 0.)
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("10000000.00"),
            fecha_origen=date(2024, 3, 1),
        )
        abono = Abono(
            id=1,
            obligacion_id=impuesto.id,
            fecha=date(2024, 3, 11),
            monto=Decimal("1000000.00"),
            referencia="Abono parcial",
        )

        resultado = TributarioStrategy().liquidar(
            obligaciones=[impuesto], abonos=[abono], fecha_corte=date(2024, 3, 11)
        )

        saldo = resultado.final_balance()
        # Sprint 131 (bloque B): un solo redondeo por tramo; antes 9008479.39.
        assert saldo.principal == Decimal("9008479.40")
        # Sprint 131 (bloque B): un solo redondeo por tramo; antes 77039.71.
        assert saldo.interest == Decimal("77039.73")
        assert saldo.indexation == Decimal("0.00")
        fila_abono = next(i for i in resultado.items if i.balance.event_type == "PAYMENT")
        assert fila_abono.payment_amount == Decimal("1000000.00")

    # --- Sprint 84 (seguimiento): tope suspensivo por demanda contenciosa ---

    def test_tope_suspensivo_suspende_el_interes_entre_el_tope_y_la_reanudacion(self):
        # Admision 2022-03-05 -> fecha_tope_24m = 2024-03-05.
        # Ejecutoria (constancia) 2024-03-20 -> reanudacion = 2024-03-21.
        # Dias sin interes: 2024-03-06 a 2024-03-20 = 15 dias, todos en marzo de
        # 2024 (interes diario 8.551,91 sobre 10.000.000, ver test anterior).
        # Diferencia esperada frente a la misma obligacion sin demanda:
        #   15 x 8.551,91 = 128.278,65
        def _impuesto():
            return _obligacion_tributaria(
                categoria="IMPUESTO_A_CARGO",
                valor=Decimal("10000000.00"),
                fecha_origen=date(2022, 2, 1),
            )

        sin_demanda = _impuesto()
        con_demanda = _impuesto()
        con_demanda.fecha_admision_demanda = date(2022, 3, 5)
        con_demanda.fecha_notificacion_sentencia = date(2024, 3, 10)
        con_demanda.fecha_ejecutoria = date(2024, 3, 20)

        resultado_sin = TributarioStrategy().liquidar(
            obligaciones=[sin_demanda], abonos=[], fecha_corte=date(2024, 3, 31)
        )
        resultado_con = TributarioStrategy().liquidar(
            obligaciones=[con_demanda], abonos=[], fecha_corte=date(2024, 3, 31)
        )

        diferencia = (
            resultado_sin.final_balance().interest - resultado_con.final_balance().interest
        )
        # Sprint 131 (bloque B): un solo redondeo por tramo; antes 128278.65.
        assert diferencia == Decimal("128278.69")
        assert resultado_con.final_balance().principal == Decimal("10000000.00")
        assert any(
            "2024-03-06" in alerta and "2024-03-20" in alerta for alerta in resultado_con.alertas
        )

    def test_tope_suspensivo_sin_sentencia_suspende_hasta_la_fecha_de_corte(self):
        # Admision 2022-03-05 -> tope 2024-03-05; sin sentencia notificada: del
        # 2024-03-06 al corte 2024-03-31 (26 dias) no hay interes:
        #   26 x 8.551,91 = 222.349,66 menos que sin demanda.
        def _impuesto():
            return _obligacion_tributaria(
                categoria="IMPUESTO_A_CARGO",
                valor=Decimal("10000000.00"),
                fecha_origen=date(2022, 2, 1),
            )

        con_demanda = _impuesto()
        con_demanda.fecha_admision_demanda = date(2022, 3, 5)

        resultado_sin = TributarioStrategy().liquidar(
            obligaciones=[_impuesto()], abonos=[], fecha_corte=date(2024, 3, 31)
        )
        resultado_con = TributarioStrategy().liquidar(
            obligaciones=[con_demanda], abonos=[], fecha_corte=date(2024, 3, 31)
        )

        diferencia = (
            resultado_sin.final_balance().interest - resultado_con.final_balance().interest
        )
        # Sprint 131 (bloque B): un solo redondeo por tramo; antes 222349.66.
        assert diferencia == Decimal("222349.73")

    def test_ejecutoria_estimada_desde_la_notificacion_se_marca_como_estimada(self):
        # Notificacion 2024-03-01 (viernes): 10 habiles judiciales -> 2024-03-15; +1
        # habil -> ejecutoria estimada 2024-03-18; se reanuda el 2024-03-19.
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("10000000.00"),
            fecha_origen=date(2022, 2, 1),
        )
        impuesto.fecha_admision_demanda = date(2022, 3, 5)
        impuesto.fecha_notificacion_sentencia = date(2024, 3, 1)
        resultado = TributarioStrategy().liquidar(
            obligaciones=[impuesto], abonos=[], fecha_corte=date(2024, 3, 31)
        )
        alerta = next(a for a in resultado.alertas if "634" in a)
        assert "2024-03-06" in alerta and "2024-03-18" in alerta
        assert "ejecutoria estimada" in alerta

    def test_demanda_sin_sentencia_queda_en_suspension_en_curso(self):
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("10000000.00"),
            fecha_origen=date(2022, 2, 1),
        )
        impuesto.fecha_admision_demanda = date(2022, 3, 5)
        resultado = TributarioStrategy().liquidar(
            obligaciones=[impuesto], abonos=[], fecha_corte=date(2024, 3, 31)
        )
        alerta = next(a for a in resultado.alertas if "634" in a)
        assert "suspensión en curso" in alerta
        assert "2024-03-31" in alerta

    def test_ejemplo_del_despacho_suspendidos_del_11_03_al_05_08_de_2026(self):
        impuesto = _obligacion_tributaria(
            categoria="IMPUESTO_A_CARGO",
            valor=Decimal("10000000.00"),
            fecha_origen=date(2023, 1, 10),
        )
        impuesto.fecha_admision_demanda = date(2024, 3, 10)
        impuesto.fecha_ejecutoria = date(2026, 8, 5)
        resultado = TributarioStrategy().liquidar(
            obligaciones=[impuesto], abonos=[], fecha_corte=date(2026, 9, 30)
        )
        alerta = next(a for a in resultado.alertas if "634" in a)
        assert "2026-03-11" in alerta and "2026-08-05" in alerta
        assert "suspensión en curso" not in alerta
        assert "INCLUSIVO_INICIO_Y_FIN" in alerta

    def test_ejecutoria_sin_admision_lanza_value_error(self):
        impuesto = _obligacion_tributaria(valor=Decimal("1000000.00"))
        impuesto.fecha_ejecutoria = date(2024, 3, 10)
        with pytest.raises(ValueError, match="admisi"):
            TributarioStrategy().liquidar(
                obligaciones=[impuesto], abonos=[], fecha_corte=date(2024, 3, 31)
            )

    def test_ejecutoria_anterior_a_la_notificacion_lanza_value_error(self):
        impuesto = _obligacion_tributaria(valor=Decimal("1000000.00"))
        impuesto.fecha_admision_demanda = date(2024, 1, 10)
        impuesto.fecha_notificacion_sentencia = date(2024, 3, 10)
        impuesto.fecha_ejecutoria = date(2024, 3, 1)
        with pytest.raises(ValueError, match="anterior"):
            TributarioStrategy().liquidar(
                obligaciones=[impuesto], abonos=[], fecha_corte=date(2024, 3, 31)
            )

    def test_notificacion_de_sentencia_sin_admision_lanza_value_error(self):
        impuesto = _obligacion_tributaria(valor=Decimal("1000000.00"))
        impuesto.fecha_notificacion_sentencia = date(2024, 3, 10)
        with pytest.raises(ValueError, match="admisi"):
            TributarioStrategy().liquidar(
                obligaciones=[impuesto], abonos=[], fecha_corte=date(2024, 3, 31)
            )

    def test_notificacion_anterior_a_la_admision_lanza_value_error(self):
        impuesto = _obligacion_tributaria(valor=Decimal("1000000.00"))
        impuesto.fecha_admision_demanda = date(2024, 3, 10)
        impuesto.fecha_notificacion_sentencia = date(2024, 3, 1)
        with pytest.raises(ValueError, match="anterior"):
            TributarioStrategy().liquidar(
                obligaciones=[impuesto], abonos=[], fecha_corte=date(2024, 3, 31)
            )


def test_tributario_marca_obligacion_prescrita_sin_cambiar_el_total():
    obligacion = _obligacion_tributaria(
        categoria="IMPUESTO_A_CARGO", valor=Decimal("10000000.00"), fecha_origen=date(2015, 1, 1)
    )
    fecha_corte = date(2026, 1, 1)

    referencia = TributarioStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )
    assert all(not item.prescrita for item in referencia.items)

    _sembrar_prescripcion_ejecutiva()
    marcado = TributarioStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )

    assert any(item.prescrita for item in marcado.items)
    assert marcado.final_balance() == referencia.final_balance()
