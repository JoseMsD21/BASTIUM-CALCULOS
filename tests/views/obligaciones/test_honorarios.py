"""Pruebas: honorarios.

Partido de `tests/views/test_obligaciones.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from decimal import Decimal

import pytest
from PySide6.QtWidgets import QGridLayout

import database.session as session_module
from app.views.obligaciones import ObligacionFormDialog
from database.models import (
    AreaDerecho,
    Obligacion,
)
from tests.views.obligaciones.ayudas import (
    _expediente_de_prueba,
)


def test_combo_tipo_accion_proceso_no_ofrece_opciones_de_otra_area(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.HONORARIOS)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="HONORARIOS")
    qtbot.addWidget(dialog)

    assert dialog.combo_tipo_accion_proceso.findData("CHEQUES") == -1
    assert dialog.combo_tipo_accion_proceso.findData("honorarios_profesionales") >= 0


def test_guarda_obligacion_honorarios_con_costas(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.HONORARIOS)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="HONORARIOS")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Honorarios proceso ejecutivo")
    dialog.campo_tasa.setText("0.00")
    dialog.campo_fecha_origen.setDate(date(2026, 1, 1))
    dialog.campo_honorarios_fijos.setText("1000000.00")
    dialog.campo_cuota_litis_pct.setText("20.00")
    dialog.campo_beneficio_obtenido.setText("10000000.00")
    dialog.campo_costas_pct.setText("5.00")

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.honorarios_fijos_pactados == Decimal("1000000.00")
    assert guardada.cuota_litis_pactada_pct == Decimal("20.00")
    assert guardada.beneficio_obtenido == Decimal("10000000.00")
    assert guardada.costas_pct_manual == Decimal("5.00")
    session.close()


def test_guarda_obligacion_honorarios_sin_costas_queda_en_none(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.HONORARIOS)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="HONORARIOS")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Honorarios sin costas")
    dialog.campo_tasa.setText("0.00")
    dialog.campo_fecha_origen.setDate(date(2026, 1, 1))
    dialog.campo_honorarios_fijos.setText("500000.00")
    dialog.campo_cuota_litis_pct.setText("10.00")
    dialog.campo_beneficio_obtenido.setText("5000000.00")

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.costas_pct_manual is None
    session.close()


def test_campos_honorarios_visibles_solo_para_esa_area(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.HONORARIOS)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="HONORARIOS")
    qtbot.addWidget(dialog)
    dialog.show()

    assert dialog.campo_honorarios_fijos.isVisible() is True
    assert dialog.campo_cuota_litis_pct.isVisible() is True
    assert dialog.campo_beneficio_obtenido.isVisible() is True
    assert dialog.campo_costas_pct.isVisible() is True
    assert dialog.campo_valor.isVisible() is False
    assert dialog.campo_cantidad_smlmv_uvt.isVisible() is False


def test_combo_tipo_no_ofrece_recurrente_para_honorarios(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.HONORARIOS)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="HONORARIOS")
    qtbot.addWidget(dialog)

    assert dialog.combo_tipo.count() == 1
    assert dialog.combo_tipo.itemData(0) == "PUNTUAL"


def test_honorarios_con_beneficio_obtenido_invalido_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.HONORARIOS)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="HONORARIOS")
    qtbot.addWidget(dialog)
    dialog.combo_tipo.setCurrentIndex(0)  # PUNTUAL
    dialog.campo_concepto.setText("Honorarios proceso ejecutivo")
    dialog.campo_tasa.setText("0.00")
    dialog.campo_fecha_origen.setDate(date(2026, 1, 1))
    dialog.campo_honorarios_fijos.setText("1000000.00")
    dialog.campo_cuota_litis_pct.setText("20.00")
    dialog.campo_beneficio_obtenido.setText("no es un numero")

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_cuota_litis_fuera_de_rango_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.HONORARIOS)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="HONORARIOS")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Honorarios proceso ejecutivo")
    dialog.campo_tasa.setText("0.00")
    dialog.campo_fecha_origen.setDate(date(2026, 1, 1))
    dialog.campo_honorarios_fijos.setText("1000000.00")
    dialog.campo_cuota_litis_pct.setText("150.00")
    dialog.campo_beneficio_obtenido.setText("10000000.00")

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_costas_pct_fuera_de_rango_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.HONORARIOS)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="HONORARIOS")
    qtbot.addWidget(dialog)
    dialog.campo_concepto.setText("Honorarios proceso ejecutivo")
    dialog.campo_tasa.setText("0.00")
    dialog.campo_fecha_origen.setDate(date(2026, 1, 1))
    dialog.campo_honorarios_fijos.setText("1000000.00")
    dialog.campo_cuota_litis_pct.setText("20.00")
    dialog.campo_beneficio_obtenido.setText("10000000.00")
    dialog.campo_costas_pct.setText("-5.00")

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


@pytest.mark.parametrize("area", list(AreaDerecho))
def test_grid_de_secciones_tiene_2_columnas_y_boton_fuera_del_scroll(qtbot, monkeypatch, area):
    """Sprint 72: "Datos basicos" y "Tasas e intereses" quedan lado a lado (misma
    fila, columnas distintas) en vez de apiladas verticalmente, para que el
    dialogo no crezca tanto en alto que "Guardar" quede fuera de la vista.
    "Honorarios y costas" queda debajo de "Datos basicos", en su misma columna
    (solo ocupa espacio cuando el area es Honorarios). El grid vive dentro de
    `area_desplazable_secciones` (un QScrollArea, agregado tras code review de
    Sprint 72: ver el comentario junto a su construccion en obligaciones.py) --
    "Guardar" queda FUERA de ese QScrollArea, en el QVBoxLayout externo del
    dialogo, para permanecer siempre visible sin importar la posicion del
    scroll. Parametrizado sobre las 6 areas porque la combinacion de filas/
    columnas visibles varia por area (ej. Honorarios es la unica con las 3
    secciones visibles a la vez)."""
    expediente_id = _expediente_de_prueba(monkeypatch, area=area)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area=area.value)
    qtbot.addWidget(dialog)

    grid = dialog.area_desplazable_secciones.widget().layout()
    assert isinstance(grid, QGridLayout)

    fila_datos, columna_datos, _, _ = grid.getItemPosition(
        grid.indexOf(dialog.grupo_datos_basicos)
    )
    fila_tasas, columna_tasas, _, _ = grid.getItemPosition(
        grid.indexOf(dialog.grupo_tasas_intereses)
    )
    fila_honorarios, columna_honorarios, _, _ = grid.getItemPosition(
        grid.indexOf(dialog.grupo_honorarios_costas)
    )

    # Datos basicos y Tasas e intereses: misma fila, columna distinta (lado a lado).
    assert fila_datos == fila_tasas
    assert columna_datos != columna_tasas

    # Honorarios y costas: debajo de Datos basicos, en su misma columna.
    assert columna_honorarios == columna_datos
    assert fila_honorarios != fila_datos

    # El boton Guardar no vive en el grid -- queda en el layout externo del dialogo.
    assert grid.indexOf(dialog.boton_guardar) == -1
    layout_externo = dialog.layout()
    assert layout_externo.indexOf(dialog.boton_guardar) != -1
    assert layout_externo.indexOf(dialog.area_desplazable_secciones) != -1
