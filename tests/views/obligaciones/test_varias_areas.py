"""Pruebas: varias areas.

Partido de `tests/views/test_obligaciones.py` (reorganización de tests, 2026-12-08)."""

import pytest
from PySide6.QtCore import Qt

from app.views.obligaciones import ObligacionFormDialog
from database.models import (
    AreaDerecho,
)
from tests.views.obligaciones.ayudas import (
    _expediente_de_prueba,
    _filas_con_etiqueta_huerfana,
)


def test_check_indexacion_visible_en_las_5_areas_con_checkbox_manual(qtbot, monkeypatch):
    # Sprint 43: el despacho confirmo IPC para las 5 areas restantes, cada una con su
    # propia regla de exclusion/coexistencia -- el checkbox pasa a ser visible en
    # Comercial/Laboral/Sancionatorio/Honorarios ademas de Civil/Familia. TRIBUTARIO
    # se queda oculto: ahi IPC es automatico (Art. 867-1 E.T.), no una eleccion manual.
    areas_con_checkbox = {
        "CIVIL_FAMILIA": AreaDerecho.CIVIL_FAMILIA,
        "COMERCIAL": AreaDerecho.COMERCIAL,
        "LABORAL": AreaDerecho.LABORAL,
        "SANCIONATORIO": AreaDerecho.SANCIONATORIO,
        "HONORARIOS": AreaDerecho.HONORARIOS,
    }
    for area_str, area_enum in areas_con_checkbox.items():
        expediente_id = _expediente_de_prueba(monkeypatch, area=area_enum)
        dialog = ObligacionFormDialog(expediente_id=expediente_id, area=area_str)
        qtbot.addWidget(dialog)
        dialog.show()
        assert dialog.check_aplica_indexacion_ipc.isVisible() is True, area_str

    expediente_id_tributario = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)
    dialog_tributario = ObligacionFormDialog(
        expediente_id=expediente_id_tributario, area="TRIBUTARIO"
    )
    qtbot.addWidget(dialog_tributario)
    dialog_tributario.show()
    assert dialog_tributario.check_aplica_indexacion_ipc.isVisible() is False


def test_check_pacto_expreso_indexacion_visible_solo_en_comercial(qtbot, monkeypatch):
    expediente_id_comercial = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)
    dialog_comercial = ObligacionFormDialog(
        expediente_id=expediente_id_comercial, area="COMERCIAL"
    )
    qtbot.addWidget(dialog_comercial)
    dialog_comercial.show()
    assert dialog_comercial.check_pacto_expreso_indexacion.isVisible() is True

    expediente_id_civil = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    dialog_civil = ObligacionFormDialog(expediente_id=expediente_id_civil, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog_civil)
    dialog_civil.show()
    assert dialog_civil.check_pacto_expreso_indexacion.isVisible() is False


def test_check_protegida_inflacion_uvr_visible_solo_en_tributario(qtbot, monkeypatch):
    expediente_id_tributario = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)
    dialog_tributario = ObligacionFormDialog(
        expediente_id=expediente_id_tributario, area="TRIBUTARIO"
    )
    qtbot.addWidget(dialog_tributario)
    dialog_tributario.show()
    assert dialog_tributario.check_protegida_inflacion_uvr.isVisible() is True

    expediente_id_civil = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    dialog_civil = ObligacionFormDialog(expediente_id=expediente_id_civil, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog_civil)
    dialog_civil.show()
    assert dialog_civil.check_protegida_inflacion_uvr.isVisible() is False


def test_label_fecha_origen_cambia_para_area_laboral(qtbot, monkeypatch):
    expediente_id_laboral = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    expediente_id_civil = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog_laboral = ObligacionFormDialog(expediente_id=expediente_id_laboral, area="LABORAL")
    qtbot.addWidget(dialog_laboral)
    dialog_civil = ObligacionFormDialog(expediente_id=expediente_id_civil, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog_civil)

    etiqueta_laboral = dialog_laboral.layout_datos_basicos.labelForField(
        dialog_laboral.campo_fecha_origen
    ).text()
    etiqueta_civil = dialog_civil.layout_datos_basicos.labelForField(
        dialog_civil.campo_fecha_origen
    ).text()

    assert etiqueta_laboral != etiqueta_civil
    assert etiqueta_laboral == "Fecha de inicio del contrato"
    assert etiqueta_civil == "Fecha de origen (Puntual)"


