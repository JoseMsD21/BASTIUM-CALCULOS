"""Pruebas: laboral.

Partido de `tests/views/test_obligaciones.py` (reorganización de tests, 2026-12-08)."""

from datetime import date, datetime
from decimal import Decimal

import pytest

import database.session as session_module
from app.views.obligaciones import ObligacionFormDialog
from database.models import (
    AreaDerecho,
    Obligacion,
    TipoContratoLaboral,
    TipoObligacion,
    TipoReajusteAnual,
)
from tests.views.obligaciones.ayudas import (
    _expediente_de_prueba,
    _filas_con_etiqueta_huerfana,
)


def test_guarda_obligacion_laboral_con_fechas_de_contrato(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo == TipoObligacion.PUNTUAL
    assert guardada.fecha_inicio == date(2020, 1, 1)
    assert guardada.fecha_fin == date(2020, 12, 31)
    assert guardada.tasa_efectiva_anual == Decimal("0.00")
    assert guardada.pagada is False
    assert guardada.fecha_pago_total is None
    session.close()


def test_guarda_obligacion_laboral_marcada_como_pagada(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))
    dialog.check_pagada.setChecked(True)
    dialog.campo_fecha_pago_total.setDate(date(2021, 1, 15))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.pagada is True
    assert guardada.fecha_pago_total == date(2021, 1, 15)
    session.close()


def test_valor_cero_o_negativo_en_laboral_lanza_error(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("0.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_campos_laborales_visibles_para_area_laboral(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_fecha_fin.isVisible() is True
    assert dialog.check_pagada.isVisible() is True
    assert dialog.combo_tipo.isVisible() is False
    assert dialog.campo_tasa.isVisible() is False
    assert dialog.campo_valor.isVisible() is True


def test_campo_fecha_pago_total_solo_visible_si_pagada_marcada(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_fecha_pago_total.isVisible() is False
    dialog.check_pagada.setChecked(True)
    assert dialog.campo_fecha_pago_total.isVisible() is True
    dialog.check_pagada.setChecked(False)
    assert dialog.campo_fecha_pago_total.isVisible() is False


def test_guarda_obligacion_laboral_con_indexacion_ipc_marcada(qtbot, monkeypatch):
    # Sprint 43: _guardar_laboral() antes no pasaba aplica_indexacion_ipc en absoluto
    # (el checkbox estaba oculto para LABORAL) -- ahora debe persistirlo.
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))
    dialog.check_aplica_indexacion_ipc.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.aplica_indexacion_ipc is True
    session.close()


def test_guarda_obligacion_laboral_con_seguridad_social(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))
    dialog.check_incluir_seguridad_social.setChecked(True)
    dialog.combo_nivel_riesgo_arl.setCurrentIndex(0)  # "I"

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.incluir_seguridad_social is True
    assert guardada.nivel_riesgo_arl == "I"
    session.close()


def test_guarda_obligacion_laboral_sin_seguridad_social_por_defecto(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.incluir_seguridad_social is False
    assert guardada.nivel_riesgo_arl is None
    session.close()


def test_guarda_obligacion_laboral_con_despido_injustificado_indefinido(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))
    dialog.check_despido_injustificado.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.despido_injustificado is True
    assert guardada.tipo_contrato_laboral == TipoContratoLaboral.INDEFINIDO
    assert guardada.fecha_fin_pactada is None
    session.close()


def test_guarda_obligacion_laboral_sin_despido_injustificado_por_defecto(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.despido_injustificado is False
    assert guardada.tipo_contrato_laboral == TipoContratoLaboral.INDEFINIDO
    session.close()


def test_guarda_obligacion_laboral_termino_fijo_con_fecha_fin_pactada(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 6, 1))
    indice_fijo = dialog.combo_tipo_contrato_laboral.findData("FIJO")
    dialog.combo_tipo_contrato_laboral.setCurrentIndex(indice_fijo)
    dialog.check_despido_injustificado.setChecked(True)
    dialog.campo_fecha_fin_pactada.setDate(date(2021, 1, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo_contrato_laboral == TipoContratoLaboral.FIJO
    assert guardada.fecha_fin_pactada == date(2021, 1, 1)
    session.close()


def test_guarda_obligacion_laboral_fecha_fin_pactada_anterior_a_fecha_fin_lanza_error(
    qtbot, monkeypatch
):
    # Sprint 111 (regresion del Sprint 24): DismissalIndemnityCalculator ya
    # rechazaba fecha_fin_pactada <= fecha_terminacion, pero solo al liquidar
    # -- un error de captura (ej. año mal digitado) se guardaba sin aviso.
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 6, 1))
    indice_fijo = dialog.combo_tipo_contrato_laboral.findData("FIJO")
    dialog.combo_tipo_contrato_laboral.setCurrentIndex(indice_fijo)
    # Anterior a campo_fecha_fin (2020-06-01) -- el plazo pactado ya se habria
    # cumplido antes de la terminacion, sin tiempo restante que indemnizar.
    dialog.campo_fecha_fin_pactada.setDate(date(2020, 1, 1))

    with pytest.raises(ValueError, match="posterior a la fecha de fin"):
        dialog.guardar()


