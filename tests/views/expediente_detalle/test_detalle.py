"""Pruebas: detalle.

Partido de `tests/views/test_expediente_detalle.py` (reorganización de tests, 2026-12-08)."""

from datetime import date, datetime
from decimal import Decimal

from PySide6.QtWidgets import QMessageBox
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database.session as session_module
from app.engine.audit.service import registrar_liquidacion
from app.engine.liquidation.registry import AreaRegistry
from app.views.expediente_detalle import ExpedienteDetallePage
from database.models import (
    AreaDerecho,
    Base,
    Expediente,
    Obligacion,
    ParametroLegal,
)
from tests.views.expediente_detalle.ayudas import (
    _agregar_hora_extra_hed,
    _DialogStub,
    _expediente_civil_con_cuotas_generadas,
    _expediente_civil_con_obligacion_recurrente_con_reajuste,
    _expediente_comercial_con_obligacion_usuraria,
    _expediente_con_obligacion,
    _expediente_laboral_con_mora_fase1,
    _expediente_laboral_sin_mora,
    _seleccionar_filas,
)


def test_cargar_expediente_muestra_sus_obligaciones(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    assert page.tabla_obligaciones.rowCount() == 1
    assert page.tabla_obligaciones.item(0, 0).text() == "Gastos medicos"


def test_abrir_dialogo_obligacion_pasa_el_area_del_expediente(qtbot, monkeypatch):
    expediente_id = _expediente_comercial_con_obligacion_usuraria(monkeypatch)

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    dialogos_creados = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.ObligacionFormDialog",
        lambda expediente_id, area, parent: dialogos_creados.append(area) or _DialogStub(),
    )

    page._abrir_dialogo_obligacion()

    assert dialogos_creados == ["COMERCIAL"]


def test_reconstruir_desde_historial_con_mora_e_indexacion_ipc_muestra_toast_de_alerta(
    qtbot, monkeypatch
):
    # Revision de calidad tras el Sprint 43: el toast de alertas solo se probaba en el
    # camino de liquidacion en vivo (_liquidar) -- _reconstruir_desde_historial (doble
    # clic en una fila del historial de auditoria) usa un camino de codigo distinto
    # (reconstruir_liquidacion -> deserializar_resultado) que tambien debe mostrar las
    # mismas alertas, ahora que LiquidationResult.alertas sobrevive el round-trip de
    # serializacion (commit 1906ebe). Sin este test, una regresion futura en
    # _reconstruir_desde_historial pasaria desapercibida aunque
    # test_liquidar_area_laboral_con_mora_e_indexacion_ipc_muestra_toast_de_alerta
    # (arriba, camino en vivo) siguiera en verde.
    expediente_id = _expediente_laboral_con_mora_fase1(monkeypatch)
    session = session_module.get_session()
    expediente = session.get(Expediente, expediente_id)
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    obligacion.aplica_indexacion_ipc = True
    session.commit()

    # Corre y registra la liquidacion (mismo flujo que _liquidar(), pero sincrono aqui
    # para no depender del hilo de fondo) -- deja una fila real en AuditLog con
    # alertas ya serializadas, exactamente como quedaria despues de un _liquidar()
    # real.
    obligaciones = list(expediente.obligaciones)
    estrategia = AreaRegistry.get_strategy(expediente.area_derecho.value)
    resultado = estrategia.liquidar(
        obligaciones=obligaciones, abonos=[], fecha_corte=expediente.fecha_corte_default
    )
    assert resultado.alertas  # confirma que el caso de prueba realmente genera la alerta
    registrar_liquidacion(
        session,
        expediente_id=expediente_id,
        area_derecho=expediente.area_derecho.value,
        fecha_corte=expediente.fecha_corte_default,
        resultado=resultado,
        usuario="jsilva",
    )
    session.close()

    toasts_mostrados = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.mostrar_toast",
        lambda parent, mensaje, tipo="success", duracion_ms=3000: toasts_mostrados.append(
            (mensaje, tipo)
        ),
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    assert page.tabla_historial.rowCount() == 1

    page._reconstruir_desde_historial(0, 0)

    # Un contrato con salario mensual de hasta 2 SMMLV ahora también causa auxilio de
    # transporte (Sprint 131, bloque F): sin ese parámetro sembrado en la prueba, sale
    # además su alerta; aquí solo importa la de doble actualización.
    dobles = [t for t in toasts_mostrados if "Doble Actualización Prohibida" in t[0]]
    assert len(dobles) == 1
    assert dobles[0][1] == "warning"


