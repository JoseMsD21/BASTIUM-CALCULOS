"""Ayudantes compartidos por las pruebas de esta carpeta.

Partido de `tests/views/test_obligaciones.py` (reorganización de tests, 2026-12-08)."""

from datetime import date

from PySide6.QtWidgets import QFormLayout

from app.views.obligaciones import ObligacionFormDialog
from database.models import (
    AreaDerecho,
    Expediente,
)
from tests.views.conftest import crear_sesion_en_memoria


def _filas_con_etiqueta_huerfana(layout: QFormLayout) -> list[str]:
    """Devuelve el texto de cada etiqueta de `layout` cuya visibilidad no
    coincide con la de su widget de campo (Sprint 39): una fila "huerfana" es
    una etiqueta visible sin su campo (o viceversa), que es exactamente el
    bug que produce QFormLayout.addRow(str, widget) + widget.setVisible(...)
    suelto sin ocultar tambien la etiqueta generada."""
    huerfanas = []
    for fila in range(layout.rowCount()):
        item_etiqueta = layout.itemAt(fila, QFormLayout.ItemRole.LabelRole)
        item_campo = layout.itemAt(fila, QFormLayout.ItemRole.FieldRole)
        if item_etiqueta is None or item_campo is None:
            continue
        etiqueta = item_etiqueta.widget()
        campo = item_campo.widget()
        if etiqueta is None or campo is None:
            continue
        if etiqueta.isVisible() != campo.isVisible():
            huerfanas.append(etiqueta.text())
    return huerfanas


def _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA) -> int:
    session = crear_sesion_en_memoria(monkeypatch)
    expediente = Expediente(
        radicado="2026-010",
        demandante="Ana",
        demandado="Luis",
        area_derecho=area,
        fecha_corte_default=date(2026, 6, 1),
    )
    session.add(expediente)
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _dialog_impuesto_tributario(qtbot, monkeypatch) -> tuple[ObligacionFormDialog, int]:
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)
    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.combo_categoria.setCurrentIndex(dialog.combo_categoria.findData("IMPUESTO_A_CARGO"))
    dialog.campo_concepto.setText("Impuesto de renta 2022")
    dialog.campo_valor.setText("10000000.00")
    dialog.campo_fecha_origen.setDate(date(2022, 2, 1))
    return dialog, expediente_id


def _expediente_con_titulo(monkeypatch, fecha_exigibilidad) -> int:
    session = crear_sesion_en_memoria(monkeypatch)
    expediente = Expediente(
        radicado="2026-106",
        demandante="Ana",
        demandado="Luis",
        area_derecho=AreaDerecho.CIVIL_FAMILIA,
        fecha_corte_default=date(2026, 6, 1),
        fecha_exigibilidad=fecha_exigibilidad,
    )
    session.add(expediente)
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _seleccionar_fruto_civil(dialog) -> None:
    dialog.combo_categoria.setCurrentIndex(dialog.combo_categoria.findData("FRUTO_CIVIL"))


def _llenar_fruto_civil(dialog) -> None:
    _seleccionar_fruto_civil(dialog)
    dialog.campo_concepto.setText("Frutos del apartamento 301")
    dialog.campo_valor.setText("1000000.00")
    dialog.campo_fecha_referencia_canon.setDate(date(2019, 1, 31))
    dialog.campo_fecha_origen.setDate(date(2019, 2, 1))
    dialog.campo_fecha_fin.setDate(date(2019, 4, 30))
    dialog.campo_gasto_conservacion.setText("100000.00")
