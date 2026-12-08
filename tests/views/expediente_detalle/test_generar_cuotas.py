"""Pruebas: generar cuotas.

Partido de `tests/views/test_expediente_detalle.py` (reorganización de tests, 2026-12-08)."""

from datetime import date

import database.session as session_module
from app.views.expediente_detalle import ExpedienteDetallePage
from database.models import (
    Obligacion,
)
from tests.views.expediente_detalle.ayudas import (
    _expediente_civil_con_obligacion_recurrente_con_reajuste,
    _expediente_civil_con_obligacion_recurrente_fechas_fijas,
    _expediente_con_obligacion,
)


def test_generar_cuotas_dispatcha_a_fechas_fijas_segun_tipo_recurrencia(qtbot, monkeypatch):
    """Definicion de Hecho del Sprint 73, verificada end-to-end a traves del
    boton 'Generar cuotas' (no solo del servicio directamente): una obligacion
    de gastos de vestuario con 3 fechas anuales fijas genera exactamente esas
    3 cuotas -- no las 12 que produciria generar_cuotas_mensuales si el boton
    no supiera distinguir el tipo_recurrencia."""
    expediente_id, obligacion_id = _expediente_civil_con_obligacion_recurrente_fechas_fijas(
        monkeypatch
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    fila = page._obligacion_ids_por_fila.index(obligacion_id)
    page.tabla_obligaciones.setCurrentCell(fila, 0)
    with qtbot.waitSignal(page.cuotas_generadas, timeout=5000):
        page._generar_cuotas()

    session = session_module.get_session()
    cuotas = (
        session.query(Obligacion).filter(Obligacion.obligacion_padre_id == obligacion_id).all()
    )
    session.close()
    assert len(cuotas) == 3
    assert {c.fecha_origen for c in cuotas} == {
        date(2026, 3, 22),
        date(2026, 6, 15),
        date(2026, 12, 15),
    }


def test_generar_cuotas_fechas_fijas_dos_veces_no_duplica_filas(qtbot, monkeypatch):
    expediente_id, obligacion_id = _expediente_civil_con_obligacion_recurrente_fechas_fijas(
        monkeypatch
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    fila = page._obligacion_ids_por_fila.index(obligacion_id)
    page.tabla_obligaciones.setCurrentCell(fila, 0)
    with qtbot.waitSignal(page.cuotas_generadas, timeout=5000):
        page._generar_cuotas()
    primer_conteo = page.tabla_obligaciones.rowCount()

    fila = page._obligacion_ids_por_fila.index(obligacion_id)
    page.tabla_obligaciones.setCurrentCell(fila, 0)
    with qtbot.waitSignal(page.cuotas_generadas, timeout=5000):
        page._generar_cuotas()

    assert page.tabla_obligaciones.rowCount() == primer_conteo


def test_generar_cuotas_sin_seleccion_muestra_advertencia(qtbot, monkeypatch):
    expediente_id, _obligacion_id = _expediente_civil_con_obligacion_recurrente_con_reajuste(
        monkeypatch
    )

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    page._generar_cuotas()

    assert len(avisos) == 1
    assert avisos[0][0] == "Seleccion requerida"


def test_generar_cuotas_persiste_y_refresca_la_tabla_de_obligaciones(qtbot, monkeypatch):
    expediente_id, obligacion_id = _expediente_civil_con_obligacion_recurrente_con_reajuste(
        monkeypatch
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    assert page.tabla_obligaciones.rowCount() == 1  # solo la obligacion RECURRENTE padre

    fila = page._obligacion_ids_por_fila.index(obligacion_id)
    page.tabla_obligaciones.setCurrentCell(fila, 0)
    with qtbot.waitSignal(page.cuotas_generadas, timeout=5000):
        page._generar_cuotas()

    # Nov/Dic 2024 (2) + Ene..Mar 2025 (3) = 5 cuotas + la obligacion padre = 6 filas.
    assert page.tabla_obligaciones.rowCount() == 6

    session = session_module.get_session()
    total_cuotas = (
        session.query(Obligacion).filter(Obligacion.obligacion_padre_id == obligacion_id).count()
    )
    session.close()
    assert total_cuotas == 5


def test_generar_cuotas_dos_veces_no_duplica_filas(qtbot, monkeypatch):
    expediente_id, obligacion_id = _expediente_civil_con_obligacion_recurrente_con_reajuste(
        monkeypatch
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    fila = page._obligacion_ids_por_fila.index(obligacion_id)
    page.tabla_obligaciones.setCurrentCell(fila, 0)
    with qtbot.waitSignal(page.cuotas_generadas, timeout=5000):
        page._generar_cuotas()
    primer_conteo = page.tabla_obligaciones.rowCount()

    fila = page._obligacion_ids_por_fila.index(obligacion_id)
    page.tabla_obligaciones.setCurrentCell(fila, 0)
    with qtbot.waitSignal(page.cuotas_generadas, timeout=5000):
        page._generar_cuotas()

    assert page.tabla_obligaciones.rowCount() == primer_conteo


def test_generar_cuotas_sobre_obligacion_sin_reajuste_muestra_advertencia(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)  # PUNTUAL, sin reajuste

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    page.tabla_obligaciones.setCurrentCell(0, 0)

    with qtbot.waitSignal(page.cuotas_generadas, timeout=5000):
        page._generar_cuotas()

    assert len(avisos) == 1
    assert avisos[0][0] == "No se pudo generar cuotas"
