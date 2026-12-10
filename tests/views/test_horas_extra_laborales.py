"""Sprint 95 (conexion a la UI): dialogo para registrar horas extra
(HED/HEN/HEFD/HEFN) en una obligacion Laboral."""

from datetime import date
from decimal import Decimal

import pytest

import database.session as session_module
from app.views.horas_extra_laborales import HoraExtraLaboralFormDialog
from database.models import (
    AreaDerecho,
    Expediente,
    HoraExtraLaboral,
    Obligacion,
    TipoObligacion,
)
from tests.views.conftest import crear_sesion_en_memoria


def _obligacion_laboral_de_prueba(monkeypatch) -> int:
    session = crear_sesion_en_memoria(monkeypatch)
    expediente = Expediente(
        radicado="2026-095",
        demandante="Trabajador",
        demandado="Empleador SAS",
        area_derecho=AreaDerecho.LABORAL,
        fecha_corte_default=date(2026, 6, 1),
    )
    session.add(expediente)
    session.flush()
    obligacion = Obligacion(
        expediente_id=expediente.id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Liquidacion de contrato",
        categoria="LIQUIDACION_CONTRATO_LABORAL",
        fecha_origen=date(2024, 1, 1),
        valor=Decimal("3000000.00"),
        tasa_efectiva_anual=Decimal("0.00"),
        fecha_inicio=date(2024, 1, 1),
        fecha_fin=date(2025, 12, 31),
    )
    session.add(obligacion)
    session.commit()
    obligacion_id = obligacion.id
    session.close()
    return obligacion_id


def _dialogo(qtbot, monkeypatch) -> tuple[HoraExtraLaboralFormDialog, int]:
    obligacion_id = _obligacion_laboral_de_prueba(monkeypatch)
    dialogo = HoraExtraLaboralFormDialog(obligacion_id=obligacion_id)
    qtbot.addWidget(dialogo)
    dialogo.show()
    return dialogo, obligacion_id


def _seleccionar_concepto(dialogo, codigo: str) -> None:
    dialogo.combo_concepto.setCurrentIndex(dialogo.combo_concepto.findData(codigo))


def _guardada(obligacion_id: int) -> HoraExtraLaboral:
    session = session_module.get_session()
    fila = session.query(HoraExtraLaboral).filter_by(obligacion_id=obligacion_id).one()
    session.close()
    return fila


def test_combo_ofrece_los_4_conceptos_del_motor(qtbot, monkeypatch):
    dialogo, _ = _dialogo(qtbot, monkeypatch)

    codigos = [dialogo.combo_concepto.itemData(i) for i in range(dialogo.combo_concepto.count())]
    assert codigos == ["HED", "HEN", "HEFD", "HEFN"]


def test_guarda_hed_con_factor_del_motor_y_sin_porcentaje(qtbot, monkeypatch):
    dialogo, obligacion_id = _dialogo(qtbot, monkeypatch)
    _seleccionar_concepto(dialogo, "HED")
    dialogo.campo_fecha_causacion.setDate(date(2024, 3, 15))
    dialogo.campo_horas.setText("10")
    dialogo.campo_valor_hora.setText("10000")

    dialogo.guardar()

    fila = _guardada(obligacion_id)
    assert fila.concepto == "HED"
    assert fila.fecha_causacion == date(2024, 3, 15)
    assert fila.numero_horas == Decimal("10")
    assert fila.valor_hora == Decimal("10000")
    assert fila.porcentaje_manual is None


def test_factor_vigente_se_muestra_segun_concepto_y_fecha(qtbot, monkeypatch):
    dialogo, _ = _dialogo(qtbot, monkeypatch)
    _seleccionar_concepto(dialogo, "HEFD")
    dialogo.campo_fecha_causacion.setDate(date(2025, 8, 10))

    assert "2,05" in dialogo.etiqueta_factor.text()


def test_hora_festiva_antes_del_tramo_1_usa_el_factor_del_75_sin_pedir_porcentaje(
    qtbot, monkeypatch
):
    dialogo, obligacion_id = _dialogo(qtbot, monkeypatch)
    _seleccionar_concepto(dialogo, "HEFN")
    dialogo.campo_fecha_causacion.setDate(date(2025, 6, 30))
    dialogo.campo_horas.setText("2")
    dialogo.campo_valor_hora.setText("10000")

    assert "2,5" in dialogo.etiqueta_factor.text()
    assert not hasattr(dialogo, "campo_porcentaje_manual")

    dialogo.guardar()

    assert _guardada(obligacion_id).porcentaje_manual is None


@pytest.mark.parametrize("horas", ["0", "-1", "abc", ""])
def test_horas_invalidas_no_guardan(qtbot, monkeypatch, horas):
    dialogo, _ = _dialogo(qtbot, monkeypatch)
    dialogo.campo_horas.setText(horas)
    dialogo.campo_valor_hora.setText("10000")

    with pytest.raises(ValueError):
        dialogo.guardar()