def test_combo_moneda_visible_solo_para_area_comercial(qtbot, monkeypatch):
    expediente_id_comercial = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)
    dialog_comercial = ObligacionFormDialog(
        expediente_id=expediente_id_comercial, area="COMERCIAL"
    )
    qtbot.addWidget(dialog_comercial)
    dialog_comercial.show()
    assert dialog_comercial.combo_moneda.isVisible() is True

    expediente_id_civil = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    dialog_civil = ObligacionFormDialog(expediente_id=expediente_id_civil, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog_civil)
    dialog_civil.show()
    assert dialog_civil.combo_moneda.isVisible() is False


def test_pago_anticipado_visible_en_civil_y_comercial_no_en_laboral(qtbot, monkeypatch):
    for area, enum_area, visible in (
        ("CIVIL_FAMILIA", AreaDerecho.CIVIL_FAMILIA, True),
        ("COMERCIAL", AreaDerecho.COMERCIAL, True),
        ("LABORAL", AreaDerecho.LABORAL, False),
    ):
        expediente_id = _expediente_de_prueba(monkeypatch, area=enum_area)
        dialog = ObligacionFormDialog(expediente_id=expediente_id, area=area)
        qtbot.addWidget(dialog)
        dialog.show()
        assert dialog.combo_pago_anticipado_modo.isVisible() is visible
        assert dialog.check_mutuo_con_intereses_pactados.isVisible() is visible


def test_check_interes_sobre_capital_indexado_visible_solo_en_civil_familia(qtbot, monkeypatch):
    expediente_id_civil = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    dialog_civil = ObligacionFormDialog(expediente_id=expediente_id_civil, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog_civil)
    dialog_civil.show()
    assert dialog_civil.check_interes_sobre_capital_indexado.isVisible() is True

    expediente_id_comercial = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)
    dialog_comercial = ObligacionFormDialog(
        expediente_id=expediente_id_comercial, area="COMERCIAL"
    )
    qtbot.addWidget(dialog_comercial)
    dialog_comercial.show()
    assert dialog_comercial.check_interes_sobre_capital_indexado.isVisible() is False


def test_grupo_tasas_intereses_oculto_para_laboral_y_tributario(qtbot, monkeypatch):
    # Sprint 43: LABORAL ya NO oculta el grupo completo -- ahora lo necesita para el
    # checkbox "Aplica indexación IPC" (todos los demas campos del grupo siguen
    # ocultos individualmente para esta area, ver
    # test_check_indexacion_visible_en_las_5_areas_con_checkbox_manual). TRIBUTARIO
    # sigue oculto: ahi IPC es automatico, sin checkbox.
    expediente_id_laboral = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    dialog_laboral = ObligacionFormDialog(expediente_id=expediente_id_laboral, area="LABORAL")
    qtbot.addWidget(dialog_laboral)
    dialog_laboral.show()
    assert dialog_laboral.grupo_tasas_intereses.isVisible() is True
    assert dialog_laboral.check_aplica_indexacion_ipc.isVisible() is True

    expediente_id_tributario = _expediente_de_prueba(monkeypatch, area=AreaDerecho.TRIBUTARIO)
    dialog_tributario = ObligacionFormDialog(
        expediente_id=expediente_id_tributario, area="TRIBUTARIO"
    )
    qtbot.addWidget(dialog_tributario)
    dialog_tributario.show()
    assert dialog_tributario.grupo_tasas_intereses.isVisible() is False

    expediente_id_comercial = _expediente_de_prueba(monkeypatch, area=AreaDerecho.COMERCIAL)
    dialog_comercial = ObligacionFormDialog(
        expediente_id=expediente_id_comercial, area="COMERCIAL"
    )
    qtbot.addWidget(dialog_comercial)
    dialog_comercial.show()
    assert dialog_comercial.grupo_tasas_intereses.isVisible() is True


