"""Pruebas: laboral.

Partido de `tests/services/test_area_strategy.py` (reorganización de tests, 2026-12-08)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.engine.labor.dismissal_indemnity import DismissalIndemnityCalculator
from app.engine.labor.moratory_indemnity import MoratoryIndemnityCalculator
from app.services.area_strategy import (
    LaboralStrategy,
)
from database.models import (
    Abono,
    TipoContratoLaboral,
    TipoObligacion,
)
from tests.services.area_strategy.ayudas import (
    _obligacion_laboral,
    _sembrar_prescripcion_ejecutiva,
)


class TestLaboralStrategy:
    def test_liquida_sin_mora_si_se_pago_el_mismo_dia_de_terminacion(self):
        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "SANCION_MORATORIA" not in tipos_evento
        # dias_trabajados_prestaciones = 360 (2020-01-01 a 2020-12-31, año
        # comercial completo de 12 meses de 30 dias, conteo inclusivo --
        # Sprint 30): cesantias 3000000.00 + intereses 360000.00 + prima x2
        # 3000000.00 + vacaciones 1500000.00 = 7860000.00.
        assert resultado.final_balance().principal == Decimal("7860000.00")

    def test_liquida_con_mora_solo_fase1(self):
        # Pagado 30 dias despues de terminar el contrato -- solo fase 1.
        obligacion = _obligacion_laboral(fecha_pago_total=date(2021, 1, 30))

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "SANCION_MORATORIA" in tipos_evento
        # salario_diario = 3M/30 = 100000; 30 dias de retardo = 3000000.00
        assert resultado.final_balance().principal == Decimal(
            "10860000.00"
        )  # 7860000.00 + 3000000.00

    def test_liquida_con_mora_cruzando_a_fase2(self):
        # Sin pagar: fecha_corte muy posterior a la terminacion del contrato,
        # suficiente para cruzar a fase 2 (mas de 720 dias de retardo).
        obligacion = _obligacion_laboral()
        fecha_corte = obligacion.fecha_fin + timedelta(days=800)

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
        )

        monto_prestaciones = Decimal("7860000.00")
        mora_esperada = MoratoryIndemnityCalculator.calcular(
            salario_mensual=obligacion.valor,
            monto_adeudado=monto_prestaciones,
            fecha_terminacion=obligacion.fecha_fin,
            fecha_pago_o_corte=fecha_corte,
        )
        assert mora_esperada.dias_fase2 > 0
        assert resultado.final_balance().principal == monto_prestaciones + mora_esperada.total

    def test_mora_fase2_mas_alla_de_la_tabla_de_usura_causa_hasta_el_ultimo_dia_certificado(
        self,
    ):
        # Sprint 110 (respuesta del despacho, 26/08/2026: "NUNCA extrapolar.
        # Opcion (b)"): _TRAMOS_IBC_USURA termina el 2026-07-31. Con corte
        # 2026-08-25 la indemnizacion moratoria Art. 65 CST SI se liquida (fase
        # 1 completa + fase 2 solo hasta el 2026-07-31) -- en el cierre parcial
        # se omitia el rubro entero. El interes posterior queda "Pendiente de
        # Certificación Oficial" con alerta no bloqueante.
        resultado = LaboralStrategy().liquidar(
            obligaciones=[_obligacion_laboral()], abonos=[], fecha_corte=date(2026, 8, 25)
        )
        resultado_al_ultimo_dia_certificado = LaboralStrategy().liquidar(
            obligaciones=[_obligacion_laboral()], abonos=[], fecha_corte=date(2026, 7, 31)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "SANCION_MORATORIA" in tipos_evento
        # Fase 1 ya esta completa (720 dias) en ambas fechas y del 1 al 25 de
        # agosto no corre interes (sin tasa certificada): el saldo es identico
        # al de una liquidacion cortada el 2026-07-31.
        assert (
            resultado.final_balance().principal
            == resultado_al_ultimo_dia_certificado.final_balance().principal
        )
        alertas_pendientes = [
            alerta
            for alerta in resultado.alertas
            if "Pendiente de Certificación Oficial" in alerta
        ]
        assert len(alertas_pendientes) == 1
        assert "31/07/2026" in alertas_pendientes[0]
        assert "Art. 65 CST" in alertas_pendientes[0]
        assert not any("no se pudo calcular" in alerta for alerta in resultado.alertas)
        assert not any(
            "Pendiente de Certificación Oficial" in alerta
            for alerta in resultado_al_ultimo_dia_certificado.alertas
        )

    def test_aplica_un_abono_reduciendo_el_saldo(self):
        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        abono = Abono(
            id=1,
            obligacion_id=1,
            fecha=date(2021, 1, 15),
            monto=Decimal("1000000.00"),
            referencia="ref-1",
        )

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[abono], fecha_corte=date(2021, 6, 1)
        )

        assert resultado.total_payments_applied() == Decimal("1000000.00")
        assert resultado.final_balance().total() < Decimal("7860000.00")

    def test_mas_de_una_obligacion_lanza_value_error(self):
        obligacion_1 = _obligacion_laboral(expediente_id=1)
        obligacion_2 = _obligacion_laboral(expediente_id=1)

        with pytest.raises(ValueError):
            LaboralStrategy().liquidar(
                obligaciones=[obligacion_1, obligacion_2], abonos=[], fecha_corte=date(2021, 6, 1)
            )

    def test_tipo_recurrente_lanza_value_error(self):
        obligacion = _obligacion_laboral(tipo=TipoObligacion.RECURRENTE)

        with pytest.raises(ValueError):
            LaboralStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
            )

    def test_fecha_fin_anterior_a_fecha_inicio_lanza_value_error(self):
        obligacion = _obligacion_laboral(
            fecha_inicio=date(2020, 12, 31), fecha_fin=date(2020, 1, 1)
        )

        with pytest.raises(ValueError):
            LaboralStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
            )

    def test_pagada_true_sin_fecha_pago_total_lanza_value_error(self):
        # pagada=True sin fecha_pago_total es un estado inconsistente: si se
        # dejara pasar, liquidar() trataria la obligacion como no pagada y
        # correria la mora hasta fecha_corte, sobrestimandola silenciosamente.
        obligacion = _obligacion_laboral(pagada=True, fecha_pago_total=None)

        with pytest.raises(ValueError):
            LaboralStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
            )

    def test_fecha_pago_total_posterior_a_fecha_corte_se_recorta_al_corte(self):
        # "Foto historica": si el pago real ocurrio despues del corte elegido
        # para este reporte, la mora se calcula solo hasta fecha_corte, no
        # hasta la fecha de pago real (que todavia esta en el futuro respecto
        # al corte).
        fecha_corte = date(2021, 3, 1)
        obligacion = _obligacion_laboral(fecha_pago_total=date(2022, 1, 1))

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
        )

        monto_prestaciones = Decimal("7860000.00")
        mora_esperada = MoratoryIndemnityCalculator.calcular(
            salario_mensual=obligacion.valor,
            monto_adeudado=monto_prestaciones,
            fecha_terminacion=obligacion.fecha_fin,
            fecha_pago_o_corte=fecha_corte,
        )
        assert resultado.final_balance().principal == monto_prestaciones + mora_esperada.total

    def test_soporta_indexacion_ipc_es_true(self):
        # Sprint 43: LaboralStrategy ahora SI soporta IPC (condicional,
        # excluyente con la indemnizacion moratoria del Art. 65 CST).
        assert LaboralStrategy().soporta_indexacion_ipc is True

    def test_sin_mora_con_indexacion_ipc_indexa_las_prestaciones(self):
        # Sprint 43, excepcion 1 (buena fe probada): pagado el mismo dia de
        # terminacion -> sin mora (ver
        # test_liquida_sin_mora_si_se_pago_el_mismo_dia_de_terminacion,
        # mismo monto_prestaciones ya verificado ahi: 7,860,000.00). Con
        # aplica_indexacion_ipc marcado, se indexa ese valor desde fecha_fin
        # (2020-12-31) hasta la fecha de corte (2021-06-01).
        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.aplica_indexacion_ipc = True

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "SANCION_MORATORIA" not in tipos_evento
        assert "INDEXATION" in tipos_evento
        assert resultado.final_balance().indexation > Decimal("0.00")
        assert resultado.alertas == []

    def test_con_mora_e_indexacion_ipc_alerta_doble_actualizacion_prohibida(self):
        # Sprint 43, regla de exclusion: pagado 30 dias tarde -> SI hay mora (ver
        # test_liquida_con_mora_solo_fase1). Con aplica_indexacion_ipc marcado a la
        # vez, la moratoria prevalece (no se indexa el mismo rubro/periodo dos
        # veces) y se agrega la alerta no bloqueante "Doble Actualización
        # Prohibida" -- la liquidacion NO se bloquea.
        obligacion = _obligacion_laboral(fecha_pago_total=date(2021, 1, 30))
        obligacion.aplica_indexacion_ipc = True

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "SANCION_MORATORIA" in tipos_evento
        assert "INDEXATION" not in tipos_evento
        assert resultado.final_balance().indexation == Decimal("0.00")
        assert len(resultado.alertas) == 2
        assert "Doble Actualización Prohibida" in resultado.alertas[0]
        # Sprint 131, bloque M (despacho, 29/11/2026, repregunta P2).
        assert resultado.alertas[1] == (
            "Indexación e intereses moratorios no se suman sobre el mismo capital"
        )
        # El saldo (mora incluida) es identico al caso sin IPC marcado -- la
        # alerta es puramente informativa, no cambia ningun numero.
        assert resultado.final_balance().principal == Decimal("10860000.00")

    def test_incluir_seguridad_social_sin_nivel_riesgo_lanza_value_error(self):
        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = None

        with pytest.raises(ValueError):
            LaboralStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
            )

    def test_cotizaciones_usan_la_tarifa_de_cada_anio_y_avisan_antes_de_2003(self):
        # Sprint 131, bloque F, parte 8 (respuesta del despacho del 27/11/2026, Sprint 119 P3):
        # contrato 01/11/2002 a 01/02/2003 sobre 3.000.000: los 61 dias de 2002 no tienen
        # tarifa verificada (alerta) y los 31 de 2003 llevan pension 13,5 % y salud 12 %.
        obligacion = _obligacion_laboral(
            fecha_inicio=date(2002, 11, 1), fecha_fin=date(2003, 2, 1), fecha_pago_total=None
        )
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2003, 2, 1)
        )

        # capital_base es acumulado: el monto de cada evento es la diferencia con el anterior.
        montos = {}
        capital_anterior = Decimal("0.00")
        for item in resultado.items:
            if item.balance.event_type in {"COTIZACION_PENSION", "COTIZACION_SALUD"}:
                montos[item.balance.event_type] = item.capital_base - capital_anterior
            capital_anterior = item.capital_base
        assert montos == {
            "COTIZACION_PENSION": Decimal("418500.00"),  # 3.000.000 x 0,135 x 31/30
            "COTIZACION_SALUD": Decimal("372000.00"),  # 3.000.000 x 0,12 x 31/30
        }
        assert any("Tarifa anterior a 2003 pendiente de carga" in a for a in resultado.alertas)

    def test_incluir_seguridad_social_agrega_cotizaciones_a_la_deuda(self):
        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "COTIZACION_PENSION" in tipos_evento
        assert "COTIZACION_SALUD" in tipos_evento
        assert "COTIZACION_ARL" in tipos_evento
        # 7860000.00 (prestaciones existentes, Sprint 30: dias_trabajados_
        # prestaciones=360, base comercial) + cotizaciones sobre 365 dias
        # reales (SIN cambios en este sprint -- fuera de alcance, ver
        # LaboralStrategy.liquidar), IBC 3000000.00, nivel I, sin suspension
        # ni FSP (ver SeguridadSocialCalculator):
        # pension = 3000000*0.16*365/30 = 5840000.00
        # salud   = 3000000*0.125*365/30 = 4562500.00
        # arl     = 3000000*0.00522*365/30 = 190530.00
        assert resultado.final_balance().principal == Decimal("18453030.00")

    def test_sin_incluir_seguridad_social_no_hay_regresion(self):
        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        # incluir_seguridad_social queda en su default (False)

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "COTIZACION_PENSION" not in tipos_evento
        assert resultado.final_balance().principal == Decimal("7860000.00")

    def test_incapacidad_comun_agrega_solo_el_monto_del_empleador_a_la_deuda(self):
        from database.models import EventoLaboral, TipoEventoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"
        obligacion.eventos_laborales = [
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
                fecha_inicio=date(2020, 5, 1),
                fecha_fin=date(2020, 5, 4),  # 3 dias
            )
        ]

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "INCAPACIDAD_EMPLEADOR" in tipos_evento
        assert "INCAPACIDAD_INFORMATIVA" in tipos_evento
        # IBC = 3000000.00 (sin suspension, sin FSP); dias 1-2 empleador
        # 66.67% = 133340.00; dia 3 EPS 66.67% = 66670.00 (informativo, no suma).
        eventos_incapacidad_empleador = [
            item for item in resultado.items if item.balance.event_type == "INCAPACIDAD_EMPLEADOR"
        ]
        assert eventos_incapacidad_empleador[0].capital_base >= Decimal("133340.00")
        # P2 del despacho: el porcentaje de la etiqueta usa coma decimal y espacio duro.
        etiquetas = " ".join(item.concept for item in eventos_incapacidad_empleador)
        assert "66,67\u00a0%" in etiquetas
        assert "66.67" not in etiquetas

    def test_incapacidad_comun_con_ibc_bajo_el_minimo_usa_el_piso_del_smmlv_del_anio(self):
        from database.models import EventoLaboral, TipoEventoLaboral

        # Piso: se usa el SMMLV del año de la fecha final de la incapacidad (2025: 1.423.500).
        obligacion = _obligacion_laboral(
            salario=Decimal("1000000.00"),
            fecha_inicio=date(2025, 1, 1),
            fecha_fin=date(2025, 12, 31),
            fecha_pago_total=date(2025, 12, 31),
        )
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"
        obligacion.eventos_laborales = [
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
                fecha_inicio=date(2025, 5, 1),
                fecha_fin=date(2025, 5, 3),  # 2 dias
            )
        ]

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 31)
        )

        empleador = [
            item for item in resultado.items if item.balance.event_type == "INCAPACIDAD_EMPLEADOR"
        ]
        # 1.423.500 / 30 * 2 dias = 94.900,00 (antes: 1.000.000 / 30 * 0,6667 * 2 = 44.446,67)
        assert sum(item.capital_base for item in empleador) == Decimal("94900.00")

    def test_incapacidad_laboral_no_agrega_nada_a_la_deuda_pero_deja_traza(self):
        from database.models import EventoLaboral, TipoEventoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"
        obligacion.eventos_laborales = [
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_LABORAL,
                fecha_inicio=date(2020, 5, 1),
                fecha_fin=date(2020, 5, 11),  # 10 dias
            )
        ]

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "INCAPACIDAD_INFORMATIVA" in tipos_evento
        assert "INCAPACIDAD_EMPLEADOR" not in tipos_evento

    def test_suspension_excluye_arl_de_esos_dias_y_deja_traza(self):
        from database.models import EventoLaboral, MotivoSuspension, TipoEventoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"
        obligacion.eventos_laborales = [
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.SUSPENSION,
                fecha_inicio=date(2020, 3, 1),
                fecha_fin=date(2020, 3, 31),  # 30 dias
                motivo_suspension=MotivoSuspension.HUELGA,
            )
        ]

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "SUSPENSION_INFORMATIVA" in tipos_evento
        assert "COTIZACION_ARL" in tipos_evento
        eventos_arl = [
            item for item in resultado.items if item.balance.event_type == "COTIZACION_ARL"
        ]
        # dias_trabajados=365, dias_suspension=30: arl = 3000000*0.00522*(365-30)/30
        assert eventos_arl[0].capital_base > Decimal("0.00")

    def test_suspension_e_incapacidad_combinadas_en_el_mismo_contrato(self):
        from database.models import EventoLaboral, MotivoSuspension, TipoEventoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"
        obligacion.eventos_laborales = [
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.SUSPENSION,
                fecha_inicio=date(2020, 3, 1),
                fecha_fin=date(2020, 3, 31),
                motivo_suspension=MotivoSuspension.HUELGA,
            ),
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
                fecha_inicio=date(2020, 5, 1),
                fecha_fin=date(2020, 5, 4),
            ),
        ]

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "SUSPENSION_INFORMATIVA" in tipos_evento
        assert "INCAPACIDAD_EMPLEADOR" in tipos_evento
        assert "INCAPACIDAD_INFORMATIVA" in tipos_evento
        assert "COTIZACION_ARL" in tipos_evento

    def test_mora_fase2_no_incluye_cotizaciones_de_seguridad_social_en_la_base(self):
        # Regresion: con incluir_seguridad_social=True y retardo suficiente
        # para cruzar a fase 2 del Art. 65 CST, la base de la indemnizacion
        # moratoria (monto_adeudado) debe seguir siendo solo prestaciones
        # sociales -- NO debe incluir las cotizaciones de seguridad social no
        # pagadas (esas tienen consecuencias legales separadas, fuera de
        # alcance de este sprint).
        obligacion = _obligacion_laboral()
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"
        fecha_corte = obligacion.fecha_fin + timedelta(days=800)

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
        )

        monto_prestaciones = Decimal("7860000.00")
        mora_esperada = MoratoryIndemnityCalculator.calcular(
            salario_mensual=obligacion.valor,
            monto_adeudado=monto_prestaciones,
            fecha_terminacion=obligacion.fecha_fin,
            fecha_pago_o_corte=fecha_corte,
        )
        assert mora_esperada.dias_fase2 > 0

        # prestaciones (7860000.00, Sprint 30: dias_trabajados_prestaciones=
        # 360, base comercial) + cotizaciones (pension+salud+arl sobre 365
        # dias reales, IBC 3000000.00, nivel I, sin suspension/FSP -- mismo
        # valor que test_incluir_seguridad_social_agrega_cotizaciones_a_la_
        # deuda) + mora calculada SOLO sobre prestaciones (el fix, sin
        # relacion con el Sprint 30).
        monto_prestaciones_y_cotizaciones = Decimal("18453030.00")
        assert (
            resultado.final_balance().principal
            == monto_prestaciones_y_cotizaciones + mora_esperada.total
        )

        # Si la mora hubiera usado (bug) prestaciones+cotizaciones como base,
        # el total de la mora seria mayor -- confirma que el fix realmente
        # cambia el resultado y no es una coincidencia numerica.
        mora_con_bug = MoratoryIndemnityCalculator.calcular(
            salario_mensual=obligacion.valor,
            monto_adeudado=monto_prestaciones_y_cotizaciones,
            fecha_terminacion=obligacion.fecha_fin,
            fecha_pago_o_corte=fecha_corte,
        )
        assert mora_con_bug.total > mora_esperada.total

    def test_cotizacion_pension_expone_label_amigable_como_concept(self):
        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        eventos_pension = [
            item for item in resultado.items if item.balance.event_type == "COTIZACION_PENSION"
        ]
        assert len(eventos_pension) == 1
        assert "COTIZACION_PENSION" not in eventos_pension[0].concept
        assert "Pension" in eventos_pension[0].concept

    def test_eventos_laborales_sin_incluir_seguridad_social_lanza_value_error(self):
        from database.models import EventoLaboral, TipoEventoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        # incluir_seguridad_social queda en su default (False) a proposito.
        obligacion.eventos_laborales = [
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
                fecha_inicio=date(2020, 5, 1),
                fecha_fin=date(2020, 5, 4),
            )
        ]

        with pytest.raises(ValueError):
            LaboralStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
            )

    def test_evento_laboral_con_fecha_fuera_del_contrato_lanza_value_error(self):
        from database.models import EventoLaboral, TipoEventoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"
        obligacion.eventos_laborales = [
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
                fecha_inicio=date(2021, 1, 1),
                fecha_fin=date(2021, 1, 5),  # posterior a fecha_fin del contrato (2020-12-31)
            )
        ]

        with pytest.raises(ValueError):
            LaboralStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
            )

    def test_evento_laboral_con_fecha_inicio_anterior_al_contrato_lanza_value_error(self):
        from database.models import EventoLaboral, TipoEventoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"
        obligacion.eventos_laborales = [
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
                fecha_inicio=date(2019, 12, 20),
                fecha_fin=date(2019, 12, 25),  # anterior a fecha_inicio del contrato (2020-01-01)
            )
        ]

        with pytest.raises(ValueError):
            LaboralStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
            )

    def test_dos_eventos_laborales_solapados_lanza_value_error(self):
        from database.models import EventoLaboral, TipoEventoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"
        obligacion.eventos_laborales = [
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
                fecha_inicio=date(2020, 5, 1),
                fecha_fin=date(2020, 5, 10),
            ),
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
                fecha_inicio=date(2020, 5, 5),
                fecha_fin=date(2020, 5, 15),  # se solapa con el anterior (5/5 - 5/10)
            ),
        ]

        with pytest.raises(ValueError):
            LaboralStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
            )

    def test_eventos_laborales_consecutivos_no_solapados_no_lanza_error(self):
        from database.models import EventoLaboral, TipoEventoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"
        obligacion.eventos_laborales = [
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
                fecha_inicio=date(2020, 5, 1),
                fecha_fin=date(2020, 5, 10),
            ),
            EventoLaboral(
                obligacion_id=1,
                tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
                fecha_inicio=date(2020, 5, 10),
                fecha_fin=date(
                    2020, 5, 15
                ),  # empieza justo cuando termina el anterior, no se solapa
            ),
        ]

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        assert resultado is not None  # no lanza error

    def test_laboral_genera_evento_de_costas_si_esta_configurado(self):
        from app.engine.costs.agencias_en_derecho import (
            Instancia,
            TipoProceso,
            calcular_agencias_en_derecho,
        )
        from app.engine.temporal.schedulers.labor import LaborScheduler

        # _obligacion_laboral no acepta 'valor' como parametro (usa 'salario'), y
        # LaboralStrategy genera varios eventos ademas de costas (cesantias,
        # prima, vacaciones) -- final_balance().principal mezclaria todo. Se aisla
        # el monto de costas comparando el saldo de costas justo antes y justo
        # despues del item de costas (antes del Sprint 79 se usaba capital_base).
        # Nota: COSTAS_PROCESALES se fecha en obligacion.fecha_origen (=
        # fecha_inicio), anterior a fecha_fin (fecha de cesantias/prima/
        # vacaciones) -- por eso siempre ordena de primero (indice 0) y la
        # rama "capital_previo" con indice_costas > 0 no se ejercita en este
        # caso particular; se deja la forma generica (delta entre item actual
        # y el anterior) porque es la misma tecnica usada en las demas
        # strategies y sigue siendo correcta (capital_previo = 0.00 cuando
        # costas es el primer item).
        obligacion = _obligacion_laboral(
            salario=Decimal("123500000.00"),
            fecha_inicio=date(2024, 1, 1),
            fecha_fin=date(2024, 6, 1),
        )
        obligacion.costas_tipo_proceso = "declarativo_general"
        obligacion.costas_instancia = "primera"

        resultado = LaboralStrategy().liquidar([obligacion], [], fecha_corte=obligacion.fecha_fin)

        tipos_evento = [item.balance.event_type for item in resultado.items]
        assert "COSTAS_PROCESALES" in tipos_evento
        indice_costas = tipos_evento.index("COSTAS_PROCESALES")
        # Sprint 79: las costas ya no entran en capital_base (no generan interes),
        # viven en balance.debt.costas -- se aisla el monto con el mismo delta
        # (fila de costas menos la anterior) sobre ese componente.
        costas_previas = (
            resultado.items[indice_costas - 1].balance.debt.costas
            if indice_costas > 0
            else Decimal("0.00")
        )
        monto_costas = resultado.items[indice_costas].balance.debt.costas - costas_previas
        assert resultado.items[indice_costas].capital_base == (
            resultado.items[indice_costas - 1].capital_base
            if indice_costas > 0
            else Decimal("0.00")
        )

        # La base de costas es monto_prestaciones (cesantias + intereses +
        # prima + vacaciones para todo el contrato), NO obligacion.valor (que
        # es solo el salario mensual) -- ver LaboralStrategy.liquidar. Se
        # recalcula aqui, de forma independiente, con el mismo LaborScheduler
        # que usa produccion, para no depender de una constante "magica" sin
        # trazabilidad. dias_trabajados usa la misma formula comercial de
        # 360 dias que produccion (Sprint 30) -- ver CalendarUtils.
        # dias_comerciales_360.
        from app.engine.temporal.calendar import CalendarUtils

        dias_trabajados = CalendarUtils.dias_comerciales_360(
            obligacion.fecha_inicio, obligacion.fecha_fin
        )
        eventos_prestaciones = LaborScheduler(
            salario_base=obligacion.valor,
            dias_trabajados=dias_trabajados,
            fecha_liquidacion=obligacion.fecha_fin,
        ).generate()
        monto_prestaciones = sum(
            (e.payload["amount"] for e in eventos_prestaciones), Decimal("0.00")
        )
        assert monto_prestaciones == Decimal("132110808.78")

        # fecha_origen (= fecha_inicio) 2024-01-01 -> SMLMV 2024 = 1.300.000,00
        # -> declarativo_general / primera instancia, tier MENOR cuantia
        # (52.000.000-195.000.000): interpolacion lineal Paragrafo 3 art. 3
        # (Acuerdo PSAA16-10554) da porcentaje = ~6.6387% ->
        # 132.110.808,78 * ese % = 8.770.449,94 -- verificado tambien llamando
        # calcular_agencias_en_derecho directamente con pretensiones_reconocidas
        # = monto_prestaciones.
        assert monto_costas == Decimal("8770449.94")
        assert monto_costas == calcular_agencias_en_derecho(
            tipo_proceso=TipoProceso("declarativo_general"),
            instancia=Instancia("primera"),
            pretensiones_reconocidas=monto_prestaciones,
            fecha_radicacion=obligacion.fecha_inicio,
        )

    def test_costas_procesales_no_afecta_la_indemnizacion_moratoria(self):
        # Regresion critica: costas procesales debe aparecer como evento
        # independiente, pero NUNCA debe alimentar monto_adeudado (la base del
        # Art. 65 CST para SANCION_MORATORIA) -- ver LaboralStrategy.liquidar,
        # donde monto_prestaciones se captura en un Decimal ANTES de appendear
        # el evento de costas a `eventos`. Si costas se hubiera insertado antes
        # de esa linea (bug), monto_adeudado incluiria costas y la mora
        # calculada seria mayor -- PERO SOLO en fase 2 (dias_retardo > 720):
        # fase 1 (Art. 65 CST) es "un dia de salario por cada dia de retardo",
        # no usa monto_adeudado en absoluto (ver MoratoryIndemnityCalculator.
        # calcular), asi que un escenario de solo fase 1 no detectaria este
        # bug. Se usa el mismo patron de
        # test_mora_fase2_no_incluye_cotizaciones_de_seguridad_social_en_la_base
        # (retardo de 800 dias, cruza a fase 2) para que la comparacion sea
        # realmente sensible al bug.
        #
        # Se corre el mismo escenario (mismo salario, mismas fechas, mora
        # fase 2) dos veces -- una sin costas configuradas y otra con -- y se
        # compara el monto exacto de SANCION_MORATORIA (aislado via delta de
        # capital_base, igual tecnica que para costas arriba) entre ambas
        # corridas: deben ser identicos.
        def _liquidar_y_aislar_mora(con_costas: bool) -> Decimal:
            # fecha_fin=2024-05-01 (en vez de 2024-06-01, usado en el test de
            # costas de arriba) para que fecha_fin + 800 dias (2026-07-10)
            # siga cayendo dentro de los tramos IBC/Usura sembrados por la
            # fixture (hasta 2026-07-31) -- con 2024-06-01 el retardo de 800
            # dias cae en 2026-08, fuera de rango, y ademas monto_prestaciones
            # (105.448.531,01 para este contrato mas corto) debe seguir
            # cayendo en el tier MENOR cuantia de declarativo_general/primera
            # (52M-195M) para que costas se pueda calcular sin
            # TarifaNoDisponibleError (el acuerdo no tiene tarifa para tier
            # MINIMA en primera instancia -- las cuantias minimas se tramitan
            # en unica instancia, no en dos instancias).
            obligacion = _obligacion_laboral(
                salario=Decimal("123500000.00"),
                fecha_inicio=date(2024, 1, 1),
                fecha_fin=date(2024, 5, 1),
            )
            if con_costas:
                obligacion.costas_tipo_proceso = "declarativo_general"
                obligacion.costas_instancia = "primera"
            # 800 dias de retardo: cruza a fase 2 (limite fase 1 = 720 dias),
            # donde monto_adeudado si entra en el calculo de intereses.
            fecha_corte = obligacion.fecha_fin + timedelta(days=800)

            resultado = LaboralStrategy().liquidar([obligacion], [], fecha_corte=fecha_corte)

            tipos_evento = [item.balance.event_type for item in resultado.items]
            assert "SANCION_MORATORIA" in tipos_evento
            if con_costas:
                assert "COSTAS_PROCESALES" in tipos_evento
            indice_mora = tipos_evento.index("SANCION_MORATORIA")
            capital_previo = (
                resultado.items[indice_mora - 1].capital_base
                if indice_mora > 0
                else Decimal("0.00")
            )
            return resultado.items[indice_mora].capital_base - capital_previo

        monto_mora_sin_costas = _liquidar_y_aislar_mora(con_costas=False)
        monto_mora_con_costas = _liquidar_y_aislar_mora(con_costas=True)

        assert monto_mora_sin_costas > Decimal("0.00")  # sanity: la mora si se disparo
        assert monto_mora_con_costas == monto_mora_sin_costas

    def test_es_smmlv_resuelve_el_valor_desde_el_smlmv_del_anio_del_contrato(self):
        # Sprint 44, punto 1: con es_smmlv=True, LaboralStrategy debe ignorar
        # el 'valor' capturado a mano (aqui deliberadamente distinto del SMLMV
        # real, para que el test detecte si el override no se aplico) y
        # resolver el salario base desde get_smlmv_for_year(fecha_origen.year)
        # -- _SMLMV_POR_ANIO[2020] = 877803.00 (sembrado por la fixture
        # autouse de este archivo).
        obligacion = _obligacion_laboral(
            salario=Decimal("1.00"),
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
        )
        obligacion.es_smmlv = True

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        assert obligacion.valor == Decimal("877803.00")
        # cesantias (salario) + intereses cesantias (12% del salario) +
        # prima (salario, sumando junio+diciembre) + vacaciones (salario/2),
        # sobre el SMLMV resuelto, no sobre 1.00 -- misma proporcion
        # (multiplicador 2.62) que test_liquida_sin_mora_si_se_pago_el_mismo_dia_de_terminacion
        # verifica para un salario de 3000000.00 (7860000.00 = 3000000.00 * 2.62).
        # 877.803 < 2 SMMLV: suma ademas el auxilio de transporte 2020 (102.854) en
        # cesantias, sus intereses y prima (x 2,12): 2.299.843,86 + 218.050,48.
        assert resultado.final_balance().principal == Decimal("2517894.34")

    def test_es_smmlv_false_conserva_el_valor_digitado(self):
        obligacion = _obligacion_laboral(
            salario=Decimal("3000000.00"),
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
        )
        obligacion.es_smmlv = False

        LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        assert obligacion.valor == Decimal("3000000.00")

    def test_descuento_laboral_reduce_el_neto_adeudado(self):
        from database.models import DescuentoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.descuentos_laborales = [
            DescuentoLaboral(
                id=1,
                obligacion_id=1,
                fecha=date(2021, 1, 15),
                monto=Decimal("1000000.00"),
                es_legal=True,
                motivo="Prestamo cooperativa",
            )
        ]

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        assert resultado.total_payments_applied() == Decimal("1000000.00")
        assert resultado.final_balance().total() == Decimal("7860000.00") - Decimal("1000000.00")

    def test_descuento_laboral_aparece_en_el_reporte_con_etiqueta_propia(self):
        from database.models import DescuentoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.descuentos_laborales = [
            DescuentoLaboral(
                id=1,
                obligacion_id=1,
                fecha=date(2021, 1, 15),
                monto=Decimal("1000000.00"),
                es_legal=True,
                motivo="Prestamo cooperativa",
            )
        ]

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        conceptos = [item.concept for item in resultado.items]
        coincidencias = [c for c in conceptos if "Descuento" in c]
        assert len(coincidencias) == 1
        assert "legal" in coincidencias[0].lower()
        assert "Prestamo cooperativa" in coincidencias[0]

    def test_descuento_laboral_ilegal_tambien_reduce_el_neto_y_se_marca_distinto(self):
        # es_legal es metadata descriptiva para el reporte (para que el
        # abogado distinga un descuento autorizado de uno que no lo fue) --
        # no cambia el calculo: ambos reutilizan el mismo mecanismo de
        # pagos/allocation ya existente (ver LaboralStrategy.liquidar).
        from database.models import DescuentoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.descuentos_laborales = [
            DescuentoLaboral(
                id=1,
                obligacion_id=1,
                fecha=date(2021, 1, 15),
                monto=Decimal("500000.00"),
                es_legal=False,
                motivo=None,
            )
        ]

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        assert resultado.total_payments_applied() == Decimal("500000.00")
        conceptos = [item.concept for item in resultado.items]
        coincidencias = [c for c in conceptos if "Descuento" in c]
        assert len(coincidencias) == 1
        assert "ilegal" in coincidencias[0].lower()

    def test_varios_descuentos_laborales_se_suman(self):
        from database.models import DescuentoLaboral

        obligacion = _obligacion_laboral(fecha_pago_total=date(2020, 12, 31))
        obligacion.descuentos_laborales = [
            DescuentoLaboral(
                id=1,
                obligacion_id=1,
                fecha=date(2021, 1, 15),
                monto=Decimal("500000.00"),
                es_legal=True,
            ),
            DescuentoLaboral(
                id=2,
                obligacion_id=1,
                fecha=date(2021, 2, 1),
                monto=Decimal("300000.00"),
                es_legal=True,
            ),
        ]

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        assert resultado.total_payments_applied() == Decimal("800000.00")

    def test_despido_injustificado_indefinido_agrega_evento_indemnizacion_despido(self):
        # 2020-01-01 a 2020-12-31 (360 dias comerciales, 1 año exacto) -- regimen
        # post-Ley 50/1990 (fecha_ingreso posterior al corte 1991-01-01): 30 dias
        # flat (ver DismissalIndemnityCalculator).
        obligacion = _obligacion_laboral(
            fecha_pago_total=date(2020, 12, 31), despido_injustificado=True
        )

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "INDEMNIZACION_DESPIDO" in tipos_evento
        salario_diario = obligacion.valor / Decimal("30")
        indemnizacion_esperada = (salario_diario * Decimal("30")).quantize(Decimal("0.01"))
        # 7860000.00 = prestaciones (ver test de mas arriba) + la indemnizacion.
        esperado = Decimal("7860000.00") + indemnizacion_esperada
        assert resultado.final_balance().principal == esperado

    def test_despido_con_justa_causa_no_agrega_evento_indemnizacion_despido(self):
        obligacion = _obligacion_laboral(
            fecha_pago_total=date(2020, 12, 31), despido_injustificado=False
        )

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "INDEMNIZACION_DESPIDO" not in tipos_evento

    def test_despido_injustificado_coexiste_con_sancion_moratoria(self):
        # Sin pago (mora, fase 1) y despido injustificado a la vez -- el sprint
        # confirma que son conceptos compatibles, ninguno excluye al otro (ver
        # docs/despacho/Preguntas-Para-Abogado-Abiertas.md, Sprint 92): ambos eventos
        # deben coexistir en el mismo expediente.
        obligacion = _obligacion_laboral(fecha_pago_total=None, despido_injustificado=True)

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 1, 30)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "SANCION_MORATORIA" in tipos_evento
        assert "INDEMNIZACION_DESPIDO" in tipos_evento

    def test_despido_injustificado_termino_fijo_usa_fecha_fin_pactada(self):
        obligacion = _obligacion_laboral(
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 6, 1),
            fecha_pago_total=date(2020, 6, 1),
            despido_injustificado=True,
            tipo_contrato_laboral=TipoContratoLaboral.FIJO,
            fecha_fin_pactada=date(2021, 1, 1),
        )

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "INDEMNIZACION_DESPIDO" in tipos_evento
        esperado = DismissalIndemnityCalculator.calcular(
            tipo_contrato=TipoContratoLaboral.FIJO,
            salario_mensual=obligacion.valor,
            fecha_ingreso=obligacion.fecha_inicio,
            fecha_terminacion=obligacion.fecha_fin,
            despido_injustificado=True,
            smlmv_mensual=Decimal("877803.00"),  # SMLMV 2020
            fecha_fin_pactada=obligacion.fecha_fin_pactada,
        )
        assert esperado.total > Decimal("0.00")

    def test_despido_injustificado_termino_fijo_sin_fecha_fin_pactada_lanza_value_error(self):
        obligacion = _obligacion_laboral(
            despido_injustificado=True,
            tipo_contrato_laboral=TipoContratoLaboral.FIJO,
            fecha_fin_pactada=None,
        )

        with pytest.raises(ValueError, match="fecha_fin_pactada"):
            LaboralStrategy().liquidar(
                obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
            )

    def test_despido_injustificado_salario_10_smmlv_usa_tabla_ley_789_2002(self):
        # SMLMV 2020 = 877803.00 -> 10 SMMLV = 8778030.00. Formula confirmada
        # por el despacho (Sprint 92, 22/08/2026): 20 dias primer año + 15
        # dias/año subsiguiente para salario >= 10 SMMLV con ingreso posterior
        # al 27/12/2002 (aqui, 2020-01-01) -- ya no es un regimen no soportado.
        obligacion = _obligacion_laboral(
            salario=Decimal("9000000.00"),
            fecha_pago_total=date(2020, 12, 31),
            despido_injustificado=True,
        )

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=date(2021, 6, 1)
        )

        tipos_evento = {item.balance.event_type for item in resultado.items}
        assert "INDEMNIZACION_DESPIDO" in tipos_evento
        salario_diario = obligacion.valor / Decimal("30")
        indemnizacion_esperada = (salario_diario * Decimal("20")).quantize(Decimal("0.01"))
        assert indemnizacion_esperada == Decimal("6000000.00")

    def test_salario_diario_convierte_a_mensual_y_liquida_prestaciones_sobre_ese_valor(self):
        # Sprint 96 (respuesta del despacho, 22/08/2026): "no existe
        # diferencia algebraica en las formulas" -- se reutiliza
        # LaborScheduler sobre la base convertida. 100.000/dia x 7 dias/semana
        # equivale exactamente a 3.000.000,00/mes (mismo caso ya verificado en
        # test_liquida_sin_mora_si_se_pago_el_mismo_dia_de_terminacion:
        # 3000000 * 2.62 = 7860000.00).
        obligacion = _obligacion_laboral(
            salario=Decimal("1.00"),  # distinto, para detectar si no se sobreescribe
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
        )
        obligacion.salario_diario = Decimal("100000.00")
        obligacion.dias_laborados_semana = 7

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        assert obligacion.valor == Decimal("3000000.00")
        assert resultado.final_balance().principal == Decimal("7860000.00")

    def test_seguridad_social_domestico_usa_ibc_minimo_1_smmlv_no_el_salario_proporcional(self):
        # Sprint 96 (respuesta del despacho, 22/08/2026):
        # IBC_Seguridad_Social = max(Salario_Proporcional, 1_SMMLV) -- solo
        # para la base de cotizacion, NO para las prestaciones sociales
        # (cesantias/prima/vacaciones), que siguen usando el salario
        # proporcional real, sin piso.
        from app.engine.labor.salario_domestico import salario_diario_a_mensual
        from app.engine.labor.seguridad_social import SeguridadSocialCalculator
        from app.engine.temporal.schedulers.labor import LaborScheduler

        obligacion = _obligacion_laboral(
            salario=Decimal("1.00"),
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
        )
        obligacion.salario_diario = Decimal("50000.00")
        obligacion.dias_laborados_semana = 3
        obligacion.incluir_seguridad_social = True
        obligacion.nivel_riesgo_arl = "I"

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        salario_proporcional = salario_diario_a_mensual(Decimal("50000.00"), Decimal("3"))
        assert salario_proporcional == Decimal("642857.14")
        smlmv_2020 = Decimal("877803.00")
        assert salario_proporcional < smlmv_2020  # confirma que el piso SI aplica aqui

        # Prestaciones sobre el salario proporcional REAL (sin piso). Sprint 96
        # (seguimiento): 642.857,14 <= 2 SMMLV 2020 (1.755.606), asi que
        # cesantias/prima incluyen ademas el auxilio de transporte proporcional:
        # 102.854 x 3 / 7 = 44.080,29.
        eventos_prestaciones = LaborScheduler(
            salario_base=salario_proporcional,
            dias_trabajados=360,
            fecha_liquidacion=obligacion.fecha_fin,
            auxilio_transporte=Decimal("44080.29"),
        ).generate()
        monto_prestaciones = sum(
            (e.payload["amount"] for e in eventos_prestaciones), Decimal("0.00")
        )

        # Cotizaciones sobre el IBC con piso de 1 SMMLV (877803.00, no
        # 642857.14).
        cotizaciones = SeguridadSocialCalculator.calcular(
            salario_base=smlmv_2020,
            dias_trabajados=365,
            dias_suspension=0,
            nivel_riesgo_arl="I",
            fecha_referencia=obligacion.fecha_fin,
        )
        monto_cotizaciones = (
            cotizaciones.monto_pension + cotizaciones.monto_salud + cotizaciones.monto_arl
        )

        assert resultado.final_balance().principal == monto_prestaciones + monto_cotizaciones

    def test_salario_diario_hasta_2_smmlv_suma_auxilio_transporte_a_cesantias_y_prima(self):
        # Sprint 96 (seguimiento), respuesta del despacho (23/08/2026):
        # auxilio = (Auxilio_Mensual / 30) x Dias_Trabajados_en_el_mes, solo si
        # el salario es de hasta 2 SMMLV, y forma parte de la base de
        # cesantias y prima de servicios.
        # Calculo a mano (contrato 2020, 360 dias comerciales):
        #   salario  = 50.000 x 3 / 7 x 30          = 642.857,14 (<= 2 x 877.803)
        #   dias mes = 3 / 7 x 30                   = 12,857142...
        #   auxilio  = 102.854 / 30 x 12,857142...  =  44.080,29
        #   base cesantias/prima = 642.857,14 + 44.080,29 = 686.937,43
        #   cesantias  = 686.937,43
        #   intereses  = 686.937,43 x 0,12          =  82.432,49
        #   prima x 2  = 686.937,43 / 2 = 343.468,715 -> 343.468,72 c/u
        #   vacaciones = 642.857,14 / 2 (sin auxilio) = 321.428,57
        #   total = 686.937,43 + 82.432,49 + 686.937,44 + 321.428,57 = 1.777.735,93
        obligacion = _obligacion_laboral(
            salario=Decimal("1.00"),
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
        )
        obligacion.salario_diario = Decimal("50000.00")
        obligacion.dias_laborados_semana = 3

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        assert obligacion.valor == Decimal("642857.14")
        assert resultado.final_balance().principal == Decimal("1777735.93")
        assert resultado.alertas == []
        conceptos = [item.concept for item in resultado.items]
        assert any("auxilio de transporte $44.080,29" in c for c in conceptos)

    def test_salario_diario_por_encima_de_2_smmlv_no_suma_auxilio_transporte(self):
        # 100.000 x 7 / 7 x 30 = 3.000.000 > 2 x 877.803 = 1.755.606 (2020):
        # sin auxilio, mismo total que un salario mensual de 3.000.000
        # (3.000.000 x 2,62 = 7.860.000,00).
        obligacion = _obligacion_laboral(
            salario=Decimal("1.00"),
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
        )
        obligacion.salario_diario = Decimal("100000.00")
        obligacion.dias_laborados_semana = 7

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        assert resultado.final_balance().principal == Decimal("7860000.00")
        assert not any("auxilio" in item.concept for item in resultado.items)

    def test_salario_mensual_hasta_2_smmlv_suma_auxilio_transporte(self):
        # Respuesta del despacho (27/11/2026, Sprint 122 P2 b): el auxilio aplica
        # tambien a salario mensual; "el derecho depende de ganar hasta 2 SMMLV, no
        # de como se pacte el pago". Mes completo: auxilio 2020 = 102.854 entero.
        # 1.000.000 x 2,62 = 2.620.000,00; el auxilio suma 102.854 x 2,12 (cesantias +
        # intereses 12 % + prima) = 218.050,48 -> 2.838.050,48 (vacaciones sin auxilio).
        obligacion = _obligacion_laboral(
            salario=Decimal("1000000.00"),
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
        )

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        assert resultado.final_balance().principal == Decimal("2838050.48")

    def test_salario_mensual_por_encima_de_2_smmlv_no_suma_auxilio_transporte(self):
        # 3.000.000 > 2 x 877.803: sin auxilio (misma cifra de siempre).
        obligacion = _obligacion_laboral(
            salario=Decimal("3000000.00"),
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
        )

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        assert resultado.final_balance().principal == Decimal("7860000.00")

    def test_auxilio_tope_devengado_por_defecto_alerta_la_lectura_de_tiempo_completo(self):
        # 2026: SMMLV 1.750.905 (2 SMMLV = 3.501.810), auxilio 249.095.
        # Salario diario 150.000 x 3 dias/semana: devengado 1.928.571,43 (<= tope),
        # tiempo completo 150.000 x 30 = 4.500.000 (> tope). Por defecto causa auxilio
        # 249.095 x 3 / 7 = 106.755,00 y avisa de la lectura alterna.
        obligacion = _obligacion_laboral(
            salario=Decimal("1.00"),
            fecha_inicio=date(2026, 1, 1),
            fecha_fin=date(2026, 12, 31),
        )
        obligacion.salario_diario = Decimal("150000.00")
        obligacion.dias_laborados_semana = 3

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        assert any("106.755,00" in i.concept for i in resultado.items)
        assert any("lectura alternativa por tiempo completo" in a for a in resultado.alertas)

    def test_auxilio_tope_tiempo_completo_no_causa_auxilio_y_alerta(self):
        obligacion = _obligacion_laboral(
            salario=Decimal("1.00"),
            fecha_inicio=date(2026, 1, 1),
            fecha_fin=date(2026, 12, 31),
        )
        obligacion.salario_diario = Decimal("150000.00")
        obligacion.dias_laborados_semana = 3
        obligacion.tope_auxilio_base = "TIEMPO_COMPLETO"

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        assert not any("auxilio de transporte" in i.concept for i in resultado.items)
        assert any("lectura alternativa por salario devengado" in a for a in resultado.alertas)

    def test_salario_diario_sin_auxilio_configurado_para_el_anio_alerta_y_no_lo_suma(self):
        # AUXILIO_TRANSPORTE se siembra 2010-2026: para un contrato que termina
        # en 2005 no hay valor -> alerta NO bloqueante y prestaciones sin auxilio.
        #   salario = 20.000 x 3 / 7 x 30 = 257.142,86 (<= 2 x 381.500)
        #   cesantias 257.142,86 + intereses 30.857,14 + prima 2 x 128.571,43
        #   + vacaciones 128.571,43 = 673.714,29
        obligacion = _obligacion_laboral(
            salario=Decimal("1.00"),
            fecha_inicio=date(2005, 1, 1),
            fecha_fin=date(2005, 12, 31),
        )
        obligacion.salario_diario = Decimal("20000.00")
        obligacion.dias_laborados_semana = 3

        resultado = LaboralStrategy().liquidar(
            obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
        )

        assert resultado.final_balance().principal == Decimal("673714.29")
        assert len(resultado.alertas) == 1
        assert "auxilio de transporte" in resultado.alertas[0].lower()


def test_laboral_marca_obligacion_prescrita_sin_cambiar_el_total():
    obligacion = _obligacion_laboral(fecha_inicio=date(2010, 1, 1), fecha_fin=date(2010, 12, 31))
    fecha_corte = date(2026, 1, 1)

    referencia = LaboralStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )
    assert all(not item.prescrita for item in referencia.items)

    _sembrar_prescripcion_ejecutiva()
    marcado = LaboralStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )

    assert any(item.prescrita for item in marcado.items)
    assert marcado.final_balance() == referencia.final_balance()


def test_salario_integral_bajo_el_piso_de_13_smmlv_avisa_sin_cambiar_el_total():
    # SMMLV 2025 = 1.423.500 -> piso 10 x 1.423.500 + 30 % = 18.505.500.
    base = _obligacion_laboral(
        salario=Decimal("15000000.00"),
        fecha_inicio=date(2025, 1, 1),
        fecha_fin=date(2025, 12, 31),
    )
    integral = _obligacion_laboral(
        salario=Decimal("15000000.00"),
        fecha_inicio=date(2025, 1, 1),
        fecha_fin=date(2025, 12, 31),
    )
    integral.salario_integral = True

    sin_marca = LaboralStrategy().liquidar(
        obligaciones=[base], abonos=[], fecha_corte=base.fecha_fin
    )
    con_marca = LaboralStrategy().liquidar(
        obligaciones=[integral], abonos=[], fecha_corte=integral.fecha_fin
    )

    assert con_marca.final_balance().principal == sin_marca.final_balance().principal
    assert not any("salario integral" in a for a in sin_marca.alertas)
    assert any("no alcanza el piso de 13 SMMLV" in a for a in con_marca.alertas)
    assert any("3505500.00" in a for a in con_marca.alertas)


def test_salario_integral_que_cumple_el_piso_no_genera_alerta():
    obligacion = _obligacion_laboral(
        salario=Decimal("18505500.00"),
        fecha_inicio=date(2025, 1, 1),
        fecha_fin=date(2025, 12, 31),
    )
    obligacion.salario_integral = True

    resultado = LaboralStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=obligacion.fecha_fin
    )

    assert not any("salario integral" in a for a in resultado.alertas)
