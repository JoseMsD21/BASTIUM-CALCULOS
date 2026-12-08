"""Pruebas: sancionatorio.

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
    _filas_con_etiqueta_huerfana,
)


def test_guarda_obligacion_sancionatoria(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.SANCIONATORIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="SANCIONATORIO")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Multa SIC")
    dialog.campo_tasa.setText("0.00")
    dialog.campo_fecha_origen.setDate(date(2019, 6, 1))
    dialog.campo_cantidad_smlmv_uvt.setText("2")

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.cantidad_smlmv_uvt == Decimal("2")
    session.close()


def test_cantidad_smlmv_uvt_no_positiva_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.SANCIONATORIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="SANCIONATORIO")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Multa SIC")
    dialog.campo_tasa.setText("0.00")
    dialog.campo_fecha_origen.setDate(date(2019, 6, 1))
    dialog.campo_cantidad_smlmv_uvt.setText("0")

    with pytest.raises(ValueError):
        dialog.guardar()


def test_campos_sancionatorio_visibles_solo_para_esa_area(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.SANCIONATORIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="SANCIONATORIO")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_cantidad_smlmv_uvt.isVisible() is True
    assert dialog.campo_valor.isVisible() is False
    assert dialog.campo_honorarios_fijos.isVisible() is False


def test_indicador_unidad_muestra_smlmv_antes_del_corte(qtbot, monkeypatch):
    """Sprint 45: junto a `campo_cantidad_smlmv_uvt`, un indicador dinamico
    debe mostrar la unidad (SMLMV o UVT) que se aplicara segun la fecha de
    origen -- reutilizando el corte del 2020-01-01 ya resuelto en
    `smlmv_to_uvt.py`, sin duplicarlo en la UI."""
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.SANCIONATORIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="SANCIONATORIO")
    qtbot.addWidget(dialog)
    dialog.campo_fecha_origen.setDate(date(2019, 12, 31))

    assert "SMLMV" in dialog.label_unidad_smlmv_uvt.text()
    assert "UVT" not in dialog.label_unidad_smlmv_uvt.text()


def test_indicador_unidad_muestra_uvt_desde_el_corte(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.SANCIONATORIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="SANCIONATORIO")
    qtbot.addWidget(dialog)
    dialog.campo_fecha_origen.setDate(date(2020, 1, 1))

    assert "UVT" in dialog.label_unidad_smlmv_uvt.text()
    assert "SMLMV" not in dialog.label_unidad_smlmv_uvt.text()


def test_indicador_unidad_se_actualiza_en_vivo_al_cambiar_fecha(qtbot, monkeypatch):
    """El indicador debe reaccionar a `dateChanged` sin necesidad de guardar
    el formulario -- cambia de SMLMV a UVT y de vuelta, en el mismo dialogo."""
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.SANCIONATORIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="SANCIONATORIO")
    qtbot.addWidget(dialog)

    dialog.campo_fecha_origen.setDate(date(2015, 3, 10))
    assert "SMLMV" in dialog.label_unidad_smlmv_uvt.text()

    dialog.campo_fecha_origen.setDate(date(2023, 5, 20))
    assert "UVT" in dialog.label_unidad_smlmv_uvt.text()

    dialog.campo_fecha_origen.setDate(date(2010, 8, 1))
    assert "SMLMV" in dialog.label_unidad_smlmv_uvt.text()


def test_combo_tipo_no_ofrece_recurrente_para_sancionatorio(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.SANCIONATORIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="SANCIONATORIO")
    qtbot.addWidget(dialog)

    assert dialog.combo_tipo.count() == 1
    assert dialog.combo_tipo.itemData(0) == "PUNTUAL"


def test_sancionatorio_sin_labels_huerfanas_valor_y_nivel_riesgo_arl(qtbot, monkeypatch):
    """Definicion de Hecho del Sprint 39: en area SANCIONATORIO, 'Valor' y
    'Nivel de riesgo ARL' (los 2 casos originalmente reportados) no deben
    quedar como filas huerfanas -- ni ellos ni ningun otro campo del
    formulario."""
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.SANCIONATORIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="SANCIONATORIO")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_valor.isVisible() is False
    assert dialog.combo_nivel_riesgo_arl.isVisible() is False

    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []
    assert _filas_con_etiqueta_huerfana(dialog.layout_tasas_intereses) == []
    assert _filas_con_etiqueta_huerfana(dialog.layout_honorarios_costas) == []