def test_cargar_expediente_muestra_historial_de_auditoria_existente(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    session = session_module.get_session()
    expediente = session.get(Expediente, expediente_id)
    obligaciones = list(expediente.obligaciones)
    estrategia = AreaRegistry.get_strategy(expediente.area_derecho.value)
    resultado = estrategia.liquidar(
        obligaciones=obligaciones, abonos=[], fecha_corte=expediente.fecha_corte_default
    )
    registrar_liquidacion(
        session,
        expediente_id=expediente_id,
        area_derecho=expediente.area_derecho.value,
        fecha_corte=expediente.fecha_corte_default,
        resultado=resultado,
        usuario="jsilva",
    )
    session.close()

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    assert page.tabla_historial.rowCount() == 1
    assert page.tabla_historial.item(0, 1).text() == "jsilva"
    assert page.tabla_historial.item(0, 2).text() == "Civil / Familia"
    assert page.tabla_historial.item(0, 3).text() == "01/06/2026"


def test_doble_clic_en_historial_reconstruye_liquidacion(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()
    resultados_recibidos.clear()

    page._reconstruir_desde_historial(0, 0)

    assert len(resultados_recibidos) == 1
    resultado, exp_id = resultados_recibidos[0]
    assert exp_id == expediente_id
    assert resultado.final_balance().principal == Decimal("427900.00")


def test_grupo_eventos_contractuales_visible_solo_para_area_laboral(qtbot, monkeypatch):
    expediente_id = _expediente_laboral_sin_mora(monkeypatch)

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.show()
    pagina.cargar_expediente(expediente_id)

    assert pagina.grupo_eventos_laborales.isVisible() is True


def test_grupo_eventos_contractuales_oculto_para_area_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(
        monkeypatch
    )  # CIVIL_FAMILIA, ya existe en este archivo

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.show()
    pagina.cargar_expediente(expediente_id)

    assert pagina.grupo_eventos_laborales.isVisible() is False


def test_refrescar_eventos_laborales_lista_los_eventos_de_todas_las_obligaciones(
    qtbot, monkeypatch
):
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

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.cargar_expediente(expediente_id)

    assert pagina.tabla_eventos_laborales.rowCount() == 1


def test_boton_liquidar_tiene_clase_primaria(qtbot):
    page = ExpedienteDetallePage()
    qtbot.addWidget(page)

    assert page.boton_liquidar.property("class") == "primary"


def test_botones_agregar_tienen_clase_secundaria(qtbot):
    page = ExpedienteDetallePage()
    qtbot.addWidget(page)

    assert page.boton_agregar_obligacion.property("class") == "secondary"
    assert page.boton_agregar_abono.property("class") == "secondary"
    assert page.boton_agregar_evento_laboral.property("class") == "secondary"
    assert page.boton_agregar_descuento_laboral.property("class") == "secondary"


def test_fecha_corte_liquidacion_se_precarga_con_la_del_expediente(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)  # fecha_corte_default = 2026-06-01

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    assert page.campo_fecha_corte_liquidacion.date().toPython() == date(2026, 6, 1)


def test_override_de_fecha_de_corte_afecta_la_liquidacion_pero_no_el_expediente(
    qtbot, monkeypatch
):
    # _expediente_laboral_con_mora_fase1 tiene fecha_corte_default = 2021-06-01, que
    # produce mora (contrato termina 2020-12-31). Si se cambia el override a la misma
    # fecha de terminacion del contrato (sin mora) y se liquida, el resultado no debe
    # tener SANCION_MORATORIA -- pero fecha_corte_default en la BD debe seguir intacta.
    expediente_id = _expediente_laboral_con_mora_fase1(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    page.campo_fecha_corte_liquidacion.setDate(date(2020, 12, 31))

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()

    resultado, _exp_id = resultados_recibidos[0]
    tipos_evento = {item.balance.event_type for item in resultado.items}
    assert "SANCION_MORATORIA" not in tipos_evento
    assert resultado.final_balance().principal == Decimal("7860000.00")

    session = session_module.get_session()
    expediente = session.get(Expediente, expediente_id)
    assert expediente.fecha_corte_default == date(2021, 6, 1)  # sin cambios
    session.close()


def test_grupo_descuentos_laborales_visible_para_area_laboral(qtbot, monkeypatch):
    expediente_id = _expediente_laboral_sin_mora(monkeypatch)

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.show()
    pagina.cargar_expediente(expediente_id)

    assert pagina.grupo_descuentos_laborales.isVisible() is True


def test_grupo_descuentos_laborales_oculto_para_area_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)  # CIVIL_FAMILIA

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.show()
    pagina.cargar_expediente(expediente_id)

    assert pagina.grupo_descuentos_laborales.isVisible() is False


def test_refrescar_descuentos_laborales_lista_los_descuentos(qtbot, monkeypatch):
    from database.models import DescuentoLaboral

    expediente_id = _expediente_laboral_sin_mora(monkeypatch)
    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    session.add(
        DescuentoLaboral(
            obligacion_id=obligacion.id,
            fecha=date(2021, 1, 15),
            monto=Decimal("500000.00"),
            es_legal=True,
            motivo="Prestamo",
        )
    )
    session.commit()
    session.close()

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.cargar_expediente(expediente_id)

    assert pagina.tabla_descuentos_laborales.rowCount() == 1
    assert pagina.tabla_descuentos_laborales.item(0, 2).text() == "Legal"


def test_abrir_dialogo_descuento_laboral_sin_seleccion_muestra_advertencia(qtbot, monkeypatch):
    expediente_id = _expediente_laboral_sin_mora(monkeypatch)

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    page._abrir_dialogo_descuento_laboral()

    assert len(avisos) == 1


def test_editar_obligacion_actualiza_la_fila_en_vez_de_agregar_una_nueva(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    obligacion_id = page._obligacion_ids_por_fila[0]

    def _simular_edicion_y_guardado(self):
        self.campo_concepto.setText("Editado")
        self.guardar()
        return True

    monkeypatch.setattr(
        "app.views.expediente_detalle.ObligacionFormDialog.exec",
        _simular_edicion_y_guardado,
    )

    page._editar_obligacion(obligacion_id)

    assert page.tabla_obligaciones.rowCount() == 1  # no se agrego una fila nueva
    assert page.tabla_obligaciones.item(0, 0).text() == "Editado"
    session = session_module.get_session()
    assert session.query(Obligacion).count() == 1
    session.close()


def test_boton_generar_cuotas_visible_para_civil_familia_y_comercial_oculto_para_otras_areas(
    qtbot, monkeypatch
):
    """Sprint 75 (hallazgo de revision de codigo posterior a Task 3): Comercial ya
    soporta generar_cuotas_mensuales igual que Civil/Familia (ver
    app/services/area_strategy.py::ComercialStrategy._eventos_de_obligacion), asi que
    el boton ya no puede quedar oculto para esa area -- de lo contrario un usuario de
    Comercial no tendria forma de llegar a esa funcionalidad desde la UI. Sigue oculto
    para el resto de areas (Laboral aqui, representativa de las que no soportan cuotas
    recurrentes reajustables)."""
    expediente_id_civil, _ = _expediente_civil_con_obligacion_recurrente_con_reajuste(monkeypatch)

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.show()
    page.cargar_expediente(expediente_id_civil)
    assert page.boton_generar_cuotas.isVisible() is True

    expediente_id_comercial = _expediente_comercial_con_obligacion_usuraria(monkeypatch)
    page.cargar_expediente(expediente_id_comercial)
    assert page.boton_generar_cuotas.isVisible() is True

    expediente_id_laboral = _expediente_laboral_sin_mora(monkeypatch)
    page.cargar_expediente(expediente_id_laboral)
    assert page.boton_generar_cuotas.isVisible() is False


def test_boton_generar_cuotas_tiene_clase_secundaria(qtbot):
    page = ExpedienteDetallePage()
    qtbot.addWidget(page)

    assert page.boton_generar_cuotas.property("class") == "secondary"


def test_flujo_completo_crear_obligacion_recurrente_generar_cuotas_y_abonar_una_cuota(
    qtbot, monkeypatch
):
    """Flujo completo del Sprint 41 (Task 4): crear una obligacion RECURRENTE con
    reajuste anual desde el formulario real (ObligacionFormDialog) -> generar
    cuotas desde ExpedienteDetallePage -> verlas en la tabla de Obligaciones ->
    agregar un abono a UNA cuota especifica (no a la obligacion padre),
    reutilizando AbonoFormDialog tal cual, sin ningun campo nuevo en Abono."""
    from app.views.abonos import AbonoFormDialog
    from app.views.obligaciones import ObligacionFormDialog
    from database.models import Abono

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    session.add(
        ParametroLegal(
            clave="SMLMV",
            valor=Decimal("1000000.00"),
            vigente_desde=date(2024, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=datetime.now(),
        )
    )
    session.add(
        ParametroLegal(
            clave="SMLMV",
            valor=Decimal("1100000.00"),
            vigente_desde=date(2025, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=datetime.now(),
        )
    )
    expediente = Expediente(
        radicado="2026-090",
        demandante="Ana",
        demandado="Luis",
        area_derecho=AreaDerecho.CIVIL_FAMILIA,
        fecha_corte_default=date(2025, 2, 5),
    )
    session.add(expediente)
    session.commit()
    expediente_id = expediente.id
    session.close()

    # 1. Crear la obligacion RECURRENTE con reajuste SMMLV desde el formulario real.
    dialogo_obligacion = ObligacionFormDialog(expediente_id=expediente_id, area="CIVIL_FAMILIA")
    qtbot.addWidget(dialogo_obligacion)
    dialogo_obligacion.combo_tipo.setCurrentIndex(1)  # RECURRENTE
    dialogo_obligacion.campo_concepto.setText("CUOTA ALIMENTARIA")
    dialogo_obligacion.campo_valor.setText("500000.00")
    dialogo_obligacion.campo_tasa.setText("6.00")
    dialogo_obligacion.campo_fecha_inicio.setDate(date(2024, 11, 5))
    dialogo_obligacion.campo_dia_pago.setValue(5)
    indice_smmlv = dialogo_obligacion.combo_tipo_reajuste_anual.findData("SMMLV")
    dialogo_obligacion.combo_tipo_reajuste_anual.setCurrentIndex(indice_smmlv)
    dialogo_obligacion.guardar()

    # 2. Abrir el expediente y generar las cuotas desde la pagina real.
    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    assert page.tabla_obligaciones.rowCount() == 1  # solo la obligacion padre, todavia

    page.tabla_obligaciones.setCurrentCell(0, 0)
    with qtbot.waitSignal(page.cuotas_generadas, timeout=5000):
        page._generar_cuotas()

    # Nov/Dic 2024 (2) + Ene/Feb 2025 (2) = 4 cuotas + la obligacion padre = 5 filas.
    assert page.tabla_obligaciones.rowCount() == 5
    for fila in range(1, 5):
        assert page.tabla_obligaciones.item(fila, 0).text().startswith("CUOTA ALIMENTARIA DE")

    # 3. Agregar un abono a la PRIMERA cuota (fila 1, no la obligacion padre de la fila 0).
    fila_primera_cuota = 1
    cuota_id = page._obligacion_ids_por_fila[fila_primera_cuota]
    obligacion_padre_id = page._obligacion_ids_por_fila[0]
    assert cuota_id != obligacion_padre_id

    page.tabla_obligaciones.setCurrentCell(fila_primera_cuota, 0)
    dialogo_abono = AbonoFormDialog(obligacion_id=cuota_id)
    qtbot.addWidget(dialogo_abono)
    dialogo_abono.campo_monto.setText("50000.00")
    dialogo_abono.campo_referencia.setText("Transferencia parcial")
    dialogo_abono.guardar()

    session = session_module.get_session()
    abono_guardado = session.query(Abono).filter_by(obligacion_id=cuota_id).one()
    assert abono_guardado.monto == Decimal("50000.00")
    # El abono quedo atado a la cuota especifica, no a la obligacion RECURRENTE padre.
    abonos_del_padre = session.query(Abono).filter_by(obligacion_id=obligacion_padre_id).count()
    session.close()
    assert abonos_del_padre == 0


def test_editar_abono_con_id_inexistente_no_crashea(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.information",
        lambda *a, **k: avisos.append(a) or QMessageBox.StandardButton.Ok,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    page._editar_abono(999999)

    assert len(avisos) == 1


def test_tabla_obligaciones_tiene_columna_eliminar(qtbot):
    page = ExpedienteDetallePage()
    qtbot.addWidget(page)

    assert page.tabla_obligaciones.columnCount() == 5
    encabezados = [page.tabla_obligaciones.horizontalHeaderItem(i).text() for i in range(5)]
    assert encabezados == ["Concepto", "Tipo", "Valor", "Editar", "Eliminar"]


def test_editar_abono_abre_el_dialogo_con_el_id_y_refresca(qtbot, monkeypatch):
    from database.models import Abono

    expediente_id = _expediente_con_obligacion(monkeypatch)
    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    abono = Abono(obligacion_id=obligacion.id, fecha=date(2026, 1, 10), monto=Decimal("50000.00"))
    session.add(abono)
    session.commit()
    abono_id = abono.id
    session.close()

    ids_recibidos = {}

    def _simular_edicion_y_guardado(self):
        ids_recibidos["abono_id"] = self._abono_id
        self.campo_referencia.setText("Editado")
        self.guardar()
        return True

    monkeypatch.setattr(
        "app.views.expediente_detalle.AbonoFormDialog.exec",
        _simular_edicion_y_guardado,
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    page._editar_abono(abono_id)

    assert ids_recibidos["abono_id"] == abono_id
    session = session_module.get_session()
    assert session.query(Abono).count() == 1  # no se creo uno nuevo
    guardado = session.query(Abono).filter_by(id=abono_id).one()
    assert guardado.referencia == "Editado"
    session.close()


def test_tabla_abonos_tiene_columnas_editar_y_eliminar(qtbot):
    page = ExpedienteDetallePage()
    qtbot.addWidget(page)

    assert page.tabla_abonos.columnCount() == 5
    encabezados = [page.tabla_abonos.horizontalHeaderItem(i).text() for i in range(5)]
    assert encabezados == ["Fecha", "Monto", "Referencia", "Editar", "Eliminar"]


def test_boton_pagar_cuotas_seleccionadas_solo_habilita_con_cuotas_hija_de_la_misma_recurrente(
    qtbot, monkeypatch
):
    expediente_id, _obligacion_padre_id = _expediente_civil_con_cuotas_generadas(monkeypatch)

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.cargar_expediente(expediente_id)
    assert pagina.tabla_obligaciones.rowCount() == 4  # padre + 3 cuotas

    # Sin seleccion: deshabilitado.
    assert not pagina.boton_pagar_cuotas_seleccionadas.isEnabled()

    # Selecciona las 2 primeras cuotas (filas 1 y 2, contiguas, misma recurrente).
    _seleccionar_filas(pagina, 1, 2)
    pagina._actualizar_boton_pagar_cuotas_seleccionadas()
    assert pagina.boton_pagar_cuotas_seleccionadas.isEnabled()


def test_boton_pagar_cuotas_seleccionadas_deshabilita_si_incluye_la_obligacion_padre(
    qtbot, monkeypatch
):
    expediente_id, _obligacion_padre_id = _expediente_civil_con_cuotas_generadas(monkeypatch)

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.cargar_expediente(expediente_id)

    # Fila 0 es la obligacion RECURRENTE padre (obligacion_padre_id=None): mezclar el
    # padre con sus propias cuotas hijas no es un rango valido para pagar en cascada.
    _seleccionar_filas(pagina, 0, 1)
    pagina._actualizar_boton_pagar_cuotas_seleccionadas()
    assert not pagina.boton_pagar_cuotas_seleccionadas.isEnabled()


def test_cuotas_hija_de_una_misma_recurrente_retorna_false_para_seleccion_vacia(qtbot):
    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)

    assert pagina._cuotas_hija_de_una_misma_recurrente([]) is False


def test_boton_pagar_cuotas_seleccionadas_visible_para_civil_familia_y_comercial(
    qtbot, monkeypatch
):
    """Mismo criterio de visibilidad que boton_generar_cuotas (ver fix de este mismo
    sprint): el pago por rango solo tiene sentido en las 2 areas que soportan cuotas-
    hija recurrentes -- _ESTRATEGIA_POR_AREA de PagoPorRangoDialog
    (app/views/pago_por_rango.py) solo tiene entradas para CIVIL_FAMILIA/COMERCIAL."""
    expediente_id_civil, _ = _expediente_civil_con_cuotas_generadas(monkeypatch)

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.show()
    pagina.cargar_expediente(expediente_id_civil)
    assert pagina.boton_pagar_cuotas_seleccionadas.isVisible() is True

    expediente_id_comercial = _expediente_comercial_con_obligacion_usuraria(monkeypatch)
    pagina.cargar_expediente(expediente_id_comercial)
    assert pagina.boton_pagar_cuotas_seleccionadas.isVisible() is True

    expediente_id_laboral = _expediente_laboral_sin_mora(monkeypatch)
    pagina.cargar_expediente(expediente_id_laboral)
    assert pagina.boton_pagar_cuotas_seleccionadas.isVisible() is False


def test_abrir_dialogo_pago_por_rango_crea_abonos_y_refresca_tablas(qtbot, monkeypatch):
    from database.models import Abono

    expediente_id, _obligacion_padre_id = _expediente_civil_con_cuotas_generadas(monkeypatch)

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.cargar_expediente(expediente_id)

    _seleccionar_filas(pagina, 1, 3)  # las 3 cuotas hijas
    pagina._actualizar_boton_pagar_cuotas_seleccionadas()
    assert pagina.boton_pagar_cuotas_seleccionadas.isEnabled()

    ids_cuotas_seleccionadas = [pagina._obligacion_ids_por_fila[fila] for fila in (1, 2, 3)]

    def _dialogo_falso(cuotas, area, parent=None):
        assert area == "CIVIL_FAMILIA"
        assert {c.id for c in cuotas} == set(ids_cuotas_seleccionadas)
        # Cascada real: capital de cada cuota es 150.000, tasa 0% -> 450.000 alcanza
        # exacto para las 3 sin dejar remanente.
        session = session_module.get_session()
        for cuota in cuotas:
            session.add(Abono(obligacion_id=cuota.id, fecha=date(2024, 4, 1), monto=cuota.valor))
        session.commit()
        session.close()

        class _Resultado:
            def exec(self_inner):
                return True

        return _Resultado()

    monkeypatch.setattr("app.views.expediente_detalle.PagoPorRangoDialog", _dialogo_falso)

    pagina._abrir_dialogo_pago_por_rango()

    session = session_module.get_session()
    total_abonos = (
        session.query(Abono).filter(Abono.obligacion_id.in_(ids_cuotas_seleccionadas)).count()
    )
    session.close()
    assert total_abonos == 3


def test_obligacion_por_fila_retorna_la_obligacion_real(qtbot, monkeypatch):
    expediente_id, obligacion_padre_id = _expediente_civil_con_cuotas_generadas(monkeypatch)

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.cargar_expediente(expediente_id)

    obligacion = pagina._obligacion_por_fila(0)
    assert obligacion.id == obligacion_padre_id
    assert obligacion.concepto == "CUOTA ALIMENTARIA"


def test_reconstruir_desde_historial_recuerda_la_fecha_de_corte_registrada(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)
    session = session_module.get_session()
    expediente = session.get(Expediente, expediente_id)
    estrategia = AreaRegistry.get_strategy(expediente.area_derecho.value)
    resultado = estrategia.liquidar(
        obligaciones=list(expediente.obligaciones), abonos=[], fecha_corte=date(2026, 3, 1)
    )
    registrar_liquidacion(
        session,
        expediente_id=expediente_id,
        area_derecho=expediente.area_derecho.value,
        fecha_corte=date(2026, 3, 1),
        resultado=resultado,
        usuario="jsilva",
    )
    session.close()

    page = ExpedienteDetallePage(on_liquidado=lambda resultado, exp_id: None)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    page._reconstruir_desde_historial(0, 0)

    assert page.fecha_corte_ultimo_resultado == date(2026, 3, 1)


def test_cargar_expediente_muestra_tipo_proceso(qtbot, monkeypatch):
    """Sprint 105: el detalle muestra el tipo de proceso del expediente (con su
    rama), o 'Sin especificar' para expedientes viejos sin tipo."""
    expediente_id = _expediente_con_obligacion(monkeypatch)
    page = ExpedienteDetallePage()
    qtbot.addWidget(page)

    page.cargar_expediente(expediente_id)
    assert "Sin especificar" in page.etiqueta_tipo_proceso.text()

    session = session_module.get_session()
    session.get(Expediente, expediente_id).tipo_proceso = "FAMILIA_EJECUTIVO_ALIMENTOS"
    session.commit()
    session.close()

    page.cargar_expediente(expediente_id)
    texto = page.etiqueta_tipo_proceso.text()
    assert "Ejecutivo de Alimentos" in texto
    assert "Rama de Familia" in texto
    assert "obligaciones de sustento incumplidas" in page.etiqueta_tipo_proceso.toolTip()


def test_detalle_muestra_datos_del_titulo_ejecutivo_en_dia_mes_anio(qtbot, monkeypatch):
    from database.models import TipoTituloEjecutivo

    expediente_id = _expediente_con_obligacion(monkeypatch)
    session = session_module.get_session()
    expediente = session.get(Expediente, expediente_id)
    expediente.tipo_titulo = TipoTituloEjecutivo.SENTENCIA
    expediente.numero_identificador_titulo = "Sentencia 123"
    expediente.fecha_expedicion_otorgamiento = date(2021, 5, 3)
    expediente.fecha_ejecutoria = date(2021, 5, 20)
    expediente.fecha_exigibilidad = date(2021, 6, 1)
    expediente.es_primera_copia_ejecutiva = True
    expediente.termino_prescripcion_anos = 5
    session.commit()
    session.close()

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    texto = page.etiqueta_titulo_ejecutivo.text()
    assert "Sentencia" in texto
    assert "Sentencia 123" in texto
    assert "03/05/2021" in texto
    assert "20/05/2021" in texto
    assert "01/06/2021" in texto
    assert "Sí" in texto
    assert "5 años" in texto
    assert "01/06/2026" in texto  # fecha limite calculada desde la exigibilidad


def test_detalle_sin_titulo_ejecutivo_muestra_aviso(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    assert "Sin datos del título ejecutivo" in page.etiqueta_titulo_ejecutivo.text()


def test_grupo_horas_extra_visible_para_area_laboral(qtbot, monkeypatch):
    expediente_id = _expediente_laboral_sin_mora(monkeypatch)

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.show()
    pagina.cargar_expediente(expediente_id)

    assert pagina.grupo_horas_extra_laborales.isVisible() is True


def test_grupo_horas_extra_oculto_para_area_civil_familia(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)  # CIVIL_FAMILIA

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.show()
    pagina.cargar_expediente(expediente_id)

    assert pagina.grupo_horas_extra_laborales.isVisible() is False


def test_refrescar_horas_extra_lista_concepto_fecha_horas_y_valor(qtbot, monkeypatch):
    expediente_id = _expediente_laboral_sin_mora(monkeypatch)
    _agregar_hora_extra_hed(expediente_id)

    pagina = ExpedienteDetallePage()
    qtbot.addWidget(pagina)
    pagina.cargar_expediente(expediente_id)

    tabla = pagina.tabla_horas_extra_laborales
    assert tabla.rowCount() == 1
    assert tabla.item(0, 0).text() == "HED"
    assert tabla.item(0, 1).text() == "15/03/2020"
    assert tabla.item(0, 2).text() == "10"
    assert tabla.item(0, 3).text() == "$10.000,00"  # Sprint 129: formato de moneda
    assert tabla.item(0, 4).text() == ""


def test_abrir_dialogo_horas_extra_sin_seleccion_muestra_advertencia(qtbot, monkeypatch):
    expediente_id = _expediente_laboral_sin_mora(monkeypatch)

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    page._abrir_dialogo_hora_extra_laboral()

    assert len(avisos) == 1


def test_monto_de_la_obligacion_se_alinea_a_la_derecha(qtbot, monkeypatch):
    """Sprint 127: las cifras van a la derecha para leerse en columna (guia de
    identidad); el texto no cambia."""
    from app.views.celdas import ALINEACION_NUMERO

    expediente_id = _expediente_con_obligacion(monkeypatch)

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    celda = page.tabla_obligaciones.item(0, 2)
    assert celda.text() == "$427.900,00"  # Sprint 129: separador de miles
    assert celda.textAlignment() == ALINEACION_NUMERO
    assert page.tabla_obligaciones.item(0, 0).textAlignment() != ALINEACION_NUMERO
