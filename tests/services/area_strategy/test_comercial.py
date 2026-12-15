"""Pruebas: comercial.

Partido de `tests/services/test_area_strategy.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from decimal import Decimal

import pytest

import database.session as session_module
from app.services.area_strategy import (
    CivilFamiliaStrategy,
    ComercialStrategy,
)
from app.services.reajuste_anual import generar_cuotas_mensuales
from database.models import (
    Abono,
    Obligacion,
    TipoObligacion,
    TipoReajusteAnual,
)
from tests.services.area_strategy.ayudas import (
    _TASA_LINEAL_6,
    _interes_referencia_ea_compuesta,
    _obligacion_comercial,
    _sembrar_prescripcion_ejecutiva,
    _TRMProviderDeCalendario,
)


class TestComercialStrategy:
    def test_liquida_una_obligacion_puntual_sin_abonos(self):
        strategy = ComercialStrategy()
        obligacion = _obligacion_comercial()

        resultado = strategy.liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 1)
        )

        assert resultado.final_balance().principal == Decimal("1000000.00")
        assert resultado.final_balance().interest > Decimal("0.00")
        assert resultado.total_payments_applied() == Decimal("0.00")

    def test_aplica_un_abono_reduciendo_el_saldo(self):
        strategy = ComercialStrategy()
        obligacion = _obligacion_comercial()
        abono = Abono(
            id=1,
            obligacion_id=1,
            fecha=date(2025, 2, 15),
            monto=Decimal("200000.00"),
            referencia="ref-1",
        )

        resultado = strategy.liquidar(
            obligaciones=[obligacion], abonos=[abono], fecha_corte=date(2025, 3, 1)
        )

        assert resultado.total_payments_applied() == Decimal("200000.00")
        assert resultado.final_balance().total() < obligacion.valor

    def test_usa_tasa_moratoria_tras_el_vencimiento_acumula_mas_interes_que_solo_remuneratoria(
        self,
    ):
        fecha_corte = date(2025, 3, 1)
        obligacion_comercial = _obligacion_comercial()
        resultado_comercial = ComercialStrategy().liquidar(
            obligaciones=[obligacion_comercial], abonos=[], fecha_corte=fecha_corte
        )

        # Misma obligacion liquidada solo con la tasa remuneratoria (6%) durante todo el periodo,
        # via CivilFamiliaStrategy, que unicamente lee tasa_efectiva_anual.
        obligacion_solo_remuneratoria = _obligacion_comercial()
        resultado_solo_remuneratoria = CivilFamiliaStrategy().liquidar(
            obligaciones=[obligacion_solo_remuneratoria], abonos=[], fecha_corte=fecha_corte
        )

        # La obligacion vence 2025-02-01 y la tasa moratoria (24%) es mayor que la
        # remuneratoria (6%), asi que el interes acumulado en Comercial (que aplica la
        # moratoria desde el vencimiento) debe ser mayor que si se hubiera usado la
        # remuneratoria durante todo el periodo.
        assert (
            resultado_comercial.final_balance().interest
            > resultado_solo_remuneratoria.final_balance().interest
        )

    def test_sin_mora_usa_solo_tasa_remuneratoria(self):
        fecha_corte = date(2025, 1, 20)  # antes del vencimiento (2025-02-01)

        obligacion_comercial = _obligacion_comercial()
        resultado_comercial = ComercialStrategy().liquidar(
            obligaciones=[obligacion_comercial], abonos=[], fecha_corte=fecha_corte
        )

        # Sprint 76: la referencia ya no es CivilFamiliaStrategy (que desde ese
        # sprint usa la formula lineal simple del Art. 1617) sino la tasa
        # remuneratoria (6 % EA) convertida como efectiva compuesta: 1.000.000 x
        # 0,000159653587 = 159,65/dia x 19 dias = 3.033,35.
        assert resultado_comercial.final_balance().interest == _interes_referencia_ea_compuesta(
            Decimal("1000000.00"), Decimal("6.00"), date(2025, 1, 1), fecha_corte
        )
        # Sprint 131 (bloque B): un solo redondeo por tramo; antes 3033.35.
        assert resultado_comercial.final_balance().interest == Decimal("3033.42")

    def test_tasa_moratoria_excede_tope_de_usura_no_lanza_error_y_aplica_sancion_doblada(self):
        # Respuesta del despacho (docs/despacho/Preguntas-Para-Abogado-Respondidas.md, Sprint 2):
        # no se
        # rechaza ni se recorta la tasa silenciosamente. Se liquida con la tasa pactada, se
        # calcula el exceso de interes cobrado frente a la tasa de usura vigente, y se resta
        # del saldo el doble de ese exceso (sancion legal por usura, Ley 45/1990 art. 72).
        #
        # fecha_origen == fecha_vencimiento y tasa_remuneratoria == tasa_moratoria (35%): la
        # obligacion ya esta en mora desde el dia 1, asi que Comercial aplica una sola tasa
        # efectiva (35%) durante todo el periodo, igual que CivilFamiliaStrategy -- eso permite
        # verificar "Intereses_Cobrados" e "Intereses_Cobrados_Con_Tasa_Usura" con un motor
        # independiente (CivilFamiliaStrategy, que no aplica ninguna correccion de usura) en vez
        # de reutilizar el mecanismo interno de ComercialStrategy que se esta probando.
        fecha_corte = date(2025, 3, 1)
        fecha_origen = date(2025, 1, 1)
        obligacion_pactada = _obligacion_comercial(
            tasa_remuneratoria=Decimal("35.00"),
            tasa_moratoria=Decimal("35.00"),
            ibc=Decimal("20.00"),
            fecha_origen=fecha_origen,
            fecha_vencimiento=fecha_origen,
        )

        # Tope legal = 1.5 x 20 = 30%.
        # Sprint 76: referencia independiente EA compuesta (ver
        # _interes_referencia_ea_compuesta) en vez de CivilFamiliaStrategy.
        intereses_cobrados = _interes_referencia_ea_compuesta(
            Decimal("1000000.00"), Decimal("35.00"), fecha_origen, fecha_corte
        )
        intereses_con_tasa_usura = _interes_referencia_ea_compuesta(
            Decimal("1000000.00"), Decimal("30.00"), fecha_origen, fecha_corte
        )

        exceso_esperado = intereses_cobrados - intereses_con_tasa_usura
        sancion_esperada = exceso_esperado * 2

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion_pactada], abonos=[], fecha_corte=fecha_corte
        )

        item_sancion = resultado.items[-1]
        assert "usura" in item_sancion.concept.lower()
        assert item_sancion.interest_amount == -sancion_esperada
        assert resultado.final_balance().interest == intereses_cobrados - sancion_esperada

    def test_tasa_remuneratoria_excede_tope_de_usura_no_lanza_error_y_aplica_sancion_doblada(self):
        fecha_corte = date(2025, 1, 20)  # antes del vencimiento: solo corre la remuneratoria
        obligacion_pactada = _obligacion_comercial(
            tasa_remuneratoria=Decimal("35.00"),
            tasa_moratoria=Decimal("6.00"),
            ibc=Decimal("20.00"),
        )

        # Tope legal = 1.5 x 20 = 30%. Antes del vencimiento, Comercial usa solo la tasa
        # remuneratoria -- exactamente lo mismo que CivilFamiliaStrategy con esa tasa (ver
        # test_sin_mora_usa_solo_tasa_remuneratoria arriba), asi que sirve de referencia
        # independiente para "Intereses_Cobrados"/"Intereses_Cobrados_Con_Tasa_Usura".
        # Sprint 76: referencia independiente EA compuesta (ver
        # _interes_referencia_ea_compuesta) en vez de CivilFamiliaStrategy.
        intereses_cobrados = _interes_referencia_ea_compuesta(
            Decimal("1000000.00"), Decimal("35.00"), date(2025, 1, 1), fecha_corte
        )
        intereses_con_tasa_usura = _interes_referencia_ea_compuesta(
            Decimal("1000000.00"), Decimal("30.00"), date(2025, 1, 1), fecha_corte
        )

        exceso_esperado = intereses_cobrados - intereses_con_tasa_usura
        sancion_esperada = exceso_esperado * 2

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion_pactada], abonos=[], fecha_corte=fecha_corte
        )

        item_sancion = resultado.items[-1]
        assert "usura" in item_sancion.concept.lower()
        assert item_sancion.interest_amount == -sancion_esperada

    def test_tasa_muy_por_encima_del_tope_puede_dejar_saldo_a_favor_del_deudor(self):
        # La sancion (2x el exceso) puede superar el saldo restante de la obligacion --
        # el despacho es explicito en que eso genera un saldo a favor del deudor (numero
        # negativo), no un piso en cero.
        fecha_corte = date(2027, 1, 1)
        obligacion = _obligacion_comercial(
            valor=Decimal("10000.00"), tasa_moratoria=Decimal("1000.00"), ibc=Decimal("20.00")
        )

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
        )

        assert resultado.final_balance().total() < Decimal("0.00")

    def test_tasas_dentro_del_tope_no_agregan_item_de_sancion(self):
        obligacion = _obligacion_comercial(tasa_moratoria=Decimal("24.00"), ibc=Decimal("20.00"))

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 1)
        )

        assert all("usura" not in item.concept.lower() for item in resultado.items)

    def test_fecha_vencimiento_anterior_a_fecha_origen_lanza_value_error(self):
        obligacion = _obligacion_comercial(
            fecha_origen=date(2025, 2, 1), fecha_vencimiento=date(2025, 1, 1)
        )

        with pytest.raises(ValueError):
            ComercialStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 1)
            )

    @pytest.mark.parametrize(
        "campo",
        ["tasa_moratoria_anual", "fecha_vencimiento", "ibc_vigente_anual", "tasa_efectiva_anual"],
    )
    def test_falta_un_campo_comercial_obligatorio_lanza_value_error(self, campo):
        obligacion = _obligacion_comercial()
        setattr(obligacion, campo, None)

        with pytest.raises(ValueError):
            ComercialStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 1)
            )

    def test_recurrente_no_hace_split_usa_tasa_moratoria_unica(self):
        obligacion = Obligacion(
            id=2,
            expediente_id=1,
            tipo=TipoObligacion.RECURRENTE,
            concepto="Cuotas de pagare a plazos",
            categoria="CAPITAL_PAGARE",
            fecha_origen=date(2025, 1, 1),
            valor=Decimal("500000.00"),
            tasa_efectiva_anual=Decimal("6.00"),
            tasa_moratoria_anual=Decimal("24.00"),
            fecha_vencimiento=date(2025, 1, 1),
            ibc_vigente_anual=Decimal("20.00"),
            dia_pago=5,
            fecha_inicio=date(2025, 1, 1),
            fecha_fin=date(2025, 3, 5),
        )

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 5)
        )

        # 3 cuotas de 500000 causadas: enero, febrero, marzo
        assert resultado.final_balance().principal == Decimal("1500000.00")

    def test_no_duplica_capital_del_padre_cuando_ya_tiene_cuotas_generadas(self):
        """Bug analogo al ya corregido en CivilFamiliaStrategy (Sprint 75, ver
        test_civil_familia_recurrente_sin_reajuste_y_cuotas_generadas_no_duplica_capital
        en este mismo archivo): ComercialStrategy soporta obligaciones RECURRENTE
        via FamilyScheduler (mismo mecanismo que Civil/Familia usaba antes del
        Sprint 41), pero -- antes de este fix -- no detecta cuando esa obligacion
        ya tiene cuotas-hija reales generadas y persistidas
        (generar_cuotas_mensuales, app/services/reajuste_anual.py, Sprint 75 Task 1
        extendio esta funcion para soportar tambien tipo_reajuste_anual = NINGUNO).
        Si el padre RECURRENTE y sus cuotas hijas reales se liquidan juntos (mismo
        expediente), el capital se duplicaba: una vez via cada cuota real (tratada
        como PUNTUAL independiente) y otra vez via la expansion efimera de
        FamilyScheduler sobre el padre."""
        session = session_module.get_session()
        obligacion_recurrente = Obligacion(
            expediente_id=1,
            tipo=TipoObligacion.RECURRENTE,
            concepto="CUOTAS DE PAGARE A PLAZOS",
            categoria="CAPITAL_PAGARE",
            fecha_origen=date(2024, 1, 1),
            fecha_inicio=date(2024, 1, 1),
            fecha_fin=date(2024, 3, 1),
            dia_pago=1,
            valor=Decimal("500000.00"),
            tasa_efectiva_anual=Decimal("6.00"),
            tasa_moratoria_anual=Decimal("24.00"),
            fecha_vencimiento=date(2024, 1, 1),
            ibc_vigente_anual=Decimal("20.00"),
            tipo_reajuste_anual=TipoReajusteAnual.NINGUNO,
        )
        session.add(obligacion_recurrente)
        session.commit()
        session.close()

        cuotas = generar_cuotas_mensuales(obligacion_recurrente, fecha_corte=date(2024, 3, 1))
        assert len(cuotas) == 3
        # generar_cuotas_mensuales (Sprint 41/75, fix posterior de revision de
        # codigo) ya copia tasa_moratoria_anual/ibc_vigente_anual del padre y
        # setea fecha_vencimiento == fecha_origen en cada cuota hija -- no hace
        # falta completarlos a mano (ver test_reajuste_anual.py::
        # test_genera_cuotas_copia_campos_requeridos_por_comercial).

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion_recurrente, *cuotas],
            abonos=[],
            fecha_corte=date(2024, 3, 1),
        )

        # Solo las 3 cuotas hijas reales (500000 x 3 = 1500000) -- el padre
        # RECURRENTE no debe aportar un capital fantasma adicional via
        # FamilyScheduler encima de las cuotas ya generadas. Sin el fix, esto da
        # 3000000.00 (el doble).
        total_esperado = sum((cuota.valor for cuota in cuotas), Decimal("0.00"))
        assert total_esperado == Decimal("1500000.00")
        assert resultado.final_balance().principal == total_esperado

    def test_no_duplica_sancion_de_usura_del_padre_cuando_ya_tiene_cuotas_generadas(self):
        """Hallazgo de revision de codigo posterior al fix de
        test_no_duplica_capital_del_padre_cuando_ya_tiene_cuotas_generadas (arriba): ese fix
        solo se aplico al path principal de liquidar() (la lambda eventos_fn que pasa
        ids_con_cuotas_generadas a _eventos_de_obligacion). _calcular_sancion_usura llama
        a self._eventos_de_obligacion(obligacion, fecha_corte) con solo 2 argumentos
        posicionales -- ids_con_cuotas_generadas nunca llega ahi, asi que para una
        obligacion RECURRENTE con cuotas hijas ya generadas y una tasa por encima del tope
        de usura, esa liquidacion sombra vuelve a expandir el padre via FamilyScheduler
        (capital fantasma) y produce una sancion adicional que se suma, via
        _aplicar_sanciones_usura, al MISMO resultado consolidado que ya incluye la sancion
        real de cada cuota hija -- la sancion de usura queda doblemente aplicada.

        tasa_moratoria_anual = 60% supera el tope (1.5 x ibc 20% = 30%); cada cuota hija
        vence el mismo dia que se causa (fecha_vencimiento == fecha_origen), asi que la
        tasa moratoria corre desde el dia 1 -- Comercial evalua la sancion de usura sobre
        cada cuota real. Sin el fix, el padre RECURRENTE contribuye una sancion fantasma
        extra encima de esas 3 sanciones reales."""
        session = session_module.get_session()
        obligacion_recurrente = Obligacion(
            expediente_id=1,
            tipo=TipoObligacion.RECURRENTE,
            concepto="CUOTAS DE PAGARE A PLAZOS",
            categoria="CAPITAL_PAGARE",
            fecha_origen=date(2024, 1, 1),
            fecha_inicio=date(2024, 1, 1),
            fecha_fin=date(2024, 3, 1),
            dia_pago=1,
            valor=Decimal("500000.00"),
            tasa_efectiva_anual=Decimal("6.00"),
            tasa_moratoria_anual=Decimal("60.00"),
            fecha_vencimiento=date(2024, 1, 1),
            ibc_vigente_anual=Decimal("20.00"),
            tipo_reajuste_anual=TipoReajusteAnual.NINGUNO,
        )
        session.add(obligacion_recurrente)
        session.commit()
        session.close()

        cuotas = generar_cuotas_mensuales(obligacion_recurrente, fecha_corte=date(2024, 3, 1))
        assert len(cuotas) == 3
        # generar_cuotas_mensuales ya copia tasa_moratoria_anual/ibc_vigente_anual
        # del padre y setea fecha_vencimiento == fecha_origen en cada cuota hija
        # (ver comentario equivalente en
        # test_no_duplica_capital_del_padre_cuando_ya_tiene_cuotas_generadas arriba).

        resultado_combinado = ComercialStrategy().liquidar(
            obligaciones=[obligacion_recurrente, *cuotas],
            abonos=[],
            fecha_corte=date(2024, 3, 1),
        )
        resultado_solo_cuotas = ComercialStrategy().liquidar(
            obligaciones=cuotas,
            abonos=[],
            fecha_corte=date(2024, 3, 1),
        )

        # El padre RECURRENTE no debe aportar capital NI sancion de usura adicional una
        # vez que sus cuotas hijas ya fueron generadas -- liquidar padre+cuotas debe dar
        # el mismo saldo final que liquidar solo las cuotas hijas. Sin el fix, el saldo
        # combinado tiene una sancion de usura extra (mas negativa / mas favorable al
        # deudor) que el de solo las cuotas.
        assert resultado_combinado.final_balance() == resultado_solo_cuotas.final_balance()

    def test_soporta_indexacion_ipc_es_false(self):
        assert ComercialStrategy().soporta_indexacion_ipc is False

    def test_aplica_indexacion_ipc_sin_pacto_expreso_lanza_value_error(self):
        # Sprint 43, regla XOR: la tasa comercial ya incorpora inflacion, asi que
        # marcar IPC sin un pacto expreso en el titulo se bloquea.
        obligacion = _obligacion_comercial()
        obligacion.aplica_indexacion_ipc = True
        obligacion.pacto_expreso_indexacion = False

        with pytest.raises(ValueError, match="[Pp]acto expreso"):
            ComercialStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 1)
            )

    def test_modo_ipc_con_pacto_expreso_recurrente_lanza_value_error(self):
        # Sprint 43: el modo (b) queda reducido a PUNTUAL (mismo alcance que
        # anatocismo en esta clase) -- RECURRENTE no modela un pacto expreso por
        # cuota individual.
        obligacion = Obligacion(
            id=2,
            expediente_id=1,
            tipo=TipoObligacion.RECURRENTE,
            concepto="Cuotas de pagare a plazos",
            categoria="CAPITAL_PAGARE",
            fecha_origen=date(2025, 1, 1),
            valor=Decimal("500000.00"),
            tasa_efectiva_anual=Decimal("6.00"),
            tasa_moratoria_anual=Decimal("24.00"),
            fecha_vencimiento=date(2025, 1, 1),
            ibc_vigente_anual=Decimal("20.00"),
            dia_pago=5,
            fecha_inicio=date(2025, 1, 1),
            fecha_fin=date(2025, 3, 5),
            aplica_indexacion_ipc=True,
            pacto_expreso_indexacion=True,
        )

        with pytest.raises(ValueError, match="PUNTUAL"):
            ComercialStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 5)
            )

    def test_modo_ipc_con_pacto_expreso_indexa_capital_y_usa_interes_civil_en_vez_de_comercial(
        self,
    ):
        # Sprint 43, modo (b): capital indexado por IPC + interes civil puro 6% anual
        # sobre el capital ya indexado, EN VEZ DE la tasa comercial (remuneratoria 6%/
        # moratoria 24%) que trae _obligacion_comercial(). Reutiliza tal cual
        # AreaStrategy._evento_indexacion_ipc (interpolacion ANUAL) -- el mismo
        # mecanismo compartido que usaban Comercial/Honorarios/Sancionatorio/Laboral Y
        # Civil/Familia antes del Sprint 80.
        #
        # Sprint 80 le dio a CivilFamiliaStrategy su PROPIA implementacion de
        # _evento_indexacion (indice IPC mensual real para fechas dentro de rango,
        # ver historical_index._IPC_MENSUAL) -- Comercial/Honorarios/Sancionatorio/
        # Laboral NO cambiaron, siguen en la anual. Por eso ya no sirve comparar en
        # vivo contra CivilFamiliaStrategy().liquidar(...) para este caso (fechas
        # dentro del rango mensual): darian numeros distintos a proposito, no por un
        # bug. Los valores de abajo (77,633.53 / 94,283.40) son los mismos que
        # CivilFamiliaStrategy daba para este capital/fechas ANTES del Sprint 80
        # (ver historial de test_civil_familia_puntual_con_indexacion_... y
        # test_civil_familia_suma_unica_activa_interes_es_mayor_que_legado) --
        # siguen siendo la referencia correcta para el modo (b) de Comercial, que no
        # cambio.
        obligacion = _obligacion_comercial(
            valor=Decimal("1000000.00"),
            fecha_origen=date(2024, 7, 1),
            fecha_vencimiento=date(2024, 8, 1),
        )
        obligacion.aplica_indexacion_ipc = True
        obligacion.pacto_expreso_indexacion = True

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 12, 31)
        )

        assert resultado.final_balance().principal == Decimal("1000000.00")
        assert resultado.final_balance().indexation == Decimal("77633.53")
        # Sprint 76: interes civil 6 % lineal (tasa / 365) sobre Va = 1.077.633,53:
        # 1.077.633,53 x 0,000164383562 = 177,15/dia x 548 dias = 97.078,20
        # (antes, efectiva compuesta: 172,05 x 548 = 94.283,40).
        # Sprint 131 (bloque B): un solo redondeo por tramo; antes 97078.20.
        assert resultado.final_balance().interest == Decimal("97075.59")

    def test_modo_ipc_activo_no_dispara_sancion_por_usura(self):
        # Sprint 43: la tasa realmente cobrada en modo (b) es la civil legal (nunca
        # usuraria), asi que tasa_efectiva_anual/tasa_moratoria_anual (aunque el
        # formulario las siga exigiendo como campos obligatorios) no deben disparar la
        # sancion por usura del Sprint 2 -- esa tasa nunca se usa para cobrar nada en
        # este modo.
        obligacion = _obligacion_comercial(
            valor=Decimal("1000000.00"),
            fecha_origen=date(2024, 7, 1),
            fecha_vencimiento=date(2024, 8, 1),
            tasa_remuneratoria=Decimal("9999.00"),  # muy por encima de cualquier usura
            tasa_moratoria=Decimal("9999.00"),
        )
        obligacion.aplica_indexacion_ipc = True
        obligacion.pacto_expreso_indexacion = True

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2024, 9, 1)
        )

        assert all("usura" not in item.concept.lower() for item in resultado.items)

    def test_dos_obligaciones_tasas_distintas_fechas_solapadas_liquidan_con_su_propia_tasa(self):
        fecha_corte = date(2025, 1, 11)  # antes del vencimiento (2025-06-01) de ambas
        obligacion_a = _obligacion_comercial(
            fecha_origen=date(2025, 1, 1),
            fecha_vencimiento=date(2025, 6, 1),
            tasa_remuneratoria=Decimal("6.00"),
        )
        obligacion_a.id = 111
        obligacion_b = _obligacion_comercial(
            fecha_origen=date(2025, 1, 1),
            fecha_vencimiento=date(2025, 6, 1),
            tasa_remuneratoria=Decimal("18.00"),
        )
        obligacion_b.id = 112

        resultado_combinado = ComercialStrategy().liquidar(
            obligaciones=[obligacion_a, obligacion_b], abonos=[], fecha_corte=fecha_corte
        )
        resultado_solo_a = ComercialStrategy().liquidar(
            obligaciones=[obligacion_a], abonos=[], fecha_corte=fecha_corte
        )
        resultado_solo_b = ComercialStrategy().liquidar(
            obligaciones=[obligacion_b], abonos=[], fecha_corte=fecha_corte
        )

        assert resultado_combinado.final_balance().principal == Decimal("2000000.00")
        interes_esperado = (
            resultado_solo_a.final_balance().interest + resultado_solo_b.final_balance().interest
        )
        assert resultado_combinado.final_balance().interest == interes_esperado
        assert (
            resultado_combinado.final_balance().interest
            != Decimal("2") * resultado_solo_a.final_balance().interest
        )

    def test_items_tienen_rate_source_por_tramo(self):
        obligacion = _obligacion_comercial()

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 1)
        )

        fuentes = {item.rate_source for item in resultado.items}
        assert "Tasa remuneratoria pactada (Art. 884 C.Co.)" in fuentes
        assert "Tasa moratoria pactada (Art. 884 C.Co.)" in fuentes

    def test_obligacion_en_usd_convierte_el_capital_a_pesos_antes_de_liquidar(self):
        obligacion_usd = _obligacion_comercial(valor=Decimal("10000.00"))
        obligacion_usd.moneda = "USD"
        obligacion_usd.trm_aplicable = Decimal("4000.0000")
        obligacion_usd.trm_fecha_referencia = date(2025, 1, 1)

        resultado_usd = ComercialStrategy().liquidar(
            obligaciones=[obligacion_usd], abonos=[], fecha_corte=date(2025, 3, 1)
        )

        obligacion_cop = _obligacion_comercial(valor=Decimal("40000000.00"))
        resultado_cop = ComercialStrategy().liquidar(
            obligaciones=[obligacion_cop], abonos=[], fecha_corte=date(2025, 3, 1)
        )

        assert resultado_usd.final_balance().principal == Decimal("40000000.00")
        assert resultado_usd.final_balance().interest == resultado_cop.final_balance().interest

    def test_obligacion_usd_sin_trm_aplicable_usa_el_proveedor_dinamico_en_la_fecha_de_origen(
        self,
    ):
        # Respuesta del despacho (docs/despacho/Preguntas-Para-Abogado-Respondidas.md, Sprint 12):
        # "eliminar
        # la logica de TRM congelada al inicio" -- trm_aplicable ya NO es
        # obligatorio. Sin el, se usa el TRMProvider inyectado (en produccion,
        # SFCTRMProvider, la API en vivo de la SFC), consultado en la fecha real
        # del evento.
        obligacion = _obligacion_comercial(valor=Decimal("10000.00"))
        obligacion.moneda = "USD"
        proveedor = _TRMProviderDeCalendario({date(2025, 1, 1): Decimal("4000.0000")})

        resultado = ComercialStrategy(trm_provider=proveedor).liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 1)
        )

        assert resultado.final_balance().principal == Decimal("40000000.00")

    def test_abono_en_usd_se_convierte_con_la_trm_de_su_propia_fecha_de_pago(self):
        # El nucleo de la correccion del Sprint 12: cada abono usa la TRM
        # vigente en SU PROPIA fecha, no la del origen de la obligacion (que
        # aqui usa una TRM distinta, 4000, para dejar clara la diferencia).
        obligacion = _obligacion_comercial(valor=Decimal("10000.00"))
        obligacion.moneda = "USD"
        proveedor = _TRMProviderDeCalendario(
            {
                date(2025, 1, 1): Decimal("4000.0000"),
                date(2025, 2, 1): Decimal("4200.0000"),
            }
        )
        abono = Abono(
            id=1,
            obligacion_id=1,
            fecha=date(2025, 2, 1),
            monto=Decimal("1000.00"),
            referencia="ref-1",
        )

        resultado = ComercialStrategy(trm_provider=proveedor).liquidar(
            obligaciones=[obligacion], abonos=[abono], fecha_corte=date(2025, 3, 1)
        )

        # 1.000 USD x TRM del 2025-02-01 (4.200) = 4.200.000 COP aplicados --
        # NO 1.000 x TRM del origen (4.000) = 4.000.000, que habria sido el
        # resultado con la TRM "congelada" que corrige este sprint.
        assert resultado.total_payments_applied() == Decimal("4200000.00")

    def test_obligacion_usd_con_trm_aplicable_manual_ignora_el_proveedor_dinamico(self):
        # trm_aplicable sigue siendo una anulacion manual valida (compatibilidad):
        # si esta seteado, se usa ese valor fijo para todo, sin tocar el
        # proveedor dinamico -- ni siquiera se consulta.
        obligacion = _obligacion_comercial(valor=Decimal("10000.00"))
        obligacion.moneda = "USD"
        obligacion.trm_aplicable = Decimal("4000.0000")
        proveedor_que_no_deberia_usarse = _TRMProviderDeCalendario(
            {}
        )  # lanzaria KeyError si se consulta
        abono = Abono(
            id=1,
            obligacion_id=1,
            fecha=date(2025, 2, 1),
            monto=Decimal("1000.00"),
            referencia="ref-1",
        )

        resultado = ComercialStrategy(trm_provider=proveedor_que_no_deberia_usarse).liquidar(
            obligaciones=[obligacion], abonos=[abono], fecha_corte=date(2025, 3, 1)
        )

        assert resultado.total_payments_applied() == Decimal("4000000.00")

    @pytest.mark.parametrize("trm_invalida", [Decimal("0.0000"), Decimal("-100.0000")])
    def test_obligacion_usd_con_trm_no_positiva_lanza_value_error(self, trm_invalida):
        obligacion = _obligacion_comercial()
        obligacion.moneda = "USD"
        obligacion.trm_aplicable = trm_invalida
        obligacion.trm_fecha_referencia = date(2025, 1, 1)

        with pytest.raises(ValueError, match="trm_aplicable"):
            ComercialStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 1)
            )

    def test_obligacion_sin_moneda_seteada_se_trata_como_cop(self):
        obligacion = _obligacion_comercial()
        assert obligacion.moneda is None  # atributo no seteado en construccion directa, sin sesion

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 1)
        )

        assert resultado.final_balance().principal == obligacion.valor

    def test_ambas_condiciones_de_anatocismo_a_la_vez_lanza_value_error(self):
        obligacion = _obligacion_comercial(
            anatocismo_demanda_judicial=True,
            anatocismo_fecha_acuerdo=date(2026, 2, 15),
        )

        with pytest.raises(ValueError):
            ComercialStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 3, 1)
            )

    def test_recurrente_con_anatocismo_activo_lanza_value_error(self):
        obligacion = Obligacion(
            id=2,
            expediente_id=1,
            tipo=TipoObligacion.RECURRENTE,
            concepto="Cuotas de pagare a plazos",
            categoria="CAPITAL_PAGARE",
            fecha_origen=date(2025, 1, 1),
            valor=Decimal("500000.00"),
            tasa_efectiva_anual=Decimal("6.00"),
            tasa_moratoria_anual=Decimal("24.00"),
            fecha_vencimiento=date(2025, 1, 1),
            ibc_vigente_anual=Decimal("20.00"),
            dia_pago=5,
            fecha_inicio=date(2025, 1, 1),
            fecha_fin=date(2025, 3, 5),
            anatocismo_demanda_judicial=True,
        )

        with pytest.raises(ValueError):
            ComercialStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 3, 5)
            )

    def test_acuerdo_posterior_que_no_cumple_un_anio_lanza_value_error(self):
        # vencimiento 2025-02-01 + 365 dias = 2026-02-01; un acuerdo antes de esa fecha es
        # invalido.
        obligacion = _obligacion_comercial(anatocismo_fecha_acuerdo=date(2026, 1, 15))

        with pytest.raises(ValueError):
            ComercialStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 3, 1)
            )

    def test_acuerdo_posterior_que_cumple_exactamente_un_anio_no_lanza_error(self):
        obligacion = _obligacion_comercial(anatocismo_fecha_acuerdo=date(2026, 2, 1))

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 3, 1)
        )

        assert resultado.final_balance().principal > obligacion.valor

    def test_anatocismo_se_activa_con_demanda_judicial_y_mora_mayor_a_un_anio(self):
        fecha_corte = date(2026, 3, 1)
        obligacion_anatocismo = _obligacion_comercial(anatocismo_demanda_judicial=True)
        resultado_anatocismo = ComercialStrategy().liquidar(
            obligaciones=[obligacion_anatocismo], abonos=[], fecha_corte=fecha_corte
        )

        obligacion_simple = _obligacion_comercial()
        resultado_simple = ComercialStrategy().liquidar(
            obligaciones=[obligacion_simple], abonos=[], fecha_corte=fecha_corte
        )

        assert resultado_anatocismo.final_balance().principal > obligacion_anatocismo.valor
        assert (
            resultado_anatocismo.final_balance().total() > resultado_simple.final_balance().total()
        )

    def test_anatocismo_se_activa_con_acuerdo_posterior_valido(self):
        fecha_corte = date(2026, 3, 1)
        obligacion = _obligacion_comercial(anatocismo_fecha_acuerdo=date(2026, 2, 15))

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
        )

        assert resultado.final_balance().principal > obligacion.valor

    def test_anatocismo_no_se_activa_sin_condicion_habilitante(self):
        fecha_corte = date(2026, 3, 1)
        obligacion = _obligacion_comercial()

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
        )

        assert resultado.final_balance().principal == obligacion.valor

    def test_anatocismo_no_se_activa_si_fecha_corte_es_anterior_a_capitalizacion(self):
        fecha_corte = date(
            2025, 6, 1
        )  # vencimiento (2025-02-01) + 365 dias = 2026-02-01, aun no llega
        obligacion = _obligacion_comercial(anatocismo_demanda_judicial=True)

        resultado = ComercialStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
        )

        assert resultado.final_balance().principal == obligacion.valor

    def test_timing_del_abono_relativo_a_la_capitalizacion_determina_cuanto_se_capitaliza(self):
        # Capitalizacion: 2026-02-01 (vencimiento 2025-02-01 + 365 dias).
        monto_abono = Decimal("50.00")  # deliberadamente pequeno: nunca llega a tocar el
        # capital, solo el bucket de interes -- eso es lo que hace la comparacion exacta.

        obligacion_abono_antes = _obligacion_comercial(anatocismo_demanda_judicial=True)
        abono_antes = Abono(
            id=1, obligacion_id=1, fecha=date(2026, 1, 31), monto=monto_abono, referencia="ref-1"
        )
        resultado_antes = ComercialStrategy().liquidar(
            obligaciones=[obligacion_abono_antes],
            abonos=[abono_antes],
            fecha_corte=date(2026, 3, 1),
        )

        obligacion_abono_despues = _obligacion_comercial(anatocismo_demanda_judicial=True)
        abono_despues = Abono(
            id=1, obligacion_id=1, fecha=date(2026, 2, 2), monto=monto_abono, referencia="ref-1"
        )
        resultado_despues = ComercialStrategy().liquidar(
            obligaciones=[obligacion_abono_despues],
            abonos=[abono_despues],
            fecha_corte=date(2026, 3, 1),
        )

        # Un abono un dia ANTES de la capitalizacion (2026-02-01) reduce el interes que
        # alcanza a capitalizarse (el monto es deliberadamente pequeno, nunca toca el
        # capital); el mismo abono un dia DESPUES ya no resta nada del monto ya
        # capitalizado -- la capitalizacion ya ocurrio. La diferencia de capital final
        # entre ambos escenarios debe ser exactamente el monto del abono: prueba que el
        # orden cronologico abono/capitalizacion se respeta de verdad, no solo que "un
        # abono reduce el total" (eso ya lo garantiza AllocationEngine sin necesidad de
        # anatocismo).
        diferencia = (
            resultado_despues.final_balance().principal - resultado_antes.final_balance().principal
        )
        assert diferencia == monto_abono

    def test_anatocismo_capitaliza_periodicamente_en_cada_aniversario(self):
        obligacion_antes_primera = _obligacion_comercial(anatocismo_demanda_judicial=True)
        resultado_antes_primera = ComercialStrategy().liquidar(
            obligaciones=[obligacion_antes_primera], abonos=[], fecha_corte=date(2026, 1, 31)
        )

        obligacion_despues_primera = _obligacion_comercial(anatocismo_demanda_judicial=True)
        resultado_despues_primera = ComercialStrategy().liquidar(
            obligaciones=[obligacion_despues_primera], abonos=[], fecha_corte=date(2027, 1, 31)
        )

        obligacion_despues_segunda = _obligacion_comercial(anatocismo_demanda_judicial=True)
        resultado_despues_segunda = ComercialStrategy().liquidar(
            obligaciones=[obligacion_despues_segunda], abonos=[], fecha_corte=date(2027, 2, 2)
        )

        principal_antes_primera = resultado_antes_primera.final_balance().principal
        principal_despues_primera = resultado_despues_primera.final_balance().principal
        principal_despues_segunda = resultado_despues_segunda.final_balance().principal

        # Antes de la primera capitalizacion (2026-02-01), el capital nunca crece por
        # anatocismo -- sigue igual al valor original.
        assert principal_antes_primera == obligacion_antes_primera.valor

        # Justo antes de la segunda capitalizacion (2027-02-01): ya paso la primera, el
        # capital creció una vez.
        assert principal_despues_primera > obligacion_despues_primera.valor

        # Justo despues de la segunda capitalizacion: el capital crece de nuevo, a partir
        # de la base YA aumentada por la primera -- no del valor original. Si la segunda
        # capitalizacion compusiera solo sobre el valor original (bug de "reset" en el
        # bucle), el segundo salto seria igual al primero; en compuesto real sobre una
        # base mayor, el segundo salto debe ser estrictamente mayor que el primero.
        primer_salto = principal_despues_primera - obligacion_despues_primera.valor
        segundo_salto = principal_despues_segunda - principal_despues_primera
        assert segundo_salto > primer_salto


def test_comercial_genera_evento_de_costas_si_esta_configurado():
    # Mismo caso de referencia que Tasks 4/11/12/14: 123.500.000 en el punto
    # medio del tier menor cuantia de 2024 -> costas = 8.645.000,00.
    obligacion = _obligacion_comercial(valor=Decimal("123500000.00"))
    obligacion.fecha_origen = date(2024, 6, 1)
    obligacion.fecha_vencimiento = date(2024, 7, 1)  # debe ser posterior a fecha_origen
    obligacion.costas_tipo_proceso = "declarativo_general"
    obligacion.costas_instancia = "primera"

    resultado = ComercialStrategy().liquidar([obligacion], [], fecha_corte=obligacion.fecha_origen)
    tipos_evento = {item.balance.event_type for item in resultado.items}
    assert "COSTAS_PROCESALES" in tipos_evento
    # Sprint 79: costas fuera de principal (nunca generan interes).
    assert resultado.final_balance().principal == Decimal("123500000.00")
    assert resultado.final_balance().costas == Decimal("8645000.00")
    assert resultado.final_balance().total() == Decimal("132145000.00")  # 123.500.000 + 8.645.000


def test_comercial_usd_calcula_costas_sobre_el_valor_convertido_a_pesos_no_sobre_el_valor_en_usd():
    # Regresion: confirma que las costas se calculan sobre valor_pesos (post
    # conversion TRM), no sobre obligacion.valor crudo en USD -- si alguien
    # revierte a pasar obligacion.valor, este test debe fallar.
    obligacion = _obligacion_comercial(valor=Decimal("30875.00"))
    obligacion.moneda = "USD"
    obligacion.trm_aplicable = Decimal("4000.00")
    obligacion.trm_fecha_referencia = date(2024, 6, 1)
    obligacion.fecha_origen = date(2024, 6, 1)
    obligacion.fecha_vencimiento = date(2024, 7, 1)
    obligacion.costas_tipo_proceso = "declarativo_general"
    obligacion.costas_instancia = "primera"

    resultado = ComercialStrategy().liquidar([obligacion], [], fecha_corte=obligacion.fecha_origen)
    # 30.875 USD * 4.000 TRM = 123.500.000 pesos -> costas = 8.645.000,00 (7%,
    # punto medio del tier menor cuantia) -> total 132.145.000,00. Si el
    # calculo usara el valor crudo en USD (30.875) como pretensiones, el
    # resultado seria completamente distinto (y probablemente lanzaria
    # TarifaNoDisponibleError o un monto absurdo).
    # Sprint 79: costas en su propio componente, no en principal.
    assert resultado.final_balance().principal == Decimal("123500000.00")
    assert resultado.final_balance().costas == Decimal("8645000.00")
    assert resultado.final_balance().total() == Decimal("132145000.00")


def test_comercial_marca_obligacion_prescrita_sin_cambiar_el_total():
    obligacion = _obligacion_comercial(
        fecha_origen=date(2015, 1, 1), fecha_vencimiento=date(2015, 2, 1)
    )
    fecha_corte = date(2026, 1, 1)

    referencia = ComercialStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )
    assert all(not item.prescrita for item in referencia.items)

    _sembrar_prescripcion_ejecutiva()
    marcado = ComercialStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )

    assert any(item.prescrita for item in marcado.items)
    assert marcado.final_balance() == referencia.final_balance()


def test_sprint76_comercial_modo_ipc_civil_puro_usa_formula_lineal():
    obligacion = _obligacion_comercial()
    obligacion.aplica_indexacion_ipc = True
    obligacion.pacto_expreso_indexacion = True
    provider = ComercialStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2025, 6, 1)
    )
    assert provider.get_rate(date(2025, 3, 1)).value == _TASA_LINEAL_6


def test_sprint76_comercial_tasas_pactadas_884_siguen_efectivas_compuestas():
    # Remuneratoria/moratoria comercial (Art. 884 C.Co.) se pactan como EA y se
    # topan contra la usura certificada EA: NO cambian en este sprint.
    from app.engine.interest.rate_conversion import EffectiveRateConverter

    obligacion = _obligacion_comercial()
    provider = ComercialStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2025, 6, 1)
    )
    assert provider.get_rate(date(2025, 1, 15)) == EffectiveRateConverter.annual_to_daily(
        Decimal("6.00")
    )
    assert provider.get_rate(date(2025, 3, 1)) == EffectiveRateConverter.annual_to_daily(
        Decimal("24.00")
    )


def test_forma_tasa_simple_mensual_causa_sin_capitalizar_en_el_proveedor():
    # Sprint 131, bloque O: "2 % mensual simple" se liquida simple (mensual / 30 por día).
    from app.engine.interest.forma_tasa import tasa_diaria

    obligacion = _obligacion_comercial(tasa_remuneratoria=Decimal("2.00"))
    obligacion.forma_tasa = "SIMPLE_MENSUAL"
    provider = ComercialStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2025, 6, 1)
    )
    assert provider.get_rate(date(2025, 1, 15)) == tasa_diaria("SIMPLE_MENSUAL", Decimal("2"))
    assert provider.get_rate(date(2025, 1, 15)).value * 30 == Decimal("0.02")


def test_forma_tasa_nominal_periodo_aplica_a_la_moratoria():
    from app.engine.interest.forma_tasa import tasa_diaria

    obligacion = _obligacion_comercial(tasa_moratoria=Decimal("24.00"))
    obligacion.forma_tasa = "NOMINAL_PERIODO"
    provider = ComercialStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2025, 6, 1)
    )
    assert provider.get_rate(date(2025, 3, 1)) == tasa_diaria("NOMINAL_PERIODO", Decimal("24"))


def test_forma_tasa_vacia_se_comporta_como_efectiva_anual():
    from app.engine.interest.rate_conversion import EffectiveRateConverter

    obligacion = _obligacion_comercial()
    obligacion.forma_tasa = None
    provider = ComercialStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2025, 6, 1)
    )
    assert provider.get_rate(date(2025, 3, 1)) == EffectiveRateConverter.annual_to_daily(
        Decimal("24.00")
    )


def test_forma_tasa_simple_mensual_liquida_interes_simple_al_centavo():
    # $1.000.000 al 2 % mensual simple, 30 días de mora: $20.000 (sin capitalizar).
    obligacion = _obligacion_comercial(
        tasa_remuneratoria=Decimal("2.00"),
        tasa_moratoria=Decimal("2.00"),
        fecha_origen=date(2025, 1, 1),
        fecha_vencimiento=date(2025, 1, 31),
    )
    obligacion.forma_tasa = "SIMPLE_MENSUAL"
    resultado = ComercialStrategy().liquidar([obligacion], [], date(2025, 1, 31))
    assert resultado.final_balance().interest == Decimal("20000.00")


def test_forma_tasa_distinta_de_la_efectiva_se_imprime_en_la_fuente_de_la_tasa():
    obligacion = _obligacion_comercial()
    obligacion.forma_tasa = "SIMPLE_MENSUAL"
    provider = ComercialStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2025, 6, 1)
    )
    assert "mensual simple" in provider.get_rate_source(date(2025, 3, 1))
