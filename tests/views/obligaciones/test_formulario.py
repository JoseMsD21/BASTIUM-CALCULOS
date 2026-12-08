"""Pruebas: formulario.

Partido de `tests/views/test_obligaciones.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from decimal import Decimal

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QLabel

import database.session as session_module
from app.views.obligaciones import ObligacionFormDialog
from database.models import (
    Obligacion,
    TipoObligacion,
    TipoReajusteAnual,
    TipoRecurrencia,
)
from tests.views.obligaciones.ayudas import (
    _dialog_impuesto_tributario,
    _expediente_de_prueba,
    _filas_con_etiqueta_huerfana,
    _llenar_fruto_civil,
    _seleccionar_fruto_civil,
)


def test_guarda_obligacion_puntual(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("427900.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 11, 20))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo == TipoObligacion.PUNTUAL
    assert guardada.concepto == "Gastos medicos"
    session.close()


def test_guarda_obligacion_recurrente_con_dia_de_pago(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.campo_concepto.setText("Cuota alimentaria")
    dialog.campo_valor.setText("500000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_inicio.setDate(date(2026, 1, 1))
    dialog.campo_dia_pago.setValue(5)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo == TipoObligacion.RECURRENTE
    assert guardada.dia_pago == 5
    session.close()


def test_guarda_obligacion_recurrente_civil_familia_con_reajuste_smmlv(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.campo_concepto.setText("Cuota alimentaria")
    dialog.campo_valor.setText("500000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_inicio.setDate(date(2026, 1, 1))
    dialog.campo_dia_pago.setValue(5)
    indice_smmlv = dialog.combo_tipo_reajuste_anual.findData("SMMLV")
    dialog.combo_tipo_reajuste_anual.setCurrentIndex(indice_smmlv)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo_reajuste_anual == TipoReajusteAnual.SMMLV
    session.close()


def test_guarda_obligacion_recurrente_civil_familia_sin_tocar_reajuste_queda_ninguno(
    qtbot, monkeypatch
):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.campo_concepto.setText("Cuota alimentaria")
    dialog.campo_valor.setText("500000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_inicio.setDate(date(2026, 1, 1))
    dialog.campo_dia_pago.setValue(5)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo_reajuste_anual == TipoReajusteAnual.NINGUNO
    session.close()


def test_guarda_obligacion_puntual_civil_familia_queda_con_reajuste_ninguno(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("427900.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 11, 20))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo_reajuste_anual == TipoReajusteAnual.NINGUNO
    session.close()


def test_valor_negativo_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("-100.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 11, 20))

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_tasa_efectiva_negativa_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("100000.00")
    dialog.campo_tasa.setText("-1.00")
    dialog.campo_fecha_origen.setDate(date(2025, 11, 20))

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_tasa_efectiva_absurdamente_alta_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("100000.00")
    dialog.campo_tasa.setText("99999.00")
    dialog.campo_fecha_origen.setDate(date(2025, 11, 20))

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_concepto_vacio_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("   ")
    dialog.campo_valor.setText("100000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 11, 20))

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_fecha_origen_posterior_a_fecha_de_corte_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)  # fecha_corte_default = 2026-06-01

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("100000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2026, 7, 1))  # posterior al corte

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_fecha_inicio_recurrente_posterior_a_fecha_de_corte_lanza_error_de_validacion(
    qtbot, monkeypatch
):
    expediente_id = _expediente_de_prueba(monkeypatch)  # fecha_corte_default = 2026-06-01

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.campo_concepto.setText("Cuota alimentaria")
    dialog.campo_valor.setText("500000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_inicio.setDate(date(2026, 7, 1))  # posterior al corte
    dialog.campo_dia_pago.setValue(5)

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_boton_guardar_tiene_icono_y_clase_primaria(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)

    assert not dialog.boton_guardar.icon().isNull()
    assert dialog.boton_guardar.property("class") == "primary"


def test_grupo_datos_basicos_es_colapsable_y_conserva_los_datos_al_colapsar(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.campo_concepto.setText("Gastos medicos")

    dialog.grupo_datos_basicos.setChecked(False)

    assert dialog.campo_concepto.isVisible() is False
    assert dialog.campo_concepto.text() == "Gastos medicos"

    dialog.grupo_datos_basicos.setChecked(True)
    assert dialog.campo_concepto.isVisible() is True


def test_campo_tasa_tiene_tooltip_legal(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)

    assert dialog.campo_tasa.toolTip() != ""


def test_campo_tasa_muestra_icono_informativo_del_valor_por_defecto(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)

    etiquetas_info = [
        hijo
        for hijo in dialog._contenedor_campo_tasa.findChildren(QLabel)
        if hijo.toolTip() == "Valor por defecto: interés civil legal, Art. 1617 C.C."
    ]
    assert len(etiquetas_info) == 1


def test_campos_no_autoexplicativos_tienen_tooltip(qtbot, monkeypatch):
    """Sprint 59: cada campo del formulario que captura un dato juridico o
    financiero no obvio (tasas, fechas de corte, unidades, tipos) debe tener
    un tooltip explicativo -- excluye campos autoexplicativos como
    "Concepto" (texto libre) que ya se verifican en otros tests."""
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)

    campos_con_tooltip_esperado = [
        "combo_tipo",
        "combo_categoria",
        "campo_fecha_origen",
        "campo_fecha_inicio",
        "campo_dia_pago",
        "combo_tipo_reajuste_anual",
        "campo_base_sancion",
        "campo_meses_extemporaneidad",
        "check_sancion_agravada",
        "campo_ingresos_brutos",
        "campo_devoluciones",
        "campo_costos",
        "campo_deducciones",
        "campo_rentas_exentas",
        "campo_fecha_fin",
        "check_pagada",
        "campo_fecha_pago_total",
        "check_incluir_seguridad_social",
        "campo_fecha_vencimiento",
        "check_anatocismo_acuerdo",
        "campo_anatocismo_fecha_acuerdo",
        "combo_moneda",
        "campo_trm_fecha_referencia",
        "campo_honorarios_fijos",
        "campo_beneficio_obtenido",
    ]
    for nombre_campo in campos_con_tooltip_esperado:
        widget = getattr(dialog, nombre_campo)
        assert widget.toolTip() != "", f"{nombre_campo} deberia tener un tooltip"


def test_concepto_vacio_se_marca_invalido_en_tiempo_real(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.show()

    dialog.campo_concepto.setText("Gastos medicos")
    assert dialog.campo_concepto.property("class") != "invalid"

    dialog.campo_concepto.setText("   ")
    assert dialog.campo_concepto.property("class") == "invalid"
    assert dialog._iconos_advertencia[dialog.campo_concepto].isVisible() is True

    dialog.campo_concepto.setText("Gastos medicos otra vez")
    assert dialog.campo_concepto.property("class") != "invalid"
    assert dialog._iconos_advertencia[dialog.campo_concepto].isVisible() is False


def test_valor_negativo_se_marca_invalido_en_tiempo_real(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.show()

    dialog.campo_valor.setText("-100.00")

    assert dialog.campo_valor.property("class") == "invalid"
    assert dialog._iconos_advertencia[dialog.campo_valor].isVisible() is True

    dialog.campo_valor.setText("100.00")
    assert dialog.campo_valor.property("class") != "invalid"
    assert dialog._iconos_advertencia[dialog.campo_valor].isVisible() is False


def test_tasa_fuera_de_rango_se_marca_invalida_en_tiempo_real(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.show()

    dialog.campo_tasa.setText("99999.00")

    assert dialog.campo_tasa.property("class") == "invalid"
    assert dialog._iconos_advertencia[dialog.campo_tasa].isVisible() is True

    dialog.campo_tasa.setText("6.00")
    assert dialog.campo_tasa.property("class") != "invalid"
    assert dialog._iconos_advertencia[dialog.campo_tasa].isVisible() is False


def test_tasa_no_numerica_se_marca_invalida_en_tiempo_real(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.show()

    dialog.campo_tasa.setText("abc")

    assert dialog.campo_tasa.property("class") == "invalid"


def test_ctrl_s_guarda_y_cierra_el_dialogo(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("427900.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 11, 20))

    dialog.show()
    qtbot.waitExposed(dialog)
    dialog.activateWindow()
    qtbot.wait(50)

    qtbot.keyClick(dialog, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)

    assert dialog.result() == QDialog.DialogCode.Accepted
    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.concepto == "Gastos medicos"
    session.close()


def test_escape_cierra_el_dialogo_sin_guardar(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Gastos medicos")

    dialog.show()
    qtbot.waitExposed(dialog)
    dialog.activateWindow()
    qtbot.wait(50)

    qtbot.keyClick(dialog, Qt.Key.Key_Escape)

    assert dialog.result() == QDialog.DialogCode.Rejected
    session = session_module.get_session()
    cantidad = session.query(Obligacion).filter_by(expediente_id=expediente_id).count()
    assert cantidad == 0
    session.close()


def test_enter_guarda_y_cierra_el_dialogo(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("427900.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 11, 20))

    dialog.show()
    qtbot.waitExposed(dialog)
    dialog.activateWindow()
    qtbot.wait(50)

    qtbot.keyClick(dialog, Qt.Key.Key_Return)

    assert dialog.result() == QDialog.DialogCode.Accepted
    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.concepto == "Gastos medicos"
    session.close()


def test_obligacion_id_titulo_del_dialogo_dice_editar(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Gastos medicos",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2025, 11, 20),
        valor=Decimal("427900.00"),
        tasa_efectiva_anual=Decimal("6.00"),
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(expediente_id=expediente_id, obligacion_id=obligacion_id)
    qtbot.addWidget(dialog)

    assert dialog.windowTitle() == "Editar obligacion"


def test_obligacion_id_precarga_los_campos_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Gastos medicos",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2025, 11, 20),
        valor=Decimal("427900.00"),
        tasa_efectiva_anual=Decimal("6.00"),
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(expediente_id=expediente_id, obligacion_id=obligacion_id)
    qtbot.addWidget(dialog)

    assert dialog.campo_concepto.text() == "Gastos medicos"
    assert dialog.campo_valor.text() == "427900.00"
    # tasa_efectiva_anual es Numeric(9, 4) -- vuelve de la BD con 4 decimales
    # (6.0000), no los 2 originalmente digitados (6.00).
    assert Decimal(dialog.campo_tasa.text()) == Decimal("6.00")
    assert dialog.campo_fecha_origen.date().toPython() == date(2025, 11, 20)


def test_obligacion_id_precarga_el_reajuste_anual_recurrente(qtbot, monkeypatch):
    # Hallazgo de una prueba practica del despacho: el combo de reajuste anual
    # nunca se precargaba al editar -- siempre mostraba "Ninguno" (su primer
    # item) sin importar el valor real guardado, aunque el guardado en si
    # funcionaba bien (ver test_guarda_obligacion_recurrente_civil_familia_con_reajuste_smmlv).
    expediente_id = _expediente_de_prueba(monkeypatch)
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        fecha_inicio=date(2026, 1, 1),
        dia_pago=5,
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        tipo_reajuste_anual=TipoReajusteAnual.SMMLV,
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(expediente_id=expediente_id, obligacion_id=obligacion_id)
    qtbot.addWidget(dialog)

    assert dialog.combo_tipo_reajuste_anual.currentData() == "SMMLV"


def test_reguardar_una_obligacion_editada_no_revierte_el_reajuste_anual(qtbot, monkeypatch):
    # Complemento del test anterior: sin la precarga, volver a guardar una
    # obligacion editada (sin tocar el combo de reajuste) revertia
    # silenciosamente tipo_reajuste_anual a NINGUNO en la base de datos --
    # porque guardar() siempre lee el valor actual del combo. Este test
    # verifica el escenario completo end-to-end: guardar de nuevo debe
    # preservar el SMMLV ya guardado.
    expediente_id = _expediente_de_prueba(monkeypatch)
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        fecha_inicio=date(2026, 1, 1),
        dia_pago=5,
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        tipo_reajuste_anual=TipoReajusteAnual.SMMLV,
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(expediente_id=expediente_id, obligacion_id=obligacion_id)
    qtbot.addWidget(dialog)
    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(id=obligacion_id).one()
    assert guardada.tipo_reajuste_anual == TipoReajusteAnual.SMMLV
    session.close()


def test_guardar_con_obligacion_id_actualiza_en_vez_de_crear_una_nueva(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Original",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2025, 11, 20),
        valor=Decimal("100000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(expediente_id=expediente_id, obligacion_id=obligacion_id)
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Editado")
    dialog.campo_valor.setText("200000.00")

    id_devuelto = dialog.guardar()

    assert id_devuelto == obligacion_id
    session = session_module.get_session()
    assert session.query(Obligacion).count() == 1  # no se creo una fila nueva
    actualizada = session.get(Obligacion, obligacion_id)
    assert actualizada.concepto == "Editado"
    assert actualizada.valor == Decimal("200000.00")
    session.close()


def test_guarda_obligacion_recurrente_civil_familia_sin_tocar_recurrencia_queda_mensual(
    qtbot, monkeypatch
):
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.campo_concepto.setText("Cuota alimentaria")
    dialog.campo_valor.setText("500000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_inicio.setDate(date(2026, 1, 1))
    dialog.campo_dia_pago.setValue(5)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo_recurrencia == TipoRecurrencia.MENSUAL
    assert guardada.fechas_anuales_fijas is None
    session.close()


def test_campos_de_demanda_contenciosa_solo_visibles_con_la_casilla_marcada(qtbot, monkeypatch):
    dialog, _ = _dialog_impuesto_tributario(qtbot, monkeypatch)
    assert dialog.check_demanda_contenciosa.isVisible() is True
    assert dialog.campo_fecha_admision_demanda.isVisible() is False
    assert dialog.campo_fecha_notificacion_sentencia.isVisible() is False

    dialog.check_demanda_contenciosa.setChecked(True)
    assert dialog.campo_fecha_admision_demanda.isVisible() is True
    assert dialog.campo_fecha_notificacion_sentencia.isVisible() is True
    assert dialog.label_fecha_tope_24m.isVisible() is True
    assert dialog.label_fecha_reanudacion_interes.isVisible() is True
    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []

    # Renta liquida es informativa (no es una deuda): no muestra la casilla.
    dialog.combo_categoria.setCurrentIndex(dialog.combo_categoria.findData("RENTA_LIQUIDA"))
    assert dialog.check_demanda_contenciosa.isVisible() is False
    assert dialog.campo_fecha_admision_demanda.isVisible() is False
    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []


def test_fechas_calculadas_tope_24m_y_reanudacion_se_muestran_en_vivo(qtbot, monkeypatch):
    dialog, _ = _dialog_impuesto_tributario(qtbot, monkeypatch)
    dialog.check_demanda_contenciosa.setChecked(True)
    dialog.campo_fecha_admision_demanda.setDate(date(2022, 3, 5))
    dialog.campo_fecha_notificacion_sentencia.establecer_fecha(date(2024, 3, 10))
    # admision + 24 meses = 2024-03-05; notificacion 2024-03-10 (domingo) -> 10 habiles
    # = 2024-03-25 (festivo San Jose el 25: 11,12,13,14,15,18,19,20,21,22 -> 22); +1
    # habil -> ejecutoria estimada 2024-03-26 -> reanudacion 2024-03-27.
    assert "05/03/2024" in dialog.label_fecha_tope_24m.text()
    assert "27/03/2024" in dialog.label_fecha_reanudacion_interes.text()
    assert "estimada" in dialog.label_fecha_reanudacion_interes.text()
    # Con constancia de ejecutoria, la reanudacion es el dia siguiente.
    dialog.campo_fecha_ejecutoria.establecer_fecha(date(2024, 3, 20))
    assert "21/03/2024" in dialog.label_fecha_reanudacion_interes.text()
    assert "estimada" not in dialog.label_fecha_reanudacion_interes.text()


def test_demanda_sin_sentencia_se_guarda_y_queda_suspension_en_curso(qtbot, monkeypatch):
    dialog, expediente_id = _dialog_impuesto_tributario(qtbot, monkeypatch)
    dialog.check_demanda_contenciosa.setChecked(True)
    dialog.campo_fecha_admision_demanda.setDate(date(2022, 3, 5))
    assert "en curso" in dialog.label_fecha_reanudacion_interes.text()

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.fecha_admision_demanda == date(2022, 3, 5)
    assert guardada.fecha_notificacion_sentencia is None
    assert guardada.fecha_ejecutoria is None
    session.close()


def test_ejecutoria_anterior_a_la_notificacion_se_rechaza_al_guardar(qtbot, monkeypatch):
    dialog, _ = _dialog_impuesto_tributario(qtbot, monkeypatch)
    dialog.check_demanda_contenciosa.setChecked(True)
    dialog.campo_fecha_admision_demanda.setDate(date(2022, 3, 5))
    dialog.campo_fecha_notificacion_sentencia.establecer_fecha(date(2024, 3, 10))
    dialog.campo_fecha_ejecutoria.establecer_fecha(date(2024, 3, 1))

    with pytest.raises(ValueError, match="ejecutoria"):
        dialog.guardar()


def test_guarda_fechas_de_demanda_contenciosa_con_la_casilla_marcada(qtbot, monkeypatch):
    dialog, expediente_id = _dialog_impuesto_tributario(qtbot, monkeypatch)
    dialog.check_demanda_contenciosa.setChecked(True)
    dialog.campo_fecha_admision_demanda.setDate(date(2022, 3, 5))
    dialog.campo_fecha_notificacion_sentencia.establecer_fecha(date(2024, 3, 10))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.fecha_admision_demanda == date(2022, 3, 5)
    assert guardada.fecha_notificacion_sentencia == date(2024, 3, 10)
    session.close()


def test_sin_la_casilla_no_guarda_fechas_de_demanda(qtbot, monkeypatch):
    dialog, expediente_id = _dialog_impuesto_tributario(qtbot, monkeypatch)
    dialog.campo_fecha_admision_demanda.setDate(date(2022, 3, 5))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.fecha_admision_demanda is None
    assert guardada.fecha_notificacion_sentencia is None
    session.close()


def test_notificacion_anterior_a_la_admision_se_rechaza_al_guardar(qtbot, monkeypatch):
    dialog, _ = _dialog_impuesto_tributario(qtbot, monkeypatch)
    dialog.check_demanda_contenciosa.setChecked(True)
    dialog.campo_fecha_admision_demanda.setDate(date(2024, 3, 10))
    dialog.campo_fecha_notificacion_sentencia.establecer_fecha(date(2024, 3, 1))

    with pytest.raises(ValueError, match="anterior"):
        dialog.guardar()


def test_fecha_de_demanda_posterior_al_corte_se_rechaza_al_guardar(qtbot, monkeypatch):
    # Corte del expediente de prueba: 2026-06-01.
    dialog, _ = _dialog_impuesto_tributario(qtbot, monkeypatch)
    dialog.check_demanda_contenciosa.setChecked(True)
    dialog.campo_fecha_admision_demanda.setDate(date(2022, 3, 5))
    dialog.campo_fecha_notificacion_sentencia.establecer_fecha(date(2026, 7, 1))

    with pytest.raises(ValueError, match="corte"):
        dialog.guardar()


def test_categoria_fruto_civil_muestra_sus_campos_y_oculta_tasa_y_tipo(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)
    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.show()

    # Antes de elegir la categoria: nada del fruto civil visible.
    assert dialog.campo_fecha_referencia_canon.isVisible() is False
    assert dialog.campo_gasto_conservacion.isVisible() is False
    assert dialog.campo_fecha_fin.isVisible() is False

    _seleccionar_fruto_civil(dialog)

    assert dialog.campo_fecha_referencia_canon.isVisible() is True
    assert dialog.campo_gasto_conservacion.isVisible() is True
    assert dialog.campo_fecha_fin.isVisible() is True
    assert dialog.combo_tipo.isVisible() is False
    assert dialog.combo_tipo.currentData() == "PUNTUAL"
    assert dialog.grupo_tasas_intereses.isVisible() is False
    assert dialog.grupo_beneficiario.isVisible() is False
    assert dialog.label_valor.text() == "Canon mensual del activo"
    assert dialog.label_fecha_origen.text() == "Inicio del periodo de privación"
    assert dialog.label_fecha_fin.text() == "Fin del periodo de privación"
    assert dialog.label_nota_fruto_civil.isVisible() is True
    assert "intereses" in dialog.label_nota_fruto_civil.text()
    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []

    # Volver a otra categoria restablece el formulario de siempre.
    dialog.combo_categoria.setCurrentIndex(dialog.combo_categoria.findData("DANO_EMERGENTE"))
    assert dialog.campo_fecha_referencia_canon.isVisible() is False
    assert dialog.campo_gasto_conservacion.isVisible() is False
    assert dialog.campo_fecha_fin.isVisible() is False
    assert dialog.combo_tipo.isVisible() is True
    assert dialog.grupo_tasas_intereses.isVisible() is True
    assert dialog.grupo_beneficiario.isVisible() is True
    assert dialog.label_valor.text() == "Valor"
    assert dialog.label_fecha_origen.text() == "Fecha de origen (Puntual)"
    assert dialog.label_nota_fruto_civil.isVisible() is False
    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []


def test_guarda_obligacion_fruto_civil(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)
    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    _llenar_fruto_civil(dialog)
    # Aunque el usuario hubiera marcado la indexacion antes de elegir la
    # categoria, el fruto civil se guarda sin ella (ya se indexa mes a mes).
    dialog.check_aplica_indexacion_ipc.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo == TipoObligacion.PUNTUAL
    assert guardada.categoria == "FRUTO_CIVIL"
    assert guardada.valor == Decimal("1000000.00")
    assert guardada.fecha_origen == date(2019, 2, 1)
    assert guardada.fecha_fin == date(2019, 4, 30)
    assert guardada.fecha_referencia_canon == date(2019, 1, 31)
    assert guardada.gasto_conservacion_mensual == Decimal("100000.00")
    assert guardada.tasa_efectiva_anual == Decimal("0")
    assert guardada.aplica_indexacion_ipc is False
    assert guardada.interes_sobre_capital_indexado is False
    session.close()


def test_guarda_fruto_civil_sin_gasto_de_conservacion_queda_en_none(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)
    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    _llenar_fruto_civil(dialog)
    dialog.campo_gasto_conservacion.setText("")

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.gasto_conservacion_mensual is None
    session.close()


def test_fruto_civil_fecha_final_anterior_a_la_inicial_lanza_error(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)
    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    _llenar_fruto_civil(dialog)
    dialog.campo_fecha_fin.setDate(date(2019, 1, 31))

    with pytest.raises(ValueError, match="anterior"):
        dialog.guardar()


@pytest.mark.parametrize("gasto", ["-1", "abc"])
def test_fruto_civil_gasto_de_conservacion_invalido_lanza_error(qtbot, monkeypatch, gasto):
    expediente_id = _expediente_de_prueba(monkeypatch)
    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    _llenar_fruto_civil(dialog)
    dialog.campo_gasto_conservacion.setText(gasto)

    with pytest.raises(ValueError, match="conservaci"):
        dialog.guardar()


def test_editar_fruto_civil_precarga_sus_campos(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch)
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Frutos del apartamento 301",
        categoria="FRUTO_CIVIL",
        fecha_origen=date(2019, 2, 1),
        fecha_fin=date(2019, 4, 30),
        fecha_referencia_canon=date(2019, 1, 31),
        gasto_conservacion_mensual=Decimal("100000.00"),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("0"),
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(expediente_id=expediente_id, obligacion_id=obligacion_id)
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.combo_categoria.currentData() == "FRUTO_CIVIL"
    assert dialog.campo_valor.text() == "1000000.00"
    assert dialog.campo_fecha_origen.date().toPython() == date(2019, 2, 1)
    assert dialog.campo_fecha_fin.date().toPython() == date(2019, 4, 30)
    assert dialog.campo_fecha_referencia_canon.date().toPython() == date(2019, 1, 31)
    assert Decimal(dialog.campo_gasto_conservacion.text()) == Decimal("100000.00")
    assert dialog.campo_fecha_referencia_canon.isVisible() is True
