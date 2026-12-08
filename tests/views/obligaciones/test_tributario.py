"""Pruebas: tributario.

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
    _dialog_impuesto_tributario,
    _expediente_de_prueba,
)


def test_guarda_obligacion_tributaria_con_proteccion_inflacion_uvr(qtbot, monkeypatch):
    # Sprint 43: la GUI debe persistir protegida_inflacion_uvr (prohibicion de doble
    # cobro en TributarioStrategy).
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    dialog.combo_categoria.setCurrentIndex(0)  # IMPUESTO_A_CARGO
    dialog.campo_concepto.setText("Impuesto de renta 2024")
    dialog.campo_valor.setText("10000000.00")
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))
    dialog.check_protegida_inflacion_uvr.setChecked(True)

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.protegida_inflacion_uvr is True
    session.close()


def test_guarda_obligacion_tributaria_impuesto_a_cargo(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    dialog.combo_categoria.setCurrentIndex(0)  # IMPUESTO_A_CARGO
    dialog.campo_concepto.setText("Impuesto de renta 2024")
    dialog.campo_valor.setText("10000000.00")
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.categoria == "IMPUESTO_A_CARGO"
    assert guardada.valor == Decimal("10000000.00")
    session.close()


def test_tributario_concepto_vacio_lanza_error_de_validacion(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    dialog.combo_categoria.setCurrentIndex(0)  # IMPUESTO_A_CARGO
    dialog.campo_concepto.setText("   ")
    dialog.campo_valor.setText("10000000.00")
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_tributario_fecha_origen_posterior_a_fecha_de_corte_lanza_error(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(
        monkeypatch, area=AreaDerecho.TRIBUTARIO
    )  # corte = 2026-06-01

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    dialog.combo_categoria.setCurrentIndex(0)  # IMPUESTO_A_CARGO
    dialog.campo_concepto.setText("Impuesto de renta 2026")
    dialog.campo_valor.setText("10000000.00")
    dialog.campo_fecha_origen.setDate(date(2026, 7, 1))  # posterior al corte

    import pytest

    with pytest.raises(ValueError):
        dialog.guardar()


def test_tributario_impuesto_a_cargo_valor_negativo_lanza_error(qtbot, monkeypatch):
    # Sprint 111 (regresion del Sprint 24): _guardar_tributario no validaba
    # signo/rango de ningun campo numerico, a diferencia de las demas areas.
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    dialog.combo_categoria.setCurrentIndex(0)  # IMPUESTO_A_CARGO
    dialog.campo_concepto.setText("Impuesto de renta 2024")
    dialog.campo_valor.setText("-10000000.00")
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    import pytest

    with pytest.raises(ValueError, match="mayor que cero"):
        dialog.guardar()


def test_tributario_impuesto_a_cargo_valor_cero_lanza_error(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    dialog.combo_categoria.setCurrentIndex(0)  # IMPUESTO_A_CARGO
    dialog.campo_concepto.setText("Impuesto de renta 2024")
    dialog.campo_valor.setText("0.00")
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    import pytest

    with pytest.raises(ValueError, match="mayor que cero"):
        dialog.guardar()


def test_tributario_base_sancion_extemporaneidad_negativa_lanza_error(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    indice = dialog.combo_categoria.findData("SANCION_EXTEMPORANEIDAD")
    dialog.combo_categoria.setCurrentIndex(indice)
    dialog.campo_concepto.setText("Sancion extemporaneidad renta 2024")
    dialog.campo_base_sancion.setText("-10000000.00")
    dialog.campo_meses_extemporaneidad.setValue(2)
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    import pytest

    with pytest.raises(ValueError, match="mayor que cero"):
        dialog.guardar()


def test_tributario_base_sancion_inexactitud_negativa_lanza_error(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    indice = dialog.combo_categoria.findData("SANCION_INEXACTITUD")
    dialog.combo_categoria.setCurrentIndex(indice)
    dialog.campo_concepto.setText("Sancion inexactitud renta 2024")
    dialog.campo_base_sancion.setText("-5000000.00")
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    import pytest

    with pytest.raises(ValueError, match="mayor que cero"):
        dialog.guardar()


def test_tributario_base_sancion_error_aritmetico_negativa_lanza_error(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    indice = dialog.combo_categoria.findData("SANCION_ERROR_ARITMETICO")
    dialog.combo_categoria.setCurrentIndex(indice)
    dialog.campo_concepto.setText("Sancion error aritmetico renta 2024")
    dialog.campo_base_sancion.setText("-1000000.00")
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    import pytest

    with pytest.raises(ValueError, match="mayor que cero"):
        dialog.guardar()


@pytest.mark.parametrize(
    "campo_negativo",
    [
        "campo_ingresos_brutos",
        "campo_devoluciones",
        "campo_costos",
        "campo_deducciones",
        "campo_rentas_exentas",
    ],
)
def test_tributario_renta_liquida_campo_negativo_lanza_error(qtbot, monkeypatch, campo_negativo):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    indice = dialog.combo_categoria.findData("RENTA_LIQUIDA")
    dialog.combo_categoria.setCurrentIndex(indice)
    dialog.campo_concepto.setText("Renta liquida gravable 2024")
    dialog.campo_ingresos_brutos.setText("100000000.00")
    dialog.campo_devoluciones.setText("0.00")
    dialog.campo_costos.setText("40000000.00")
    dialog.campo_deducciones.setText("20000000.00")
    dialog.campo_rentas_exentas.setText("5000000.00")
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))
    getattr(dialog, campo_negativo).setText("-1.00")

    with pytest.raises(ValueError, match="no puede ser negativo"):
        dialog.guardar()


def test_tributario_renta_liquida_devoluciones_en_cero_no_lanza_error(qtbot, monkeypatch):
    # Cero es un valor valido para estos 5 campos (ej. sin devoluciones ese
    # periodo) -- solo lo negativo debe rechazarse.
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    indice = dialog.combo_categoria.findData("RENTA_LIQUIDA")
    dialog.combo_categoria.setCurrentIndex(indice)
    dialog.campo_concepto.setText("Renta liquida gravable 2024")
    dialog.campo_ingresos_brutos.setText("100000000.00")
    dialog.campo_devoluciones.setText("0.00")
    dialog.campo_costos.setText("40000000.00")
    dialog.campo_deducciones.setText("20000000.00")
    dialog.campo_rentas_exentas.setText("0.00")
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.rentas_exentas == Decimal("0.00")
    session.close()


def test_guarda_sancion_extemporaneidad_con_meses_de_atraso(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    indice = dialog.combo_categoria.findData("SANCION_EXTEMPORANEIDAD")
    dialog.combo_categoria.setCurrentIndex(indice)
    dialog.campo_concepto.setText("Sancion extemporaneidad renta 2024")
    dialog.campo_base_sancion.setText("10000000.00")
    dialog.campo_meses_extemporaneidad.setValue(2)
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.categoria == "SANCION_EXTEMPORANEIDAD"
    assert guardada.base_sancion_tributaria == Decimal("10000000.00")
    assert guardada.meses_extemporaneidad == 2
    session.close()


def test_guarda_sancion_inexactitud_agravada(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    indice = dialog.combo_categoria.findData("SANCION_INEXACTITUD")
    dialog.combo_categoria.setCurrentIndex(indice)
    dialog.campo_concepto.setText("Sancion inexactitud renta 2024")
    dialog.campo_base_sancion.setText("5000000.00")
    dialog.check_sancion_agravada.setChecked(True)
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.categoria == "SANCION_INEXACTITUD"
    assert guardada.sancion_agravada is True
    session.close()


def test_guarda_renta_liquida_con_los_5_campos(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    indice = dialog.combo_categoria.findData("RENTA_LIQUIDA")
    dialog.combo_categoria.setCurrentIndex(indice)
    dialog.campo_concepto.setText("Renta liquida gravable 2024")
    dialog.campo_ingresos_brutos.setText("100000000.00")
    dialog.campo_devoluciones.setText("0.00")
    dialog.campo_costos.setText("40000000.00")
    dialog.campo_deducciones.setText("20000000.00")
    dialog.campo_rentas_exentas.setText("5000000.00")
    dialog.campo_fecha_origen.setDate(date(2024, 3, 1))

    dialog.guardar()

    session = session_module.get_session()
    guardada = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    assert guardada.categoria == "RENTA_LIQUIDA"
    assert guardada.ingresos_brutos == Decimal("100000000.00")
    assert guardada.rentas_exentas == Decimal("5000000.00")
    session.close()


def test_campos_de_sancion_ocultos_al_elegir_impuesto_a_cargo(qtbot, monkeypatch):
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="TRIBUTARIO")
    qtbot.addWidget(dialog)
    dialog.show()
    indice = dialog.combo_categoria.findData("IMPUESTO_A_CARGO")
    dialog.combo_categoria.setCurrentIndex(indice)

    assert dialog.campo_valor.isVisible()
    assert not dialog.campo_base_sancion.isVisible()
    assert not dialog.campo_ingresos_brutos.isVisible()


def test_guarda_y_precarga_la_fecha_de_ejecutoria(qtbot, monkeypatch):
    dialog, expediente_id = _dialog_impuesto_tributario(qtbot, monkeypatch)
    dialog.check_demanda_contenciosa.setChecked(True)
    dialog.campo_fecha_admision_demanda.setDate(date(2022, 3, 5))
    dialog.campo_fecha_ejecutoria.establecer_fecha(date(2024, 3, 20))
    obligacion_id = dialog.guardar()

    editar = ObligacionFormDialog(
        expediente_id=expediente_id, area="TRIBUTARIO", obligacion_id=obligacion_id
    )
    qtbot.addWidget(editar)
    assert editar.campo_fecha_ejecutoria.fecha() == date(2024, 3, 20)
    assert editar.campo_fecha_notificacion_sentencia.fecha() is None


def test_editar_obligacion_con_demanda_precarga_casilla_y_fechas(qtbot, monkeypatch):
    dialog, expediente_id = _dialog_impuesto_tributario(qtbot, monkeypatch)
    dialog.check_demanda_contenciosa.setChecked(True)
    dialog.campo_fecha_admision_demanda.setDate(date(2022, 3, 5))
    dialog.campo_fecha_notificacion_sentencia.establecer_fecha(date(2024, 3, 10))
    obligacion_id = dialog.guardar()

    editar = ObligacionFormDialog(
        expediente_id=expediente_id, area="TRIBUTARIO", obligacion_id=obligacion_id
    )
    qtbot.addWidget(editar)
    editar.show()
    assert editar.check_demanda_contenciosa.isChecked() is True
    assert editar.campo_fecha_admision_demanda.date().toPython() == date(2022, 3, 5)
    assert editar.campo_fecha_notificacion_sentencia.fecha() == date(2024, 3, 10)
    assert editar.campo_fecha_admision_demanda.isVisible() is True
