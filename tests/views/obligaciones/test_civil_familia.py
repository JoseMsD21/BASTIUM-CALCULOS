"""Pruebas: civil familia.

Partido de `tests/views/test_obligaciones.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from decimal import Decimal

import pytest

import database.session as session_module
from app.core.exceptions import FechaCorteAlimentosRequeridaError
from app.services.recurrencia_fechas_fijas import deserializar_fechas_anuales
from app.views.obligaciones import ObligacionFormDialog
from database.models import (
    AreaDerecho,
    Beneficiario,
    Obligacion,
    TipoBeneficiario,
    TipoObligacion,
    TipoRecurrencia,
)
from tests.views.obligaciones.ayudas import (
    _expediente_con_titulo,
    _expediente_de_prueba,
    _filas_con_etiqueta_huerfana,
    _llenar_fruto_civil,
    _seleccionar_fruto_civil,
)


def test_combo_tipo_accion_proceso_deja_ninguno_sin_tocarlo(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id)
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("100000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2024, 1, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo_accion_proceso is None
    session.close()


def test_combo_reajuste_anual_visible_solo_para_recurrente_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()

    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    assert dialog.combo_tipo_reajuste_anual.isVisible() is False

    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    assert dialog.combo_tipo_reajuste_anual.isVisible() is True


def test_campos_comerciales_ocultos_para_area_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()

    # isVisible() solo refleja la visibilidad real (heredada de los ancestros) si
    # el dialogo fue mostrado -- sin dialog.show(), toda esta asercion pasaria sin
    # importar el valor real de setVisible() en los campos.
    assert dialog.campo_tasa_moratoria.isVisible() is False
    assert dialog.campo_fecha_vencimiento.isVisible() is False
    assert dialog.campo_ibc_vigente.isVisible() is False


def test_campos_sancionatorio_y_honorarios_ocultos_para_area_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_cantidad_smlmv_uvt.isVisible() is False
    assert dialog.campo_honorarios_fijos.isVisible() is False
    assert dialog.campo_cuota_litis_pct.isVisible() is False
    assert dialog.campo_beneficio_obtenido.isVisible() is False
    assert dialog.campo_costas_pct.isVisible() is False
    assert dialog.campo_valor.isVisible() is True


def test_indicador_unidad_oculto_para_areas_distintas_de_sancionatorio(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.label_unidad_smlmv_uvt.isVisible() is False


def test_combo_tipo_si_ofrece_recurrente_para_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)

    assert dialog.combo_tipo.count() == 2
    assert dialog.combo_tipo.itemData(1) == "RECURRENTE"


def test_campos_laborales_ocultos_para_area_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_fecha_fin.isVisible() is False
    assert dialog.check_pagada.isVisible() is False
    assert dialog.campo_fecha_pago_total.isVisible() is False


def test_guarda_obligacion_con_indexacion_ipc_marcada(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Dano emergente")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2024, 7, 1))
    dialog.check_aplica_indexacion_ipc.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.aplica_indexacion_ipc is True
    session.close()


def test_guarda_obligacion_sin_marcar_indexacion_queda_en_false(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Dano emergente")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2024, 7, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.aplica_indexacion_ipc is False
    session.close()


def test_campos_anatocismo_ocultos_para_area_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.check_anatocismo_demanda_judicial.isVisible() is False
    assert dialog.check_anatocismo_acuerdo.isVisible() is False


def test_guarda_pago_anticipado_por_defecto_imputar_y_sin_mutuo(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Cuota")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2024, 7, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.pago_anticipado_modo == "IMPUTAR"
    assert guardada.mutuo_con_intereses_pactados is False
    session.close()


def test_guarda_obligacion_con_interes_sobre_capital_indexado_marcado(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Dano emergente")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2024, 7, 1))
    dialog.check_aplica_indexacion_ipc.setChecked(True)
    dialog.check_interes_sobre_capital_indexado.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.interes_sobre_capital_indexado is True
    session.close()


def test_guarda_obligacion_sin_marcar_interes_sobre_capital_indexado_queda_en_false(
    qtbot, monkeypatch
):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Dano emergente")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2024, 7, 1))
    dialog.check_aplica_indexacion_ipc.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.interes_sobre_capital_indexado is False
    session.close()


def test_combo_tipo_recurrencia_visible_solo_para_recurrente_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()

    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    assert dialog.combo_tipo_recurrencia.isVisible() is False

    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    assert dialog.combo_tipo_recurrencia.isVisible() is True


def test_campo_fechas_anuales_fijas_visible_solo_cuando_tipo_recurrencia_lo_es(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE

    indice_mensual = dialog.combo_tipo_recurrencia.findData("MENSUAL")
    dialog.combo_tipo_recurrencia.setCurrentIndex(indice_mensual)
    assert dialog.campo_fechas_anuales_fijas.isVisible() is False

    indice_fechas_fijas = dialog.combo_tipo_recurrencia.findData("FECHAS_ANUALES_FIJAS")
    dialog.combo_tipo_recurrencia.setCurrentIndex(indice_fechas_fijas)
    assert dialog.campo_fechas_anuales_fijas.isVisible() is True


def test_guarda_obligacion_recurrente_fechas_anuales_fijas_gastos_vestuario(qtbot, monkeypatch):
    """Definicion de Hecho del Sprint 73 (extremo de captura): una obligacion
    de "gastos de vestuario" con 3 fechas anuales fijas (junio, diciembre, y
    el "cumpleanos" del beneficiario, ingresado a mano como una entrada MM-DD
    mas -- ver limitacion documentada en TipoRecurrencia, Sprint 74 todavia no
    implementado) se guarda con tipo_recurrencia FECHAS_ANUALES_FIJAS y la
    lista de fechas serializada."""
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.campo_concepto.setText("Gastos de vestuario")
    dialog.campo_valor.setText("150000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_inicio.setDate(date(2026, 1, 1))
    indice_fechas_fijas = dialog.combo_tipo_recurrencia.findData("FECHAS_ANUALES_FIJAS")
    dialog.combo_tipo_recurrencia.setCurrentIndex(indice_fechas_fijas)
    # Cumpleanos del beneficiario (23 de marzo) entrado a mano, junto con
    # junio y diciembre -- exactamente el caso del reporte del usuario.
    # Sprint 106: widget estructurado Dia/Mes en vez de texto libre MM-DD.
    dialog.campo_fechas_anuales_fijas.agregar_fecha(15, 6)
    dialog.campo_fechas_anuales_fijas.agregar_fecha(15, 12)
    dialog.campo_fechas_anuales_fijas.agregar_fecha(23, 3)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.tipo == TipoObligacion.RECURRENTE
    assert guardada.tipo_recurrencia == TipoRecurrencia.FECHAS_ANUALES_FIJAS
    assert deserializar_fechas_anuales(guardada.fechas_anuales_fijas) == [
        "06-15",
        "12-15",
        "03-23",
    ]
    session.close()


def test_guardar_fechas_anuales_fijas_con_lista_vacia_lanza_error_de_validacion(
    qtbot, monkeypatch
):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.campo_concepto.setText("Gastos de vestuario")
    dialog.campo_valor.setText("150000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_inicio.setDate(date(2026, 1, 1))
    indice_fechas_fijas = dialog.combo_tipo_recurrencia.findData("FECHAS_ANUALES_FIJAS")
    dialog.combo_tipo_recurrencia.setCurrentIndex(indice_fechas_fijas)
    dialog.campo_fechas_anuales_fijas.establecer_fechas_mm_dd([])

    with pytest.raises(ValueError, match="al menos una fecha"):
        dialog.guardar()


def test_obligacion_id_precarga_tipo_recurrencia_y_fechas_anuales_fijas(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Gastos de vestuario",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        fecha_inicio=date(2026, 1, 1),
        valor=Decimal("150000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        tipo_recurrencia=TipoRecurrencia.FECHAS_ANUALES_FIJAS,
        fechas_anuales_fijas='["06-15", "12-15", "03-23"]',
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(
        expediente_id=expediente_id, area="CIVIL_FAMILIA", obligacion_id=obligacion_id
    )
    qtbot.addWidget(dialog)

    assert dialog.combo_tipo_recurrencia.currentData() == "FECHAS_ANUALES_FIJAS"
    assert dialog.campo_fechas_anuales_fijas.fechas_mm_dd() == ["06-15", "12-15", "03-23"]
    assert dialog.campo_fechas_anuales_fijas.lista.item(0).text().startswith("15/06")


def test_reguardar_fechas_anuales_fijas_editada_no_las_revierte_a_mensual(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Gastos de vestuario",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        fecha_inicio=date(2026, 1, 1),
        valor=Decimal("150000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        tipo_recurrencia=TipoRecurrencia.FECHAS_ANUALES_FIJAS,
        fechas_anuales_fijas='["06-15", "12-15", "03-23"]',
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(
        expediente_id=expediente_id, area="CIVIL_FAMILIA", obligacion_id=obligacion_id
    )
    qtbot.addWidget(dialog)
    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(id=obligacion_id).one()
    assert guardada.tipo_recurrencia == TipoRecurrencia.FECHAS_ANUALES_FIJAS
    assert deserializar_fechas_anuales(guardada.fechas_anuales_fijas) == [
        "06-15",
        "12-15",
        "03-23",
    ]
    session.close()


def test_civil_familia_recurrente_fechas_fijas_sin_labels_huerfanas(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    indice_fechas_fijas = dialog.combo_tipo_recurrencia.findData("FECHAS_ANUALES_FIJAS")
    dialog.combo_tipo_recurrencia.setCurrentIndex(indice_fechas_fijas)

    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []


def test_grupo_beneficiario_visible_para_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.grupo_beneficiario.isVisible() is True
    # Desmarcado por defecto -- capturar el beneficiario es opcional, no cambia
    # el comportamiento de una obligacion que nunca lo necesito.
    assert dialog.grupo_beneficiario.isChecked() is False


def test_check_estudia_visible_solo_para_tipo_nino(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.grupo_beneficiario.setChecked(True)

    indice_nino = dialog.combo_tipo_beneficiario.findData("NINO")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_nino)
    assert dialog.check_estudia.isVisible() is True
    assert dialog.check_discapacidad_permanente.isVisible() is False

    indice_conyuge = dialog.combo_tipo_beneficiario.findData("CONYUGE")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_conyuge)
    assert dialog.check_estudia.isVisible() is False
    assert dialog.check_discapacidad_permanente.isVisible() is False


def test_check_discapacidad_permanente_visible_solo_para_tipo_nino_discapacidad(
    qtbot, monkeypatch
):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.grupo_beneficiario.setChecked(True)

    indice = dialog.combo_tipo_beneficiario.findData("NINO_DISCAPACIDAD")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice)
    assert dialog.check_discapacidad_permanente.isVisible() is True
    assert dialog.check_estudia.isVisible() is False


def test_guarda_obligacion_civil_familia_con_beneficiario_nino(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.campo_concepto.setText("Cuota alimentaria")
    dialog.campo_valor.setText("500000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_inicio.setDate(date(2026, 1, 1))
    dialog.campo_dia_pago.setValue(5)

    dialog.grupo_beneficiario.setChecked(True)
    indice_nino = dialog.combo_tipo_beneficiario.findData("NINO")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_nino)
    dialog.campo_nombre_beneficiario.setText("Juan Perez")
    dialog.campo_fecha_nacimiento_beneficiario.setDate(date(2015, 3, 10))
    dialog.check_estudia.setChecked(True)
    dialog.campo_relacion_demandante.setText("Hijo")

    obligacion_id = dialog.guardar()

    session = session_module.get_session()
    beneficiario = session.query(Beneficiario).filter_by(obligacion_id=obligacion_id).one()
    assert beneficiario.nombre == "Juan Perez"
    assert beneficiario.fecha_nacimiento == date(2015, 3, 10)
    assert beneficiario.tipo == TipoBeneficiario.NINO
    assert beneficiario.estudia is True
    assert beneficiario.discapacidad_permanente is None
    assert beneficiario.relacion_demandante == "Hijo"
    assert beneficiario.es_el_demandante is False
    session.close()


def test_guarda_obligacion_civil_familia_sin_marcar_beneficiario_no_crea_fila(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("427900.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 11, 20))

    obligacion_id = dialog.guardar()

    session = session_module.get_session()
    assert session.query(Beneficiario).filter_by(obligacion_id=obligacion_id).count() == 0
    session.close()


def test_guardar_beneficiario_marcado_sin_nombre_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Gastos medicos")
    dialog.campo_valor.setText("427900.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_origen.setDate(date(2025, 11, 20))
    dialog.grupo_beneficiario.setChecked(True)
    dialog.campo_nombre_beneficiario.setText("")

    with pytest.raises(ValueError):
        dialog.guardar()


def test_editar_obligacion_precarga_beneficiario_existente(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 5),
        fecha_inicio=date(2026, 1, 5),
        dia_pago=5,
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
    )
    session.add(obligacion)
    session.flush()
    session.add(
        Beneficiario(
            obligacion_id=obligacion.id,
            nombre="Maria Perez",
            fecha_nacimiento=date(2010, 6, 1),
            tipo=TipoBeneficiario.NINO_DISCAPACIDAD,
            discapacidad_permanente=True,
            relacion_demandante="Hija",
        )
    )
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(
        expediente_id=expediente_id, area="CIVIL_FAMILIA", obligacion_id=obligacion_id
    )
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.grupo_beneficiario.isChecked() is True
    assert dialog.campo_nombre_beneficiario.text() == "Maria Perez"
    assert dialog.combo_tipo_beneficiario.currentData() == "NINO_DISCAPACIDAD"
    assert dialog.check_discapacidad_permanente.isChecked() is True
    assert dialog.campo_relacion_demandante.text() == "Hija"
    fecha_nacimiento = dialog.campo_fecha_nacimiento_beneficiario.date()
    assert (fecha_nacimiento.year(), fecha_nacimiento.month(), fecha_nacimiento.day()) == (
        2010,
        6,
        1,
    )


def test_desmarcar_grupo_beneficiario_al_editar_elimina_beneficiario_existente(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 5),
        fecha_inicio=date(2026, 1, 5),
        dia_pago=5,
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
    )
    session.add(obligacion)
    session.flush()
    session.add(
        Beneficiario(
            obligacion_id=obligacion.id,
            nombre="Maria Perez",
            fecha_nacimiento=date(2010, 6, 1),
            tipo=TipoBeneficiario.NINO,
            estudia=False,
        )
    )
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(
        expediente_id=expediente_id, area="CIVIL_FAMILIA", obligacion_id=obligacion_id
    )
    qtbot.addWidget(dialog)
    dialog.grupo_beneficiario.setChecked(False)
    dialog.guardar()

    session = session_module.get_session()
    assert session.query(Beneficiario).filter_by(obligacion_id=obligacion_id).count() == 0
    session.close()


def test_fecha_corte_beneficiario_oculta_para_nino(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.grupo_beneficiario.setChecked(True)
    indice_nino = dialog.combo_tipo_beneficiario.findData("NINO")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_nino)

    assert dialog.check_fecha_corte_beneficiario.isVisible() is False


def test_fecha_corte_beneficiario_visible_para_conyuge_recurrente(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.grupo_beneficiario.setChecked(True)
    indice_conyuge = dialog.combo_tipo_beneficiario.findData("CONYUGE")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_conyuge)

    assert dialog.check_fecha_corte_beneficiario.isVisible() is True


def test_fecha_corte_beneficiario_oculta_para_conyuge_puntual(qtbot, monkeypatch):
    # La vigencia por beneficiario solo aplica a RECURRENTE -- una PUNTUAL no
    # tiene cuotas periodicas que topar.
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.grupo_beneficiario.setChecked(True)
    indice_conyuge = dialog.combo_tipo_beneficiario.findData("CONYUGE")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_conyuge)

    assert dialog.check_fecha_corte_beneficiario.isVisible() is False


def test_guardar_conyuge_recurrente_sin_fecha_de_corte_lanza_error(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.campo_concepto.setText("Cuota conyuge")
    dialog.campo_valor.setText("500000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_inicio.setDate(date(2026, 1, 1))
    dialog.campo_dia_pago.setValue(5)
    dialog.grupo_beneficiario.setChecked(True)
    indice_conyuge = dialog.combo_tipo_beneficiario.findData("CONYUGE")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_conyuge)
    dialog.campo_nombre_beneficiario.setText("Ana Perez")
    dialog.campo_fecha_nacimiento_beneficiario.setDate(date(1990, 1, 1))

    with pytest.raises(FechaCorteAlimentosRequeridaError):
        dialog.guardar()


def test_guardar_conyuge_recurrente_con_fecha_de_corte_persiste_fecha_fin(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.campo_concepto.setText("Cuota conyuge")
    dialog.campo_valor.setText("500000.00")
    dialog.campo_tasa.setText("6.00")
    dialog.campo_fecha_inicio.setDate(date(2026, 1, 1))
    dialog.campo_dia_pago.setValue(5)
    dialog.grupo_beneficiario.setChecked(True)
    indice_conyuge = dialog.combo_tipo_beneficiario.findData("CONYUGE")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_conyuge)
    dialog.campo_nombre_beneficiario.setText("Ana Perez")
    dialog.campo_fecha_nacimiento_beneficiario.setDate(date(1990, 1, 1))
    dialog.check_fecha_corte_beneficiario.setChecked(True)
    dialog.campo_fecha_corte_beneficiario.setDate(date(2030, 6, 15))

    obligacion_id = dialog.guardar()

    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(id=obligacion_id).one()
    assert obligacion.fecha_fin == date(2030, 6, 15)
    session.close()


def test_desmarcar_fecha_corte_beneficiario_al_cambiar_a_tipo_determinable(qtbot, monkeypatch):
    # Cambiar de CONYUGE (requiere fecha de corte) a NINO (no la requiere) debe
    # desmarcar el checkbox -- una fecha de corte que quedo marcada para un
    # tipo anterior no debe seguir aplicando en silencio al tipo nuevo.
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialog.grupo_beneficiario.setChecked(True)
    indice_conyuge = dialog.combo_tipo_beneficiario.findData("CONYUGE")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_conyuge)
    dialog.check_fecha_corte_beneficiario.setChecked(True)

    indice_nino = dialog.combo_tipo_beneficiario.findData("NINO")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_nino)

    assert dialog.check_fecha_corte_beneficiario.isChecked() is False


def test_editar_obligacion_precarga_fecha_corte_beneficiario_existente(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota conyuge",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 5),
        fecha_inicio=date(2026, 1, 5),
        fecha_fin=date(2030, 6, 15),
        dia_pago=5,
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
    )
    session.add(obligacion)
    session.flush()
    session.add(
        Beneficiario(
            obligacion_id=obligacion.id,
            nombre="Ana Perez",
            fecha_nacimiento=date(1990, 1, 1),
            tipo=TipoBeneficiario.CONYUGE,
        )
    )
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(
        expediente_id=expediente_id, area="CIVIL_FAMILIA", obligacion_id=obligacion_id
    )
    qtbot.addWidget(dialog)

    assert dialog.check_fecha_corte_beneficiario.isChecked() is True
    assert dialog.campo_fecha_corte_beneficiario.date().toPython() == date(2030, 6, 15)


def test_beneficiario_sin_labels_huerfanas(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.grupo_beneficiario.setChecked(True)
    indice_nino = dialog.combo_tipo_beneficiario.findData("NINO")
    dialog.combo_tipo_beneficiario.setCurrentIndex(indice_nino)

    assert _filas_con_etiqueta_huerfana(dialog.layout_beneficiario) == []


def test_casilla_de_demanda_contenciosa_no_aparece_fuera_de_tributario(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    assert dialog.check_demanda_contenciosa.isVisible() is False
    assert dialog.campo_fecha_admision_demanda.isVisible() is False
    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []


def test_obligacion_nueva_usa_la_exigibilidad_del_titulo_como_fecha_por_defecto(
    qtbot, monkeypatch
):
    expediente_id = _expediente_con_titulo(monkeypatch, date(2021, 6, 1))

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)

    assert dialog.campo_fecha_origen.date().toPython() == date(2021, 6, 1)
    assert dialog.campo_fecha_inicio.date().toPython() == date(2021, 6, 1)


def test_obligacion_nueva_sin_titulo_conserva_la_fecha_de_hoy(qtbot, monkeypatch):
    expediente_id = _expediente_con_titulo(monkeypatch, None)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)

    assert dialog.campo_fecha_origen.date().toPython() == date.today()


def test_editar_obligacion_no_sobrescribe_su_fecha_con_la_del_titulo(qtbot, monkeypatch):
    expediente_id = _expediente_con_titulo(monkeypatch, date(2021, 6, 1))
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Gastos medicos",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2025, 11, 20),
        valor=Decimal("1000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(
        expediente_id=expediente_id, area="CIVIL_FAMILIA", obligacion_id=obligacion_id
    )
    qtbot.addWidget(dialog)

    assert dialog.campo_fecha_origen.date().toPython() == date(2025, 11, 20)


# --- Sprint 131, bloque J: buena fe, equidad y base de costas del fruto civil -----------------


def _dialogo_fruto_civil(qtbot, monkeypatch, **kwargs):
    expediente_id = _expediente_de_prueba(monkeypatch)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, **kwargs)
    qtbot.addWidget(dialog)
    return expediente_id, dialog


def _guardada(expediente_id):
    session = session_module.get_session()
    try:
        return session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    finally:
        session.close()


def test_fruto_civil_muestra_los_parametros_de_fe_equidad_y_costas(qtbot, monkeypatch):
    _, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    dialog.show()
    assert dialog.combo_modo_buena_fe_frutos.isVisible() is False

    _seleccionar_fruto_civil(dialog)

    assert dialog.combo_modo_buena_fe_frutos.isVisible() is True
    assert dialog.check_descuento_equidad_frutos.isVisible() is True
    assert dialog.combo_base_costas_frutos.isVisible() is True
    # Por defecto: mala fe, base de costas = total de frutos; sin contestacion ni avaluo.
    assert dialog.combo_modo_buena_fe_frutos.currentData() == "MALA_FE"
    assert dialog.combo_base_costas_frutos.currentData() == "TOTAL_FRUTOS"
    assert dialog.campo_fecha_contestacion_frutos.isVisible() is False
    assert dialog.campo_avaluo_derecho_frutos.isVisible() is False
    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []

    dialog.combo_modo_buena_fe_frutos.setCurrentIndex(
        dialog.combo_modo_buena_fe_frutos.findData("BUENA_FE")
    )
    dialog.combo_base_costas_frutos.setCurrentIndex(
        dialog.combo_base_costas_frutos.findData("DERECHO_DISPUTADO")
    )
    assert dialog.campo_fecha_contestacion_frutos.isVisible() is True
    assert dialog.campo_avaluo_derecho_frutos.isVisible() is True
    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []


def test_guarda_fruto_civil_con_los_valores_por_defecto_de_fe_y_costas(qtbot, monkeypatch):
    expediente_id, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    _llenar_fruto_civil(dialog)

    dialog.guardar()

    guardada = _guardada(expediente_id)
    assert guardada.modo_buena_fe_frutos == "MALA_FE"
    assert guardada.fecha_contestacion_frutos is None
    assert guardada.descuento_equidad_frutos is False
    assert guardada.base_costas_frutos == "TOTAL_FRUTOS"
    assert guardada.avaluo_derecho_frutos is None


def test_guarda_fruto_civil_de_buena_fe_con_contestacion_equidad_y_costas(qtbot, monkeypatch):
    expediente_id, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    _llenar_fruto_civil(dialog)
    dialog.campo_gasto_conservacion.setText("")
    dialog.combo_modo_buena_fe_frutos.setCurrentIndex(
        dialog.combo_modo_buena_fe_frutos.findData("BUENA_FE")
    )
    dialog.campo_fecha_contestacion_frutos.setDate(date(2019, 3, 15))
    dialog.check_descuento_equidad_frutos.setChecked(True)
    dialog.combo_base_costas_frutos.setCurrentIndex(
        dialog.combo_base_costas_frutos.findData("DERECHO_DISPUTADO_MAS_FRUTOS")
    )
    dialog.campo_avaluo_derecho_frutos.setText("50000000.00")

    dialog.guardar()

    guardada = _guardada(expediente_id)
    assert guardada.modo_buena_fe_frutos == "BUENA_FE"
    assert guardada.fecha_contestacion_frutos == date(2019, 3, 15)
    assert guardada.descuento_equidad_frutos is True
    assert guardada.base_costas_frutos == "DERECHO_DISPUTADO_MAS_FRUTOS"
    assert guardada.avaluo_derecho_frutos == Decimal("50000000.00")


def test_guardar_fruto_civil_con_otra_base_de_costas_exige_el_avaluo(qtbot, monkeypatch):
    _, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    _llenar_fruto_civil(dialog)
    dialog.combo_base_costas_frutos.setCurrentIndex(
        dialog.combo_base_costas_frutos.findData("DERECHO_DISPUTADO")
    )

    with pytest.raises(ValueError, match="avalúo"):
        dialog.guardar()


def test_guardar_fruto_civil_con_equidad_y_gasto_de_conservacion_lanza_error(qtbot, monkeypatch):
    _, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    _llenar_fruto_civil(dialog)  # trae gasto de conservacion de 100.000
    dialog.check_descuento_equidad_frutos.setChecked(True)

    with pytest.raises(ValueError, match="equidad"):
        dialog.guardar()


def test_editar_fruto_civil_precarga_fe_equidad_y_costas(qtbot, monkeypatch):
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
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("0"),
        modo_buena_fe_frutos="BUENA_FE",
        fecha_contestacion_frutos=date(2019, 3, 15),
        descuento_equidad_frutos=True,
        base_costas_frutos="DERECHO_DISPUTADO",
        avaluo_derecho_frutos=Decimal("50000000.00"),
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    dialog = ObligacionFormDialog(expediente_id=expediente_id, obligacion_id=obligacion_id)
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.combo_modo_buena_fe_frutos.currentData() == "BUENA_FE"
    assert dialog.campo_fecha_contestacion_frutos.date().toPython() == date(2019, 3, 15)
    assert dialog.check_descuento_equidad_frutos.isChecked() is True
    assert dialog.combo_base_costas_frutos.currentData() == "DERECHO_DISPUTADO"
    assert dialog.campo_avaluo_derecho_frutos.text() == "50000000.00"
    assert dialog.campo_fecha_contestacion_frutos.isVisible() is True
    assert dialog.campo_avaluo_derecho_frutos.isVisible() is True


def test_guarda_fruto_civil_con_expensas_mejoras_y_criterio(qtbot, monkeypatch):
    expediente_id, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    _llenar_fruto_civil(dialog)
    dialog.combo_modo_buena_fe_frutos.setCurrentIndex(
        dialog.combo_modo_buena_fe_frutos.findData("BUENA_FE")
    )
    dialog.campo_fecha_contestacion_frutos.setDate(date(2019, 3, 15))
    dialog.campo_expensas_frutos.setPlainText("01/03/2019; 100000; predial")
    dialog.campo_mejoras_frutos.setPlainText("10/02/2019; 400000; 500000")
    dialog.combo_criterio_mejoras_frutos.setCurrentIndex(
        dialog.combo_criterio_mejoras_frutos.findData("MAYOR_VALOR_VENAL")
    )

    dialog.guardar()

    guardada = _guardada(expediente_id)
    assert guardada.expensas_frutos == "01/03/2019; 100000; predial"
    assert guardada.mejoras_frutos == "10/02/2019; 400000; 500000"
    assert guardada.criterio_mejoras_frutos == "MAYOR_VALOR_VENAL"


def test_fruto_civil_de_mala_fe_no_guarda_mejoras(qtbot, monkeypatch):
    expediente_id, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    _llenar_fruto_civil(dialog)
    dialog.campo_mejoras_frutos.setPlainText("10/02/2019; 400000")

    dialog.guardar()

    assert _guardada(expediente_id).mejoras_frutos is None


def test_guardar_fruto_civil_con_expensa_mal_escrita_lanza_error(qtbot, monkeypatch):
    _, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    _llenar_fruto_civil(dialog)
    dialog.campo_expensas_frutos.setPlainText("15/02/2019; mucho")

    with pytest.raises(ValueError, match="Monto"):
        dialog.guardar()


def _llenar_indemnizacion(dialog, variante="LUCRO_CESANTE_VICTIMA") -> None:
    dialog.combo_categoria.setCurrentIndex(
        dialog.combo_categoria.findData("INDEMNIZACION_PERJUICIOS")
    )
    dialog.campo_concepto.setText("Accidente de tránsito del 10/03/2020")
    dialog.campo_valor.setText("50000000.00")
    dialog.campo_fecha_origen.setDate(date(2020, 3, 10))
    dialog.combo_variante_indemnizacion.setCurrentIndex(
        dialog.combo_variante_indemnizacion.findData(variante)
    )


def test_indemnizacion_de_perjuicios_muestra_la_variante_y_oculta_tasas(qtbot, monkeypatch):
    _, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    dialog.show()
    assert dialog.combo_variante_indemnizacion.isVisible() is False

    dialog.combo_categoria.setCurrentIndex(
        dialog.combo_categoria.findData("INDEMNIZACION_PERJUICIOS")
    )

    assert dialog.combo_variante_indemnizacion.isVisible() is True
    assert dialog.label_nota_indemnizacion.isVisible() is True
    assert dialog.combo_tipo.isVisible() is False
    assert dialog.grupo_tasas_intereses.isVisible() is False
    assert dialog.grupo_beneficiario.isVisible() is False
    assert dialog.combo_modo_buena_fe_frutos.isVisible() is False
    assert [
        dialog.combo_variante_indemnizacion.itemData(i)
        for i in range(dialog.combo_variante_indemnizacion.count())
    ] == [
        "DANO_EMERGENTE",
        "LUCRO_CESANTE_VICTIMA",
        "LUCRO_CESANTE_FAMILIARES",
        "LUCRO_CESANTE_PENSIONADO",
    ]
    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []


def test_guarda_indemnizacion_de_perjuicios_con_su_variante(qtbot, monkeypatch):
    expediente_id, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    _llenar_indemnizacion(dialog)

    dialog.guardar()

    guardada = _guardada(expediente_id)
    assert guardada.categoria == "INDEMNIZACION_PERJUICIOS"
    assert guardada.variante_indemnizacion == "LUCRO_CESANTE_VICTIMA"
    assert guardada.tipo == TipoObligacion.PUNTUAL
    assert guardada.tasa_efectiva_anual == Decimal("0.00")
    assert guardada.aplica_indexacion_ipc is False


def test_editar_indemnizacion_de_perjuicios_precarga_la_variante(qtbot, monkeypatch):
    expediente_id, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    _llenar_indemnizacion(dialog, "LUCRO_CESANTE_PENSIONADO")
    obligacion_id = dialog.guardar()

    editor = ObligacionFormDialog(expediente_id=expediente_id, obligacion_id=obligacion_id)
    qtbot.addWidget(editor)
    editor.show()

    assert editor.combo_variante_indemnizacion.currentData() == "LUCRO_CESANTE_PENSIONADO"
    assert editor.combo_variante_indemnizacion.isVisible() is True


def test_otras_categorias_no_guardan_variante_de_indemnizacion(qtbot, monkeypatch):
    expediente_id, dialog = _dialogo_fruto_civil(qtbot, monkeypatch)
    _llenar_fruto_civil(dialog)

    dialog.guardar()

    assert _guardada(expediente_id).variante_indemnizacion is None