@pytest.mark.parametrize("valor", ["0", "-5", "diez"])
def test_valor_hora_invalido_no_guarda(qtbot, monkeypatch, valor):
    dialogo, _ = _dialogo(qtbot, monkeypatch)
    dialogo.campo_horas.setText("2")
    dialogo.campo_valor_hora.setText(valor)

    with pytest.raises(ValueError):
        dialogo.guardar()


def test_valor_hora_vacio_se_calcula_con_las_horas_de_la_ley_2101(qtbot, monkeypatch):
    # Salario del contrato $3.000.000: ÷ 220 hasta el 14/07/2026 y ÷ 210 desde el 15/07/2026.
    dialogo, obligacion_id = _dialogo(qtbot, monkeypatch)
    _seleccionar_concepto(dialogo, "HED")
    dialogo.campo_fecha_causacion.setDate(date(2025, 8, 10))
    dialogo.campo_horas.setText("10")

    dialogo.guardar()

    assert _guardada(obligacion_id).valor_hora == Decimal("3000000") / Decimal("220")


def test_valor_hora_vacio_cambia_el_divisor_al_cruzar_el_15_de_julio_de_2026(qtbot, monkeypatch):
    dialogo, obligacion_id = _dialogo(qtbot, monkeypatch)
    dialogo.campo_fecha_causacion.setDate(date(2026, 7, 15))
    dialogo.campo_horas.setText("2")

    dialogo.guardar()

    assert _guardada(obligacion_id).valor_hora == Decimal("3000000") / Decimal("210")


def test_valor_hora_digitado_prevalece_sobre_el_calculado(qtbot, monkeypatch):
    dialogo, obligacion_id = _dialogo(qtbot, monkeypatch)
    dialogo.campo_fecha_causacion.setDate(date(2025, 8, 10))
    dialogo.campo_horas.setText("2")
    dialogo.campo_valor_hora.setText("12345")

    dialogo.guardar()

    assert _guardada(obligacion_id).valor_hora == Decimal("12345")


def test_la_etiqueta_muestra_la_hora_sugerida_segun_la_fecha(qtbot, monkeypatch):
    dialogo, _ = _dialogo(qtbot, monkeypatch)
    dialogo.campo_fecha_causacion.setDate(date(2025, 8, 10))

    assert "13.636,36" in dialogo.etiqueta_valor_hora_sugerido.text()
    assert "220" in dialogo.etiqueta_valor_hora_sugerido.text()


def _filas_guardadas(obligacion_id: int) -> int:
    session = session_module.get_session()
    total = session.query(HoraExtraLaboral).filter_by(obligacion_id=obligacion_id).count()
    session.close()
    return total


def test_antes_del_15_de_julio_de_2023_con_valor_vacio_pide_digitarlo(qtbot, monkeypatch):
    # El divisor anterior a la Ley 2101 (240) esta pendiente de confirmar con el despacho.
    dialogo, obligacion_id = _dialogo(qtbot, monkeypatch)
    dialogo.campo_fecha_causacion.setDate(date(2023, 7, 10))
    dialogo.campo_horas.setText("3")

    with pytest.raises(ValueError, match="pendiente de confirmar"):
        dialogo.guardar()

    assert _filas_guardadas(obligacion_id) == 0


def test_antes_del_15_de_julio_de_2023_con_valor_digitado_si_guarda(qtbot, monkeypatch):
    dialogo, obligacion_id = _dialogo(qtbot, monkeypatch)
    dialogo.campo_fecha_causacion.setDate(date(2023, 7, 10))
    dialogo.campo_horas.setText("3")
    dialogo.campo_valor_hora.setText("5000")

    dialogo.guardar()

    assert _guardada(obligacion_id).valor_hora == Decimal("5000")


def test_la_etiqueta_antes_de_la_ley_2101_no_sugiere_valor_ni_cita_la_ley(qtbot, monkeypatch):
    dialogo, _ = _dialogo(qtbot, monkeypatch)
    dialogo.campo_fecha_causacion.setDate(date(2023, 7, 10))

    texto = dialogo.etiqueta_valor_hora_sugerido.text()
    assert "pendiente de confirmar" in texto
    assert "Ley 2101" not in texto
    assert "4.833" not in texto


def test_valor_vacio_con_salario_cero_no_guarda(qtbot, monkeypatch):
    dialogo, obligacion_id = _dialogo(qtbot, monkeypatch)
    session = session_module.get_session()
    session.get(Obligacion, obligacion_id).valor = Decimal("0")
    session.commit()
    session.close()
    dialogo.campo_fecha_causacion.setDate(date(2025, 8, 10))
    dialogo.campo_horas.setText("2")

    with pytest.raises(ValueError, match="mayor que cero"):
        dialogo.guardar()

    assert _filas_guardadas(obligacion_id) == 0
