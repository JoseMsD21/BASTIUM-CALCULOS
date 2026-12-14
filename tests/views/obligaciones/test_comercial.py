"""Pruebas: comercial.

Partido de `tests/views/test_obligaciones.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from decimal import Decimal

import pytest

import database.session as session_module
from app.views.obligaciones import ObligacionFormDialog
from database.models import (
    AreaDerecho,
    Obligacion,
)
from tests.views.obligaciones.ayudas import (
    _expediente_de_prueba,
)


def test_guarda_y_recupera_tipo_accion_proceso(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    indice = dialog.combo_tipo_accion_proceso.findData("CHEQUES")
    assert indice >= 0, "CHEQUES debe estar disponible para Comercial"
    dialog.combo_tipo_accion_proceso.setCurrentIndex(indice)

    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Cheque impago")
    dialog.campo_valor.setText("500000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2024, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2024, 2, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(concepto="Cheque impago").one()
    assert guardada.tipo_accion_proceso == "CHEQUES"
    session.close()


def test_combo_reajuste_anual_oculto_para_comercial_recurrente(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE

    assert dialog.combo_tipo_reajuste_anual.isVisible() is False


def test_guarda_obligacion_comercial_con_tasa_moratoria_y_ibc(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Capital de pagare")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tasa_moratoria_anual == Decimal("24.00")
    assert guardada.ibc_vigente_anual == Decimal("20.00")
    assert guardada.fecha_vencimiento == date(2025, 2, 1)
    session.close()


def test_tasa_moratoria_comercial_absurdamente_alta_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Capital de pagare")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("99999.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))

    with pytest.raises(ValueError):
        dialog.guardar()


def test_ibc_vigente_negativo_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Capital de pagare")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("-20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))

    with pytest.raises(ValueError):
        dialog.guardar()


def test_campos_comerciales_visibles_para_area_comercial(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_tasa_moratoria.isVisible() is True
    assert dialog.campo_fecha_vencimiento.isVisible() is True
    assert dialog.campo_ibc_vigente.isVisible() is True


def test_guarda_obligacion_comercial_con_pacto_expreso_indexacion(qtbot, monkeypatch):
    # Sprint 43: la GUI debe persistir pacto_expreso_indexacion (habilita el modo b
    # de la regla XOR de indexacion IPC en ComercialStrategy).
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Capital de pagare")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))
    dialog.check_aplica_indexacion_ipc.setChecked(True)
    dialog.check_pacto_expreso_indexacion.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.aplica_indexacion_ipc is True
    assert guardada.pacto_expreso_indexacion is True
    session.close()


def test_guarda_obligacion_comercial_sin_pacto_expreso_queda_en_false(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Capital de pagare")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.pacto_expreso_indexacion is False
    session.close()


def test_campos_trm_visibles_solo_si_moneda_es_usd_en_comercial(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.combo_moneda.currentData() == "COP"
    assert dialog.campo_trm_aplicable.isVisible() is False
    assert dialog.campo_trm_fecha_referencia.isVisible() is False

    indice_usd = dialog.combo_moneda.findData("USD")
    dialog.combo_moneda.setCurrentIndex(indice_usd)
    assert dialog.campo_trm_aplicable.isVisible() is True
    assert dialog.campo_trm_fecha_referencia.isVisible() is True

    dialog.combo_moneda.setCurrentIndex(dialog.combo_moneda.findData("COP"))
    assert dialog.campo_trm_aplicable.isVisible() is False
    assert dialog.campo_trm_fecha_referencia.isVisible() is False


def test_guarda_obligacion_comercial_en_usd_con_trm(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Capital de pagare en USD")
    dialog.campo_valor.setText("10000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))
    dialog.combo_moneda.setCurrentIndex(dialog.combo_moneda.findData("USD"))
    dialog.campo_trm_aplicable.setText("4150.2500")
    dialog.campo_trm_fecha_referencia.setDate(date(2025, 1, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.moneda == "USD"
    assert guardada.trm_aplicable == Decimal("4150.2500")
    assert guardada.trm_fecha_referencia == date(2025, 1, 1)
    session.close()


def test_guarda_obligacion_comercial_en_cop_deja_trm_en_none(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Capital de pagare")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.moneda == "COP"
    assert guardada.trm_aplicable is None
    assert guardada.trm_fecha_referencia is None
    session.close()


def test_campos_anatocismo_visibles_solo_para_comercial_puntual(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.check_anatocismo_demanda_judicial.isVisible() is True
    assert dialog.check_anatocismo_acuerdo.isVisible() is True

    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    assert dialog.check_anatocismo_demanda_judicial.isVisible() is False
    assert dialog.check_anatocismo_acuerdo.isVisible() is False


def test_campo_fecha_acuerdo_visible_solo_si_checkbox_marcado(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_anatocismo_fecha_acuerdo.isVisible() is False
    dialog.check_anatocismo_acuerdo.setChecked(True)
    assert dialog.campo_anatocismo_fecha_acuerdo.isVisible() is True
    dialog.check_anatocismo_acuerdo.setChecked(False)
    assert dialog.campo_anatocismo_fecha_acuerdo.isVisible() is False


def test_guarda_obligacion_comercial_con_anatocismo_demanda_judicial(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Capital de pagare")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))
    dialog.check_anatocismo_demanda_judicial.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.anatocismo_demanda_judicial is True
    assert guardada.anatocismo_fecha_acuerdo is None
    session.close()


def test_guarda_obligacion_comercial_con_anatocismo_acuerdo_posterior(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Capital de pagare")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))
    dialog.check_anatocismo_acuerdo.setChecked(True)
    dialog.campo_anatocismo_fecha_acuerdo.setDate(date(2026, 2, 15))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.anatocismo_demanda_judicial is False
    assert guardada.anatocismo_fecha_acuerdo == date(2026, 2, 15)
    session.close()


def test_guarda_y_recarga_pago_anticipado_saldo_a_favor_y_mutuo(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Mutuo")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))
    dialog.combo_pago_anticipado_modo.setCurrentIndex(
        dialog.combo_pago_anticipado_modo.findData("SALDO_A_FAVOR")
    )
    dialog.check_mutuo_con_intereses_pactados.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.pago_anticipado_modo == "SALDO_A_FAVOR"
    assert guardada.mutuo_con_intereses_pactados is True
    obligacion_id = guardada.id
    session.close()

    reabierto = ObligacionFormDialog(
        expediente_id=expediente_id, area="COMERCIAL", obligacion_id=obligacion_id
    )
    qtbot.addWidget(reabierto)
    assert reabierto.combo_pago_anticipado_modo.currentData() == "SALDO_A_FAVOR"
    assert reabierto.check_mutuo_con_intereses_pactados.isChecked() is True


def test_comercial_con_ibc_invalido_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Capital de pagare")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("24.00")
    dialog.campo_ibc_vigente.setText("no es un numero")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))

    with pytest.raises(ValueError):
        dialog.guardar()


def test_combo_tipo_recurrencia_oculto_para_comercial_recurrente(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE

    assert dialog.combo_tipo_recurrencia.isVisible() is False


def test_grupo_beneficiario_visible_solo_para_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.grupo_beneficiario.isVisible() is False


def test_categoria_fruto_civil_no_existe_fuera_de_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)

    assert dialog.combo_categoria.findData("FRUTO_CIVIL") == -1


def test_formulario_muestra_el_termino_que_aplica_el_sistema(qtbot, monkeypatch):
    """Hallazgo del despacho (01/12/2026): el abogado solo elige el proceso; el
    formulario muestra el término deducido, y cambia al cambiar el proceso."""
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.campo_fecha_origen.setDate(date(2024, 1, 1))

    assert dialog.etiqueta_termino_aplicable.text().startswith(
        "Prescripción de 5 años (Código Civil, art. 2536)."
    )
    assert dialog.combo_tipo_accion_proceso.findData("ejecutiva") == -1

    dialog.combo_tipo_accion_proceso.setCurrentIndex(
        dialog.combo_tipo_accion_proceso.findData("cambiaria_directa")
    )
    assert dialog.etiqueta_termino_aplicable.text().startswith(
        "Prescripción de 3 años (Código de Comercio, art. 789)."
    )


def test_forma_tasa_visible_solo_en_comercial_y_por_defecto_efectiva_anual(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.show()
    assert dialog.combo_forma_tasa.isVisible() is True
    assert dialog.combo_forma_tasa.currentData() == "EFECTIVA_ANUAL"


def test_guarda_y_recarga_la_forma_de_tasa_simple_mensual(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="COMERCIAL")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Pagaré 2 % mensual")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("2.00")
    dialog.campo_fecha_origen.setDate(date(2025, 1, 1))
    dialog.campo_tasa_moratoria.setText("2.00")
    dialog.campo_ibc_vigente.setText("20.00")
    dialog.campo_fecha_vencimiento.setDate(date(2025, 2, 1))
    dialog.combo_forma_tasa.setCurrentIndex(dialog.combo_forma_tasa.findData("SIMPLE_MENSUAL"))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.forma_tasa == "SIMPLE_MENSUAL"
    reabierto = ObligacionFormDialog(
        expediente_id=expediente_id, area="COMERCIAL", obligacion_id=guardada.id
    )
    qtbot.addWidget(reabierto)
    assert reabierto.combo_forma_tasa.currentData() == "SIMPLE_MENSUAL"
    session.close()
