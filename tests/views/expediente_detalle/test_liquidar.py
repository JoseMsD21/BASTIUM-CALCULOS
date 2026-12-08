"""Pruebas: liquidar.

Partido de `tests/views/test_expediente_detalle.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from decimal import Decimal

import database.session as session_module
from app.views.expediente_detalle import ExpedienteDetallePage
from database.models import (
    Obligacion,
)
from tests.views.expediente_detalle.ayudas import (
    _agregar_hora_extra_hed,
    _expediente_civil_con_obligacion_indexada,
    _expediente_civil_familia_con_beneficiario,
    _expediente_comercial_con_obligacion_usuraria,
    _expediente_con_obligacion,
    _expediente_honorarios_con_cuota_litis_excesiva,
    _expediente_laboral_con_mora_fase1,
    _expediente_laboral_con_seguridad_social,
    _expediente_laboral_pagado_a_tiempo,
    _expediente_laboral_sin_mora,
    _expediente_sancionatorio_con_hecho_posterior_a_2026,
    _expediente_tributario_sin_parametros_de_sancion,
)


def test_liquidar_invoca_callback_con_resultado(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()

    assert len(resultados_recibidos) == 1
    resultado, exp_id = resultados_recibidos[0]
    assert exp_id == expediente_id
    assert resultado.final_balance().principal == Decimal("427900.00")


def test_liquidar_area_civil_con_indexacion_ipc_incluye_evento_de_indexacion(qtbot, monkeypatch):
    expediente_id = _expediente_civil_con_obligacion_indexada(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()

    assert len(resultados_recibidos) == 1
    resultado, exp_id = resultados_recibidos[0]
    assert exp_id == expediente_id

    tipos_evento = {item.balance.event_type for item in resultado.items}
    assert "INDEXATION" in tipos_evento
    # Sprint 80: CivilFamiliaStrategy usa el indice IPC mensual real (2003-01 a
    # 2026-03) para fechas dentro de ese rango, como esta (2024-07-01 ->
    # 2025-12-31) -- valor previo (formula anual): 77633.53. Ver
    # tests/services/area_strategy/, funcion
    # test_civil_familia_puntual_con_indexacion... (mismo capital/fechas,
    # verificado con el motor real).
    assert resultado.final_balance().indexation == Decimal("61933.78")


def test_liquidar_area_comercial_con_tasa_usuraria_no_muestra_advertencia_y_aplica_sancion(
    qtbot, monkeypatch
):
    # Respuesta del despacho (docs/despacho/Preguntas-Para-Abogado-Respondidas.md, Sprint 2): una
    # tasa por encima de la usura ya no rechaza la liquidacion -- se liquida igual y se
    # aplica la sancion legal (perdida doblada del exceso) como un rubro mas del resultado.
    expediente_id = _expediente_comercial_con_obligacion_usuraria(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()

    assert len(avisos) == 0
    assert len(resultados_recibidos) == 1
    resultado, _exp_id = resultados_recibidos[0]
    assert "usura" in resultado.items[-1].concept.lower()


def test_liquidar_area_honorarios_con_cuota_litis_excesiva_muestra_advertencia_sin_crash(
    qtbot, monkeypatch
):
    """
    Regresion: CuotaLitisExcedeTopeError (agregada en Sprint 4) no estaba en la lista de
    except de _liquidar(), asi que se propagaba como traceback no controlado en vez de
    mostrarse como advertencia amigable, igual que AreaNoImplementadaError/UVTNoDisponibleError.
    """
    expediente_id = _expediente_honorarios_con_cuota_litis_excesiva(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()  # no debe lanzar/crashear

    assert len(resultados_recibidos) == 0
    assert len(avisos) == 1
    assert avisos[0][0] == "Cuota litis excede el tope"


def test_liquidar_area_sancionatorio_con_hecho_posterior_a_2026_muestra_advertencia_sin_crash(
    qtbot, monkeypatch
):
    """
    Regresion: UVTNoDisponibleError (agregada en Sprint 4) no estaba en la lista de except
    de _liquidar(), asi que se propagaba como traceback no controlado en vez de mostrarse
    como advertencia amigable, igual que CuotaLitisExcedeTopeError.

    Sprint 14 agrego la tabla historica UVT (2006-2026) y desbloqueo la conversion real
    via UVT para hechos sancionatorios en ese rango, asi que este test siembra esa tabla
    real (via migrar()) y usa un hecho de 2027 -- genuinamente fuera de rango -- para
    seguir probando la ruta de UVTNoDisponibleError sin depender de que la BD este vacia.
    """
    expediente_id = _expediente_sancionatorio_con_hecho_posterior_a_2026(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()  # no debe lanzar/crashear

    assert len(resultados_recibidos) == 0
    assert len(avisos) == 1
    assert avisos[0][0] == "UVT no disponible"


def test_liquidar_area_tributaria_sin_parametros_de_sancion_muestra_advertencia_sin_crash(
    qtbot, monkeypatch
):
    """
    Regresion: ParametroNoDisponibleError no estaba en la lista de except de _liquidar(),
    asi que un parametro ABIERTO no sembrado (ej. EXTEMPORANEIDAD_PCT_MENSUAL, si alguna
    vez se agrega uno nuevo sin sembrarlo) se propagaria como traceback no controlado en
    vez de mostrarse como advertencia amigable, igual que los demas errores de dominio.
    """
    expediente_id = _expediente_tributario_sin_parametros_de_sancion(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()  # no debe lanzar/crashear

    assert len(resultados_recibidos) == 0
    assert len(avisos) == 1
    assert avisos[0][0] == "Parámetro legal no configurado"


def test_liquidar_registra_auditoria_y_refresca_historial(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()

    assert page.tabla_historial.rowCount() == 1
    assert page.tabla_historial.item(0, 2).text() == "Civil / Familia"
    assert page.tabla_historial.item(0, 3).text() == "01/06/2026"


def test_liquidar_area_laboral_con_mora_incluye_sancion_moratoria(qtbot, monkeypatch):
    expediente_id = _expediente_laboral_con_mora_fase1(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()  # no debe lanzar/crashear

    assert len(avisos) == 0
    assert len(resultados_recibidos) == 1
    resultado, exp_id = resultados_recibidos[0]
    assert exp_id == expediente_id

    tipos_evento = {item.balance.event_type for item in resultado.items}
    assert "SANCION_MORATORIA" in tipos_evento
    # Sin mora, las prestaciones (cesantias + intereses + prima x2 + vacaciones)
    # de este contrato liquidan exactamente en 7860000.00 (Sprint 30: conteo
    # inclusivo, base comercial de 360 dias -- ver TestLaboralStrategy en
    # tests/services/area_strategy/). Si el saldo final supera ese
    # monto, la sancion moratoria realmente sumo un valor distinto de cero.
    assert resultado.final_balance().principal > Decimal("7860000.00")


def test_liquidar_area_laboral_con_mora_e_indexacion_ipc_muestra_toast_de_alerta(
    qtbot, monkeypatch
):
    # Sprint 43: cuando la liquidacion trae LiquidationResult.alertas no vacio (ej.
    # "Doble Actualización Prohibida" en Laboral), _on_liquidar_completado debe
    # mostrarlas via mostrar_toast (tipo "warning") -- mismo mecanismo del Sprint 36,
    # no un QMessageBox modal (la liquidacion ya se completo sin bloquear nada).
    expediente_id = _expediente_laboral_con_mora_fase1(monkeypatch)
    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    obligacion.aplica_indexacion_ipc = True
    session.commit()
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

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()

    # Un contrato con salario mensual de hasta 2 SMMLV ahora también causa auxilio de
    # transporte (Sprint 131, bloque F): sin ese parámetro sembrado en la prueba, sale
    # además su alerta; aquí solo importa la de doble actualización.
    dobles = [t for t in toasts_mostrados if "Doble Actualización Prohibida" in t[0]]
    assert len(dobles) == 1
    assert dobles[0][1] == "warning"


def test_liquidar_area_laboral_pagado_a_tiempo_no_incluye_sancion_moratoria(qtbot, monkeypatch):
    expediente_id = _expediente_laboral_pagado_a_tiempo(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()  # no debe lanzar/crashear

    assert len(avisos) == 0
    assert len(resultados_recibidos) == 1
    resultado, exp_id = resultados_recibidos[0]
    assert exp_id == expediente_id

    tipos_evento = {item.balance.event_type for item in resultado.items}
    assert "SANCION_MORATORIA" not in tipos_evento
    # LIQUIDATION_CUTOFF es la fila de cierre que agrega el motor cuando el
    # ultimo evento (fecha_fin) es anterior a fecha_corte -- no es una
    # prestacion, no altera el saldo.
    assert tipos_evento == {
        "CESANTIAS",
        "INTERESES_CESANTIAS",
        "PRIMA_JUNIO",
        "PRIMA_DICIEMBRE",
        "VACACIONES",
        "LIQUIDATION_CUTOFF",
    }
    assert resultado.final_balance().principal == Decimal("7860000.00")


def test_liquidar_area_laboral_con_seguridad_social_no_lanza_detached_instance_error(
    qtbot, monkeypatch
):
    # Regresion: obligacion.eventos_laborales se accede por primera vez dentro
    # de LaboralStrategy.liquidar() (para calcular dias_suspension) cuando
    # incluir_seguridad_social=True. _liquidar() debe forzar ese lazy-load
    # ANTES de session.close(), igual que ya hacia con abonos -- de lo
    # contrario SQLAlchemy lanza DetachedInstanceError en la GUI real (no se
    # ve en tests que usan una Obligacion transiente, nunca adjunta a sesion).
    expediente_id = _expediente_laboral_con_seguridad_social(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()  # no debe lanzar DetachedInstanceError

    assert len(avisos) == 0
    assert len(resultados_recibidos) == 1
    resultado, exp_id = resultados_recibidos[0]
    assert exp_id == expediente_id

    tipos_evento = {item.balance.event_type for item in resultado.items}
    assert "COTIZACION_PENSION" in tipos_evento


def test_liquidar_civil_familia_con_beneficiario_no_lanza_detached_instance_error(
    qtbot, monkeypatch
):
    """Sprint 74: obligacion.beneficiario se accede dentro de
    CivilFamiliaStrategy._eventos_de_obligacion (para topar la generacion de
    cuotas por vigencia) -- _liquidar_en_hilo_de_fondo debe forzar ese
    lazy-load ANTES de session.close(), igual que ya hace con
    eventos_laborales/descuentos_laborales, o SQLAlchemy lanza
    DetachedInstanceError en la GUI real."""
    expediente_id = _expediente_civil_familia_con_beneficiario(monkeypatch)

    resultados_recibidos = []

    def capturar(resultado, exp_id):
        resultados_recibidos.append((resultado, exp_id))

    avisos = []
    monkeypatch.setattr(
        "app.views.expediente_detalle.QMessageBox.warning",
        lambda parent, titulo, mensaje: avisos.append((titulo, mensaje)),
    )

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()  # no debe lanzar DetachedInstanceError

    assert len(avisos) == 0
    assert len(resultados_recibidos) == 1


def test_liquidar_deshabilita_el_boton_mientras_esta_en_curso(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    page = ExpedienteDetallePage()
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    assert page.boton_liquidar.isEnabled() is True

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()
        assert page.boton_liquidar.isEnabled() is False

    assert page.boton_liquidar.isEnabled() is True


def test_liquidar_ignora_llamada_concurrente_mientras_hay_una_en_curso(qtbot, monkeypatch):
    expediente_id = _expediente_con_obligacion(monkeypatch)

    llamadas = []

    def capturar(resultado, exp_id):
        llamadas.append((resultado, exp_id))

    page = ExpedienteDetallePage(on_liquidado=capturar)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()
        page._liquidar()  # concurrente -- debe ser ignorada, el boton ya esta deshabilitado

    assert len(llamadas) == 1


def test_liquidar_recuerda_la_fecha_de_corte_del_ultimo_resultado(qtbot, monkeypatch):
    # Sprint 107: la pantalla de resultados necesita la fecha de corte de la
    # liquidacion mostrada para el interruptor "Ver con/sin indexación".
    from PySide6.QtCore import QDate

    expediente_id = _expediente_con_obligacion(monkeypatch)
    page = ExpedienteDetallePage(on_liquidado=lambda resultado, exp_id: None)
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    page.campo_fecha_corte_liquidacion.setDate(QDate(2026, 5, 15))

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()

    assert page.fecha_corte_ultimo_resultado == date(2026, 5, 15)


def test_liquidar_laboral_con_horas_extra_las_suma_como_rubro_propio(qtbot, monkeypatch):
    # Contrato 2020 + HED 10 h x 10.000 x 1,25 = 125.000,00. Su promedio mensual
    # (125.000 / 12 = 10.416,67) entra en la base de cesantias y prima: prestaciones
    # 7.882.083,35 (en vez de 7.860.000,00). Corte el mismo dia de terminacion: sin mora.
    expediente_id = _expediente_laboral_sin_mora(monkeypatch)
    _agregar_hora_extra_hed(expediente_id)

    resultados_recibidos = []
    page = ExpedienteDetallePage(
        on_liquidado=lambda resultado, exp_id: resultados_recibidos.append(resultado)
    )
    qtbot.addWidget(page)
    page.cargar_expediente(expediente_id)
    page.campo_fecha_corte_liquidacion.setDate(date(2020, 12, 31))

    with qtbot.waitSignal(page.liquidacion_finalizada, timeout=5000):
        page._liquidar()

    resultado = resultados_recibidos[0]
    filas = [item for item in resultado.items if item.balance.event_type == "HORAS_EXTRA"]
    assert len(filas) == 1
    assert filas[0].concept.startswith("Horas extra HED")
    assert resultado.final_balance().principal == Decimal("8007083.35")
