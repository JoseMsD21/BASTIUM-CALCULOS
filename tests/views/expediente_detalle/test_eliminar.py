"""Pruebas: eliminar.

Partido de `tests/views/test_expediente_detalle.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from decimal import Decimal

from PySide6.QtWidgets import QMessageBox

import database.session as session_module
from app.views.expediente_detalle import ExpedienteDetallePage
from database.models import (
    Obligacion,
)
from tests.views.expediente_detalle.ayudas import (
    _agregar_hora_extra_hed,
    _expediente_civil_con_obligacion_recurrente_con_reajuste,
    _expediente_con_obligacion,
    _expediente_laboral_sin_mora,
)


def test_eliminar_evento_laboral_lo_quita_de_la_tabla(qtbot, monkeypatch):
    from database.models import EventoLaboral, TipoEventoLaboral

    expediente_id = _expediente_laboral_sin_mora(monkeypatch)
    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    session.add(
        EventoLaboral(
            obligacion_id=obligacion.id,
            tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
            fecha_inicio=date(2020, 5, 1),
            fecha_fin=date(2020, 5, 4),
        )
    )
    session.commit()
    session.close()

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.Yes,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    assert page.tabla_eventos_laborales.rowCount() == 1

    session = session_module.get_session()
    evento_id = session.query(EventoLaboral).filter_by(obligacion_id=obligacion.id).one().id
    session.close()

    page._eliminar_evento_laboral(evento_id)

    assert page.tabla_eventos_laborales.rowCount() == 0
    session = session_module.get_session()
    assert session.query(EventoLaboral).count() == 0
    session.close()


def test_eliminar_evento_laboral_cancelado_no_lo_elimina(qtbot, monkeypatch):
    from database.models import EventoLaboral, TipoEventoLaboral

    expediente_id = _expediente_laboral_sin_mora(monkeypatch)
    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    session.add(
        EventoLaboral(
            obligacion_id=obligacion.id,
            tipo=TipoEventoLaboral.INCAPACIDAD_COMUN,
            fecha_inicio=date(2020, 5, 1),
            fecha_fin=date(2020, 5, 4),
        )
    )
    session.commit()
    session.close()

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.No,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    session = session_module.get_session()
    evento_id = session.query(EventoLaboral).filter_by(obligacion_id=obligacion.id).one().id
    session.close()

    page._eliminar_evento_laboral(evento_id)

    session = session_module.get_session()
    assert session.query(EventoLaboral).count() == 1
    session.close()


def test_eliminar_obligacion_simple_la_quita_de_la_tabla_y_la_base(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.Yes,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    assert page.tabla_obligaciones.rowCount() == 1
    obligacion_id = page._obligacion_ids_por_fila[0]

    page._eliminar_obligacion(obligacion_id)

    assert page.tabla_obligaciones.rowCount() == 0
    session = session_module.get_session()
    assert session.query(Obligacion).count() == 0
    session.close()


def test_eliminar_obligacion_cancelada_no_la_elimina(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.No,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    obligacion_id = page._obligacion_ids_por_fila[0]

    page._eliminar_obligacion(obligacion_id)

    assert page.tabla_obligaciones.rowCount() == 1
    session = session_module.get_session()
    assert session.query(Obligacion).count() == 1
    session.close()


def test_eliminar_obligacion_con_abonos_los_elimina_en_cascada(qtbot, monkeypatch):
    from database.models import Abono

    expediente_id = _expediente_con_obligacion(monkeypatch)
    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    session.add(
        Abono(obligacion_id=obligacion.id, fecha=date(2026, 1, 10), monto=Decimal("50000.00"))
    )
    session.add(
        Abono(obligacion_id=obligacion.id, fecha=date(2026, 2, 10), monto=Decimal("30000.00"))
    )
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.Yes,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    page._eliminar_obligacion(obligacion_id)

    session = session_module.get_session()
    assert session.query(Obligacion).count() == 0
    assert session.query(Abono).count() == 0
    session.close()


def test_eliminar_obligacion_con_abonos_refresca_la_tabla_de_abonos(qtbot, monkeypatch):
    """Regresion directa de un bug reportado en produccion (2026-08-12):
    eliminar una obligacion borraba sus abonos en cascada en la base de
    datos, pero _eliminar_obligacion solo llamaba _refrescar_obligaciones()
    -- tabla_abonos se quedaba mostrando la fila fantasma del abono ya
    borrado, con su boton "Eliminar" todavia conectado a un abono_id que ya
    no existia. Un clic ahi disparaba session.delete(None) ->
    UnmappedInstanceError (traceback crudo, reportado por el usuario)."""
    from database.models import Abono

    expediente_id = _expediente_con_obligacion(monkeypatch)
    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    session.add(
        Abono(obligacion_id=obligacion.id, fecha=date(2026, 1, 10), monto=Decimal("50000.00"))
    )
    session.commit()
    obligacion_id = obligacion.id
    session.close()

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.Yes,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    assert page.tabla_abonos.rowCount() == 1

    page._eliminar_obligacion(obligacion_id)

    assert page.tabla_obligaciones.rowCount() == 0
    assert page.tabla_abonos.rowCount() == 0


def test_eliminar_abono_con_id_inexistente_no_crashea(qtbot, monkeypatch):
    """El caso puntual que reprodujo el traceback real: llamar
    _eliminar_abono con un id que ya no existe (fila fantasma tras un
    refresco que no llego a tiempo, o dos ventanas/clics compitiendo) debe
    avisar y refrescar, no lanzar UnmappedInstanceError."""
    expediente_id = _expediente_con_obligacion(monkeypatch)

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.Yes,
    )
    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.information",
        lambda *a, **k: avisos.append(a) or QMessageBox.StandardButton.Ok,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    page._eliminar_abono(999999)  # id que nunca existio

    assert len(avisos) == 1


def test_eliminar_evento_laboral_con_id_inexistente_no_crashea(qtbot, monkeypatch):
    expediente_id = _expediente_laboral_sin_mora(monkeypatch)

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.Yes,
    )
    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.information",
        lambda *a, **k: avisos.append(a) or QMessageBox.StandardButton.Ok,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    page._eliminar_evento_laboral(999999)

    assert len(avisos) == 1


def test_eliminar_obligacion_con_id_inexistente_no_crashea(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.information",
        lambda *a, **k: avisos.append(a) or QMessageBox.StandardButton.Ok,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    page._eliminar_obligacion(999999)

    assert len(avisos) == 1


def test_eliminar_obligacion_recurrente_con_cuotas_hijas_las_elimina_todas(qtbot, monkeypatch):
    """Caso especial del Sprint 60: obligacion_padre_id NO es una relationship()
    de SQLAlchemy (ver comentario en database/models.py cerca de esa columna),
    asi que las cuotas hijas generadas por generar_cuotas_mensuales (Sprint 41)
    no se borran por cascada del ORM -- _eliminar_obligacion debe consultarlas
    y borrarlas explicitamente. Este test genera cuotas REALES (mismo fixture
    y flujo que los tests de "Generar cuotas" de arriba), no un mock."""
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
    assert page.tabla_obligaciones.rowCount() == 6  # obligacion padre + 5 cuotas

    session = session_module.get_session()
    total_cuotas = (
        session.query(Obligacion).filter(Obligacion.obligacion_padre_id == obligacion_id).count()
    )
    session.close()
    assert total_cuotas == 5  # confirma que las cuotas realmente se generaron

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.Yes,
    )

    page._eliminar_obligacion(obligacion_id)

    assert page.tabla_obligaciones.rowCount() == 0
    session = session_module.get_session()
    # Ni la obligacion padre ni ninguna de sus 5 cuotas hijas sobreviven.
    assert session.query(Obligacion).count() == 0
    session.close()


def test_eliminar_abono_lo_quita_de_la_tabla_y_la_base(qtbot, monkeypatch):
    from database.models import Abono

    expediente_id = _expediente_con_obligacion(monkeypatch)
    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    abono = Abono(obligacion_id=obligacion.id, fecha=date(2026, 1, 10), monto=Decimal("50000.00"))
    session.add(abono)
    session.commit()
    abono_id = abono.id
    session.close()

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.Yes,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    assert page.tabla_abonos.rowCount() == 1

    page._eliminar_abono(abono_id)

    assert page.tabla_abonos.rowCount() == 0
    session = session_module.get_session()
    assert session.query(Abono).count() == 0
    session.close()


def test_eliminar_abono_cancelado_no_lo_elimina(qtbot, monkeypatch):
    from database.models import Abono

    expediente_id = _expediente_con_obligacion(monkeypatch)
    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    abono = Abono(obligacion_id=obligacion.id, fecha=date(2026, 1, 10), monto=Decimal("50000.00"))
    session.add(abono)
    session.commit()
    abono_id = abono.id
    session.close()

    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.No,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    page._eliminar_abono(abono_id)

    session = session_module.get_session()
    assert session.query(Abono).count() == 1
    session.close()


def test_eliminar_hora_extra_la_quita_de_la_tabla(qtbot, monkeypatch):
    from database.models import HoraExtraLaboral

    expediente_id = _expediente_laboral_sin_mora(monkeypatch)
    hora_extra_id = _agregar_hora_extra_hed(expediente_id)
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.question",
        lambda *a, **k: QMessageBox.StandardButton.Yes,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    page._eliminar_hora_extra_laboral(hora_extra_id)

    assert page.tabla_horas_extra_laborales.rowCount() == 0
    session = session_module.get_session()
    assert session.query(HoraExtraLaboral).count() == 0
    session.close()