def test_guarda_obligacion_laboral_fecha_fin_pactada_igual_a_fecha_fin_lanza_error(
    qtbot, monkeypatch
):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 6, 1))
    indice_fijo = dialog.combo_tipo_contrato_laboral.findData("FIJO")
    dialog.combo_tipo_contrato_laboral.setCurrentIndex(indice_fijo)
    dialog.campo_fecha_fin_pactada.setDate(date(2020, 6, 1))  # == fecha_fin

    with pytest.raises(ValueError, match="posterior a la fecha de fin"):
        dialog.guardar()


def test_campo_fecha_fin_pactada_visible_solo_para_termino_fijo_u_obra_labor(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    indice_indefinido = dialog.combo_tipo_contrato_laboral.findData("INDEFINIDO")
    dialog.combo_tipo_contrato_laboral.setCurrentIndex(indice_indefinido)
    assert dialog.campo_fecha_fin_pactada.isVisible() is False

    indice_fijo = dialog.combo_tipo_contrato_laboral.findData("FIJO")
    dialog.combo_tipo_contrato_laboral.setCurrentIndex(indice_fijo)
    assert dialog.campo_fecha_fin_pactada.isVisible() is True

    indice_obra = dialog.combo_tipo_contrato_laboral.findData("OBRA_LABOR")
    dialog.combo_tipo_contrato_laboral.setCurrentIndex(indice_obra)
    assert dialog.campo_fecha_fin_pactada.isVisible() is True


def test_laboral_concepto_vacio_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("  ")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_laboral_fecha_inicio_contrato_posterior_a_fecha_de_corte_lanza_error(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(
        monkeypatch, area=AreaDerecho.LABORAL
    )  # corte = 2026-06-01

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2026, 7, 1))  # posterior al corte
    dialog.campo_fecha_fin.setDate(date(2026, 12, 31))

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_combo_nivel_riesgo_arl_visible_solo_si_checkbox_activo(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.combo_nivel_riesgo_arl.isVisible() is False
    dialog.check_incluir_seguridad_social.setChecked(True)
    assert dialog.combo_nivel_riesgo_arl.isVisible() is True


def test_campos_anatocismo_ocultos_para_area_laboral(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.check_anatocismo_demanda_judicial.isVisible() is False
    assert dialog.check_anatocismo_acuerdo.isVisible() is False
    assert dialog.campo_anatocismo_fecha_acuerdo.isVisible() is False


def test_grupo_datos_basicos_siempre_visible(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.grupo_datos_basicos.isVisible() is True


def test_campo_valor_se_oculta_al_marcar_es_smmlv_en_laboral(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_valor.isVisible() is True
    dialog.check_es_smmlv.setChecked(True)
    assert dialog.campo_valor.isVisible() is False
    dialog.check_es_smmlv.setChecked(False)
    assert dialog.campo_valor.isVisible() is True


def test_guarda_obligacion_laboral_con_es_smmlv_resuelve_el_valor(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    session = session_module.get_session()
    from database.models import ParametroLegal

    session.add(
        ParametroLegal(
            clave="SMLMV",
            valor=Decimal("1300000.00"),
            vigente_desde=date(2024, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=datetime.now(),
        )
    )
    session.commit()
    session.close()

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_fecha_origen.setDate(date(2024, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2024, 12, 31))
    dialog.check_es_smmlv.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.es_smmlv is True
    assert guardada.valor == Decimal("1300000.00")
    session.close()


def test_guarda_obligacion_laboral_sin_es_smmlv_por_defecto(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.es_smmlv is False
    session.close()


def test_campo_valor_se_oculta_al_marcar_salario_diario_en_laboral(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_valor.isVisible() is True
    assert dialog.campo_salario_diario.isVisible() is False
    assert dialog.campo_dias_laborados_semana.isVisible() is False

    dialog.check_salario_diario.setChecked(True)
    assert dialog.campo_valor.isVisible() is False
    assert dialog.campo_salario_diario.isVisible() is True
    assert dialog.campo_dias_laborados_semana.isVisible() is True

    dialog.check_salario_diario.setChecked(False)
    assert dialog.campo_valor.isVisible() is True
    assert dialog.campo_salario_diario.isVisible() is False
    assert dialog.campo_dias_laborados_semana.isVisible() is False


def test_guarda_obligacion_laboral_con_salario_diario_resuelve_el_valor_mensual(
    qtbot, monkeypatch
):
    # Formula de la plantilla L2A (Sprint 96): salario_diario x dias_laborados_semana / 7 x 30.
    # $50.000 x 3 / 7 x 30 = $642.857,142857... -> redondeado a $642.857,14.
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato domestico")
    dialog.campo_fecha_origen.setDate(date(2024, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2024, 12, 31))
    dialog.check_salario_diario.setChecked(True)
    dialog.campo_salario_diario.setText("50000.00")
    dialog.campo_dias_laborados_semana.setValue(3)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.salario_diario == Decimal("50000.00")
    assert guardada.dias_laborados_semana == 3
    assert guardada.valor == Decimal("642857.14")
    assert guardada.es_smmlv is False
    session.close()


def test_guarda_obligacion_laboral_sin_salario_diario_por_defecto(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.salario_diario is None
    assert guardada.dias_laborados_semana is None
    session.close()


def test_editar_obligacion_laboral_precarga_salario_diario(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog_crear = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog_crear)
    dialog_crear.campo_concepto.setText("Liquidacion de contrato domestico")
    dialog_crear.campo_fecha_origen.setDate(date(2024, 1, 1))
    dialog_crear.campo_fecha_fin.setDate(date(2024, 12, 31))
    dialog_crear.check_salario_diario.setChecked(True)
    dialog_crear.campo_salario_diario.setText("50000.00")
    dialog_crear.campo_dias_laborados_semana.setValue(3)
    obligacion_id = dialog_crear.guardar()

    dialog_editar = ObligacionFormDialog(
        expediente_id=expediente_id, area="LABORAL", obligacion_id=obligacion_id
    )
    qtbot.addWidget(dialog_editar)

    assert dialog_editar.check_salario_diario.isChecked() is True
    assert dialog_editar.campo_salario_diario.text() == "50000.00"
    assert dialog_editar.campo_dias_laborados_semana.value() == 3


def test_salario_diario_negativo_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato domestico")
    dialog.campo_fecha_origen.setDate(date(2024, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2024, 12, 31))
    dialog.check_salario_diario.setChecked(True)
    dialog.campo_salario_diario.setText("-50000.00")
    dialog.campo_dias_laborados_semana.setValue(3)

    with pytest.raises(ValueError):
        dialog.guardar()


def test_obligacion_id_precarga_fecha_de_pago_real_en_laboral(qtbot, monkeypatch):
    # Motivo original del hallazgo (Sprint 44): "fecha de pago real" quedaba
    # inaccesible una vez guardada la obligacion porque no habia forma de
    # editarla -- este test confirma que ahora se precarga correctamente.
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Liquidacion de contrato",
        categoria="LIQUIDACION_CONTRATO_LABORAL",
        fecha_origen=date(2020, 1, 1),
        valor=Decimal("3000000.00"),
        tasa_efectiva_anual=Decimal("0.00"),
        fecha_inicio=date(2020, 1, 1),
        fecha_fin=date(2020, 12, 31),
        pagada=True,
        fecha_pago_total=date(2021, 1, 15),
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(
        expediente_id=expediente_id,
        area="LABORAL",
        obligacion_id=obligacion_id,
    )
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.check_pagada.isChecked() is True
    assert dialog.campo_fecha_pago_total.isVisible() is True
    assert dialog.campo_fecha_pago_total.date().toPython() == date(2021, 1, 15)


def test_guardar_con_obligacion_id_laboral_actualiza_en_vez_de_crear_una_nueva(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Liquidacion de contrato",
        categoria="LIQUIDACION_CONTRATO_LABORAL",
        fecha_origen=date(2020, 1, 1),
        valor=Decimal("3000000.00"),
        tasa_efectiva_anual=Decimal("0.00"),
        fecha_inicio=date(2020, 1, 1),
        fecha_fin=date(2020, 12, 31),
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(
        expediente_id=expediente_id,
        area="LABORAL",
        obligacion_id=obligacion_id,
    )
    qtbot.addWidget(dialog)
    dialog.check_pagada.setChecked(True)
    dialog.campo_fecha_pago_total.setDate(date(2021, 2, 1))

    id_devuelto = dialog.guardar()

    assert id_devuelto == obligacion_id
    session = session_module.get_session()
    assert session.query(Obligacion).count() == 1
    actualizada = session.get(Obligacion, obligacion_id)
    assert actualizada.pagada is True
    assert actualizada.fecha_pago_total == date(2021, 2, 1)


def test_categoria_salarios_dejados_de_percibir_muestra_reajuste_y_oculta_despido(
    qtbot, monkeypatch
):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    # LIQUIDACION_CONTRATO_LABORAL (default): reajuste anual oculto, despido/
    # seguridad social visibles -- comportamiento identico a antes de este sprint.
    indice_finiquito = dialog.combo_categoria.findData("LIQUIDACION_CONTRATO_LABORAL")
    dialog.combo_categoria.setCurrentIndex(indice_finiquito)
    assert dialog.combo_tipo_reajuste_anual.isVisible() is False
    assert dialog.check_despido_injustificado.isVisible() is True
    assert dialog.check_incluir_seguridad_social.isVisible() is True
    assert dialog.label_fecha_origen.text() == "Fecha de inicio del contrato"
    assert dialog.label_fecha_fin.text() == "Fecha de terminacion de contrato"

    indice_salarios = dialog.combo_categoria.findData("SALARIOS_DEJADOS_DE_PERCIBIR")
    dialog.combo_categoria.setCurrentIndex(indice_salarios)
    assert dialog.combo_tipo_reajuste_anual.isVisible() is True
    assert dialog.check_despido_injustificado.isVisible() is False
    assert dialog.check_incluir_seguridad_social.isVisible() is False
    assert dialog.combo_tipo_contrato_laboral.isVisible() is False
    assert dialog.campo_fecha_fin_pactada.isVisible() is False
    assert dialog.label_fecha_origen.text() == "Fecha de inicio del periodo (DESDE)"
    assert dialog.label_fecha_fin.text() == "Fecha de fin del periodo (HASTA)"

    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []


def test_guarda_salarios_dejados_de_percibir_como_recurrente_con_reajuste_ipc(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    indice_salarios = dialog.combo_categoria.findData("SALARIOS_DEJADOS_DE_PERCIBIR")
    dialog.combo_categoria.setCurrentIndex(indice_salarios)
    indice_ipc = dialog.combo_tipo_reajuste_anual.findData("IPC")
    dialog.combo_tipo_reajuste_anual.setCurrentIndex(indice_ipc)

    dialog.campo_concepto.setText("Salarios dejados de percibir - reintegro")
    dialog.campo_valor.setText("1200000.00")
    dialog.campo_fecha_origen.setDate(date(2022, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2024, 12, 31))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo == TipoObligacion.RECURRENTE
    assert guardada.categoria == "SALARIOS_DEJADOS_DE_PERCIBIR"
    assert guardada.tipo_reajuste_anual == TipoReajusteAnual.IPC
    assert guardada.fecha_inicio == date(2022, 1, 1)
    assert guardada.fecha_fin == date(2024, 12, 31)
    assert guardada.despido_injustificado is False
    assert guardada.incluir_seguridad_social is False
    session.close()


def test_liquidacion_contrato_laboral_sigue_guardando_puntual_sin_reajuste(qtbot, monkeypatch):
    # Regresion: la categoria por defecto (finiquito) no cambia de comportamiento.
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato")
    dialog.campo_valor.setText("3000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2020, 12, 31))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo == TipoObligacion.PUNTUAL
    assert guardada.categoria == "LIQUIDACION_CONTRATO_LABORAL"
    assert guardada.tipo_reajuste_anual == TipoReajusteAnual.NINGUNO
    session.close()


def test_tope_auxilio_base_visible_en_laboral_y_oculto_en_salarios_dejados(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.combo_tope_auxilio_base.isVisible() is True
    assert dialog.combo_tope_auxilio_base.currentData() == "DEVENGADO_MES"

    dialog.combo_categoria.setCurrentIndex(
        dialog.combo_categoria.findData("SALARIOS_DEJADOS_DE_PERCIBIR")
    )
    assert dialog.combo_tope_auxilio_base.isVisible() is False


def test_guarda_y_recarga_tope_auxilio_base_tiempo_completo(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Liquidacion de contrato domestico")
    dialog.campo_fecha_origen.setDate(date(2024, 1, 1))
    dialog.campo_fecha_fin.setDate(date(2024, 12, 31))
    dialog.check_salario_diario.setChecked(True)
    dialog.campo_salario_diario.setText("50000.00")
    dialog.campo_dias_laborados_semana.setValue(3)
    dialog.combo_tope_auxilio_base.setCurrentIndex(
        dialog.combo_tope_auxilio_base.findData("TIEMPO_COMPLETO")
    )

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tope_auxilio_base == "TIEMPO_COMPLETO"
    obligacion_id = guardada.id
    session.close()

    reabierto = ObligacionFormDialog(
        expediente_id=expediente_id, area="LABORAL", obligacion_id=obligacion_id
    )
    qtbot.addWidget(reabierto)
    assert reabierto.combo_tope_auxilio_base.currentData() == "TIEMPO_COMPLETO"


def test_fechas_de_prescripcion_laboral_solo_con_tipo_de_proceso_laboral(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_fecha_radicacion_demanda.isVisible() is False
    assert dialog.campo_dias_suspension_prescripcion.isVisible() is False

    dialog.combo_tipo_accion_proceso.setCurrentIndex(
        dialog.combo_tipo_accion_proceso.findData("LABORAL_FUERO_SINDICAL_TRABAJADOR")
    )

    assert dialog.campo_fecha_radicacion_demanda.isVisible() is True
    assert dialog.campo_fecha_reclamo_escrito.isVisible() is True
    assert dialog.campo_fecha_reconocimiento.isVisible() is True
    assert dialog.campo_dias_suspension_prescripcion.isVisible() is True


def test_termino_aplicable_laboral_cambia_con_la_radicacion_registrada(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_fecha_origen.setDate(date(2026, 5, 4))
    dialog.combo_tipo_accion_proceso.setCurrentIndex(
        dialog.combo_tipo_accion_proceso.findData("LABORAL_FUERO_SINDICAL_TRABAJADOR")
    )
    dialog.campo_fecha_radicacion_demanda.establecer_fecha(date(2026, 6, 1))

    texto = dialog.etiqueta_termino_aplicable.text()

    assert "Prescripción de 1 año" in texto
    assert "Vence el 04/05/2027." in texto
    assert "fecha de radicación registrada" in texto

    dialog.campo_dias_suspension_prescripcion.setValue(10)
    assert "Vence el 14/05/2027." in dialog.etiqueta_termino_aplicable.text()


def test_guarda_y_recarga_las_fechas_de_prescripcion_laboral(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="LABORAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Reintegro por fuero sindical")
    dialog.campo_fecha_origen.setDate(date(2026, 5, 4))
    dialog.campo_fecha_fin.setDate(date(2026, 12, 31))
    dialog.campo_valor.setText("3000000")
    dialog.combo_tipo_accion_proceso.setCurrentIndex(
        dialog.combo_tipo_accion_proceso.findData("LABORAL_FUERO_SINDICAL_TRABAJADOR")
    )
    dialog.campo_fecha_radicacion_demanda.establecer_fecha(date(2026, 6, 1))
    dialog.campo_fecha_reclamo_escrito.establecer_fecha(date(2026, 9, 1))
    dialog.campo_dias_suspension_prescripcion.setValue(7)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.fecha_radicacion_demanda == date(2026, 6, 1)
    assert guardada.fecha_reclamo_escrito == date(2026, 9, 1)
    assert guardada.fecha_reconocimiento is None
    assert guardada.dias_suspension_prescripcion == 7
    obligacion_id = guardada.id
    session.close()

    reabierto = ObligacionFormDialog(
        expediente_id=expediente_id, area="LABORAL", obligacion_id=obligacion_id
    )
    qtbot.addWidget(reabierto)
    assert reabierto.campo_fecha_radicacion_demanda.fecha() == date(2026, 6, 1)
    assert reabierto.campo_fecha_reclamo_escrito.fecha() == date(2026, 9, 1)
    assert reabierto.campo_fecha_reconocimiento.fecha() is None
    assert reabierto.campo_dias_suspension_prescripcion.value() == 7