def test_grupo_honorarios_costas_visible_solo_para_esa_area(qtbot, monkeypatch):
    expediente_id_civil = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    dialog_civil = ObligacionFormDialog(expediente_id=expediente_id_civil, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog_civil)
    dialog_civil.show()
    assert dialog_civil.grupo_honorarios_costas.isVisible() is False

    expediente_id_honorarios = _expediente_de_prueba(monkeypatch, area=AreaDerecho.HONORARIOS)
    dialog_honorarios = ObligacionFormDialog(
        expediente_id=expediente_id_honorarios, area="HONORARIOS"
    )
    qtbot.addWidget(dialog_honorarios)
    dialog_honorarios.show()
    assert dialog_honorarios.grupo_honorarios_costas.isVisible() is True


@pytest.mark.parametrize("area", list(AreaDerecho))
def test_dialogo_mantiene_tamano_fijo_bajo_1366x768_tras_mostrarse(qtbot, monkeypatch, area):
    """Sprint 72 (fix tras code review): un `self.resize(...)` solo fija el
    tamaño ANTES de que Qt active el layout -- una vez el dialogo se muestra de
    verdad via `.show()`/`.exec()` (como lo invoca expediente_detalle.py:390 y
    :413, el unico call site real), Qt recalculaba el ancho minimo del
    QGridLayout con "Datos basicos" y "Tasas e intereses" lado a lado y lo
    sobreescribia -- 4 de las 6 areas (incluida CIVIL_FAMILIA, la de por
    defecto) terminaban mas anchas que 1366px. El fix envuelve el grid en un
    QScrollArea (`area_desplazable_secciones`), que desacopla el tamaño minimo
    del contenido del tamaño minimo del dialogo -- el contenido que no quepa
    se desplaza en vez de agrandar la ventana. Se verifica llamando a
    `.show()` + `qtbot.waitExposed(...)` (no solo construyendo el dialogo, que
    no dispara la activacion real del layout) y parametrizado sobre las 6
    areas -- antes del fix, solo LABORAL y TRIBUTARIO se mantenian dentro del
    tamaño fijado."""
    expediente_id = _expediente_de_prueba(monkeypatch, area=area)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area=area.value)
    qtbot.addWidget(dialog)

    dialog.show()
    qtbot.waitExposed(dialog)

    assert dialog.size().width() <= 1366
    assert dialog.size().height() <= 768

    # El boton Guardar esta visible y dentro del area del dialogo, sin importar
    # cuanto contenido tenga esa area dentro del QScrollArea.
    assert dialog.boton_guardar.isVisible() is True
    esquina_inferior_boton = dialog.boton_guardar.mapTo(
        dialog, dialog.boton_guardar.rect().bottomRight()
    )
    assert esquina_inferior_boton.y() <= dialog.size().height()


def test_orden_de_tabulacion_sigue_el_orden_visual_para_civil_familia(qtbot, monkeypatch):
    # Caso representativo (CIVIL_FAMILIA, tipo PUNTUAL por defecto): de los ~35 campos
    # del formulario (repartido en 3 QGroupBox colapsables, Sprint 34), solo estos
    # quedan visibles -- el resto son especificos de otras areas (Comercial,
    # Sancionatorio, Honorarios, Laboral, Tributario) y Qt salta automaticamente los
    # widgets no visibles al tabular, siguiendo el orden estatico configurado.
    expediente_id = _expediente_de_prueba(monkeypatch)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitExposed(dialog)
    dialog.activateWindow()
    qtbot.wait(50)

    orden_esperado = [
        dialog.combo_tipo,
        dialog.combo_categoria,
        dialog.campo_concepto,
        dialog.campo_valor,
        dialog.campo_fecha_origen,
        dialog.campo_tasa,
        dialog.check_aplica_indexacion_ipc,
        dialog.check_interes_sobre_capital_indexado,
        dialog.combo_pago_anticipado_modo,
        dialog.check_mutuo_con_intereses_pactados,
        dialog.boton_guardar,
    ]

    orden_esperado[0].setFocus()
    qtbot.wait(20)
    assert dialog.focusWidget() is orden_esperado[0]

    for widget_esperado in orden_esperado[1:]:
        qtbot.keyClick(dialog, Qt.Key.Key_Tab)
        assert dialog.focusWidget() is widget_esperado


def test_civil_familia_puntual_sin_labels_huerfanas(qtbot, monkeypatch):
    """Ningun campo no aplicable a CIVIL_FAMILIA/Puntual (ej. 'Fecha de inicio
    (Recurrente)', 'Dia de pago (Recurrente)', los campos de Sancionatorio,
    Honorarios, Tributario y Laboral) debe dejar su etiqueta visible sin su
    widget."""
    expediente_id = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)

    dialog = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.combo_tipo.setCurrentIndex(0)  # Puntual

    assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == []
    assert _filas_con_etiqueta_huerfana(dialog.layout_tasas_intereses) == []
    assert _filas_con_etiqueta_huerfana(dialog.layout_honorarios_costas) == []


def test_sin_labels_huerfanas_en_cada_area_y_categoria_tributaria(qtbot, monkeypatch):
    """Barrido amplio (Sprint 39): ninguna combinacion de area (y, para
    TRIBUTARIO, de categoria) deja una fila huerfana en ninguno de los 3
    QFormLayout del dialogo."""
    for area in (
        "CIVIL_FAMILIA",
        "COMERCIAL",
        "SANCIONATORIO",
        "HONORARIOS",
        "LABORAL",
        "TRIBUTARIO",
    ):
        area_derecho = getattr(AreaDerecho, area)
        expediente_id = _expediente_de_prueba(monkeypatch, area=area_derecho)

        dialog = ObligacionFormDialog(expediente_id=expediente_id, area=area)
        qtbot.addWidget(dialog)
        dialog.show()

        if area == "TRIBUTARIO":
            for indice_categoria in range(dialog.combo_categoria.count()):
                dialog.combo_categoria.setCurrentIndex(indice_categoria)
                assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == [], (
                    f"area={area} categoria={dialog.combo_categoria.currentData()}"
                )
        else:
            assert _filas_con_etiqueta_huerfana(dialog.layout_datos_basicos) == [], f"area={area}"

        assert _filas_con_etiqueta_huerfana(dialog.layout_tasas_intereses) == [], f"area={area}"
        assert _filas_con_etiqueta_huerfana(dialog.layout_honorarios_costas) == [], f"area={area}"


def test_check_es_smmlv_visible_solo_para_area_laboral(qtbot, monkeypatch):
    expediente_id_laboral = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    dialog_laboral = ObligacionFormDialog(expediente_id=expediente_id_laboral, area="LABORAL")
    qtbot.addWidget(dialog_laboral)
    dialog_laboral.show()
    assert dialog_laboral.check_es_smmlv.isVisible() is True

    expediente_id_civil = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    dialog_civil = ObligacionFormDialog(expediente_id=expediente_id_civil, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog_civil)
    dialog_civil.show()
    assert dialog_civil.check_es_smmlv.isVisible() is False


def test_check_salario_diario_visible_solo_para_area_laboral(qtbot, monkeypatch):
    expediente_id_laboral = _expediente_de_prueba(monkeypatch, area=AreaDerecho.LABORAL)
    dialog_laboral = ObligacionFormDialog(expediente_id=expediente_id_laboral, area="LABORAL")
    qtbot.addWidget(dialog_laboral)
    dialog_laboral.show()
    assert dialog_laboral.check_salario_diario.isVisible() is True

    expediente_id_civil = _expediente_de_prueba(monkeypatch, area=AreaDerecho.CIVIL_FAMILIA)
    dialog_civil = ObligacionFormDialog(expediente_id=expediente_id_civil, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialog_civil)
    dialog_civil.show()
    assert dialog_civil.check_salario_diario.isVisible() is False
