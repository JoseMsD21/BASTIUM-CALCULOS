from datetime import date

from app.engine.temporal.calendar import CalendarUtils


def test_es_dia_habil_fin_de_semana():
    assert CalendarUtils.es_dia_habil(date(2026, 1, 3)) is False  # sábado
    assert CalendarUtils.es_dia_habil(date(2026, 1, 4)) is False  # domingo


def test_es_dia_habil_dia_normal():
    assert CalendarUtils.es_dia_habil(date(2026, 1, 13)) is True  # martes normal


def test_es_dia_habil_festivo_fijo():
    assert CalendarUtils.es_dia_habil(date(2026, 1, 1)) is False  # Año Nuevo


def test_es_dia_habil_ley_emiliani():
    # San José (19 de marzo) se traslada por Ley Emiliani al lunes siguiente,
    # 23 de marzo de 2026. La fecha real del festivo (jueves 19) queda hábil;
    # la fecha observada (lunes 23) queda inhábil. (No se usa Reyes Magos/6 de
    # enero como ejemplo porque esa fecha cae siempre dentro de la vacancia
    # judicial de fin de año, Sprint 6 -- quedaría inhábil por esa razón
    # también, sin aislar el efecto de la Ley Emiliani.)
    assert CalendarUtils.es_dia_habil(date(2026, 3, 19)) is True
    assert CalendarUtils.es_dia_habil(date(2026, 3, 23)) is False


def test_es_dia_habil_vacancia_judicial_fin_de_anio():
    # Respuesta del despacho (docs/despacho/Preguntas-Para-Abogado-Respondidas.md, Sprint 6):
    # vacancia
    # judicial del 20 de diciembre al 10 de enero, inclusive (corregido el 27/11/2026).
    assert CalendarUtils.es_dia_habil(date(2025, 12, 19)) is True  # víspera, aún hábil
    assert CalendarUtils.es_dia_habil(date(2025, 12, 20)) is False  # primer día de vacancia
    assert CalendarUtils.es_dia_habil(date(2024, 1, 10)) is False  # último día de vacancia
    assert CalendarUtils.es_dia_habil(date(2026, 1, 11)) is False  # domingo, no hábil
    assert (
        CalendarUtils.es_dia_habil(date(2026, 1, 13)) is True
    )  # ya fuera de vacancia y sin festivo


def test_es_dia_habil_12_de_enero_habil_salvo_que_caiga_festivo_o_fin_de_semana():
    # El despacho es explícito: "El 12 de enero es hábil (salvo que caiga fin de
    # semana/festivo)". En 2026 cae festivo (Reyes Magos observado, Ley
    # Emiliani) por pura coincidencia de calendario, no por la vacancia -- en un
    # año donde el 12 de enero no sea festivo ni fin de semana, debe ser hábil.
    # 2033-01-12 es miércoles y no es festivo (verificado con la libreria
    # holidays: cuando el 12 de enero cae lunes, SIEMPRE coincide con Reyes
    # Magos observado, porque el 6 de enero cae martes esa misma semana).
    assert CalendarUtils.es_dia_habil(date(2033, 1, 12)) is True


def test_es_dia_habil_semana_santa_extendida():
    # Respuesta del despacho (Sprint 6): excluir también Lunes, Martes y
    # Miércoles Santo, además de Jueves/Viernes Santo (ya festivos). Semana
    # Santa 2026: Jueves Santo = 2026-04-02.
    assert CalendarUtils.es_dia_habil(date(2026, 3, 30)) is False  # Lunes Santo
    assert CalendarUtils.es_dia_habil(date(2026, 3, 31)) is False  # Martes Santo
    assert CalendarUtils.es_dia_habil(date(2026, 4, 1)) is False  # Miércoles Santo
    assert CalendarUtils.es_dia_habil(date(2026, 4, 2)) is False  # Jueves Santo (ya festivo)
    assert CalendarUtils.es_dia_habil(date(2026, 4, 3)) is False  # Viernes Santo (ya festivo)
    assert (
        CalendarUtils.es_dia_habil(date(2026, 3, 16)) is True
    )  # lunes anterior, fuera de semana santa


def test_sumar_dias_habiles_no_cuenta_fecha_inicio():
    # fecha_inicio es lunes hábil, sin festivos cerca. sumar 1 día hábil debe
    # devolver el martes, NUNCA el mismo lunes (fecha_inicio no cuenta como día 1).
    lunes = date(2026, 1, 13)
    assert CalendarUtils.sumar_dias_habiles(lunes, 1) == date(2026, 1, 14)


def test_sumar_dias_habiles_cruza_fin_de_semana_y_festivo():
    # Verificado independientemente (script standalone con la libreria holidays,
    # sin reusar CalendarUtils): 10 días hábiles desde el lunes 2025-12-22 (sin
    # contar ese día) caen en lunes 2026-01-26. Todo el rango 2025-12-23 a
    # 2026-01-11 queda inhábil por la vacancia judicial de fin de año (Sprint 6,
    # docs/despacho/Preguntas-Para-Abogado-Respondidas.md), y 2026-01-12 tambien es inhábil (Reyes
    # Magos
    # observado, Ley Emiliani) -- el primer día hábil real es 2026-01-13.
    inicio = date(2025, 12, 22)
    assert CalendarUtils.sumar_dias_habiles(inicio, 10) == date(2026, 1, 26)


def test_sumar_dias_habiles_rechaza_n_negativo():
    import pytest

    with pytest.raises(ValueError):
        CalendarUtils.sumar_dias_habiles(date(2026, 1, 13), -1)


def test_dias_habiles_entre_no_cuenta_fecha_inicio():
    lunes = date(2026, 1, 13)
    martes = date(2026, 1, 14)
    assert CalendarUtils.dias_habiles_entre(lunes, martes) == 1
    assert CalendarUtils.dias_habiles_entre(lunes, lunes) == 0


def test_dias_habiles_entre_es_inverso_de_sumar_dias_habiles():
    inicio = date(2025, 12, 22)
    fin = CalendarUtils.sumar_dias_habiles(inicio, 10)
    assert CalendarUtils.dias_habiles_entre(inicio, fin) == 10


def test_dias_habiles_entre_rechaza_fin_anterior_a_inicio():
    import pytest

    with pytest.raises(ValueError):
        CalendarUtils.dias_habiles_entre(date(2026, 1, 14), date(2026, 1, 13))


def test_notificacion_surtida_el_cruza_festivo():
    # Verificado independientemente: envío el miércoles 2025-12-24, dentro de la
    # vacancia judicial de fin de año (20 dic - 10 ene). Todo lo que
    # sigue hasta 2026-01-11 queda inhábil, y 2026-01-12 también (Reyes Magos
    # observado, Ley Emiliani) -- el primer día hábil real es 2026-01-13, el
    # segundo 2026-01-14.
    envio = date(2025, 12, 24)
    assert CalendarUtils.notificacion_surtida_el(envio) == date(2026, 1, 14)


def test_vencimiento_calendario_desborde_fin_de_mes():
    # 30 de enero + 1 mes: febrero de 2025 (no bisiesto) solo tiene 28 días.
    # El 28 de febrero de 2025 es viernes hábil, no requiere corrimiento.
    inicio = date(2025, 1, 30)
    assert CalendarUtils.vencimiento_calendario(inicio, 1) == date(2025, 2, 28)


def test_vencimiento_calendario_corre_a_dia_habil_por_fin_de_semana():
    # 28 de febrero de 2026 + 1 mes -> 28 de marzo de 2026, que es sábado. El
    # lunes 30 (antes el primer hábil) ahora es Lunes Santo, martes 31 Martes
    # Santo, miércoles 1 de abril Miércoles Santo (Sprint 6: los tres quedan
    # inhábiles), jueves 2 y viernes 3 ya eran festivos (Jueves/Viernes Santo),
    # y el fin de semana 4-5 tampoco cuenta -- el primer hábil real es
    # lunes 2026-04-06.
    inicio = date(2026, 2, 28)
    assert CalendarUtils.vencimiento_calendario(inicio, 1) == date(2026, 4, 6)


def test_vencimiento_calendario_corre_a_dia_habil_por_festivo():
    # 1 de abril de 2026 + 1 mes -> 1 de mayo de 2026 (Día del Trabajo,
    # viernes, festivo). Corre al siguiente hábil: fin de semana 2-3 mayo
    # inhábil, lunes 4 de mayo sí.
    inicio = date(2026, 4, 1)
    assert CalendarUtils.vencimiento_calendario(inicio, 1) == date(2026, 5, 4)


def test_vencimiento_calendario_rechaza_meses_menor_a_uno():
    import pytest

    with pytest.raises(ValueError):
        CalendarUtils.vencimiento_calendario(date(2026, 1, 1), 0)


def test_dias_comerciales_360_mismo_dia_cuenta_como_1():
    dia = date(2025, 6, 10)
    assert CalendarUtils.dias_comerciales_360(dia, dia) == 1


def test_dias_comerciales_360_un_ano_completo_da_360_dias():
    # Contrato de un año calendario completo (2020, bisiesto): bajo la
    # premisa comercial de meses de 30 días, el 31 de diciembre se topa a
    # "día 30" -- un año completo da exactamente 360 días comerciales
    # (12 meses x 30 días), no 365/366 días reales. Verificado también
    # ejecutando el código real antes de escribir este plan.
    assert CalendarUtils.dias_comerciales_360(date(2020, 1, 1), date(2020, 12, 31)) == 360


def test_dias_comerciales_360_topa_dia_31_a_30():
    # Enero completo (31 días reales) cuenta como 30 días comerciales: el
    # día 31 se topa a "día 30" del mes de 30 días.
    assert CalendarUtils.dias_comerciales_360(date(2025, 1, 1), date(2025, 1, 31)) == 30


def test_dias_comerciales_360_febrero_bisiesto_no_se_topa():
    # Febrero de un año bisiesto (2024, 29 días reales) no excede 30 -- no
    # hay topeo, cuenta sus 29 días reales + 1 (inclusivo) = 29. Confirma
    # que el topeo a 30 solo actúa sobre el día 31, no sobre meses cortos.
    assert CalendarUtils.dias_comerciales_360(date(2024, 2, 1), date(2024, 2, 29)) == 29


def test_dias_comerciales_360_periodo_parcial_cinco_meses():
    # 2024-01-01 a 2024-06-01: 5 meses completos bajo la premisa comercial
    # (5 x 30 = 150 días) + 1 (inclusivo) = 151. Verificado también
    # ejecutando el código real antes de escribir este plan.
    assert CalendarUtils.dias_comerciales_360(date(2024, 1, 1), date(2024, 6, 1)) == 151


def test_dias_comerciales_360_rechaza_fin_anterior_a_inicio():
    import pytest

    with pytest.raises(ValueError):
        CalendarUtils.dias_comerciales_360(date(2025, 1, 2), date(2025, 1, 1))


# --- Sprint 131, bloque D (parte 1): vacancia hasta el 10 de enero y perfiles ---
# Respuesta del despacho del 27/11/2026, Sprint 118 P1 y P6
# (docs/despacho/Preguntas-Para-Abogado-Respondidas.md): Ley 31 de 1971 art. 1 lit. b.


def test_vacancia_termina_el_10_de_enero_y_el_11_es_habil():
    # 2024-01-10 es miércoles (vacancia); 2024-01-11 es jueves, sin festivo: hábil.
    assert CalendarUtils.es_dia_habil(date(2024, 1, 10)) is False
    assert CalendarUtils.es_dia_habil(date(2024, 1, 11)) is True


def test_cinco_dias_habiles_desde_5_enero_2028_vencen_17_enero():
    # Ejemplo del despacho: Reyes Magos 2028 se traslada al lunes 10/01.
    assert CalendarUtils.sumar_dias_habiles(date(2028, 1, 5), 5) == date(2028, 1, 17)


def test_plazo_que_vence_en_vacancia_pasa_al_11_de_enero():
    # Un mes desde el 10/12/2027 -> 10/01/2028 (vacancia y festivo trasladado):
    # el primer hábil es el martes 11/01/2028.
    assert CalendarUtils.vencimiento_calendario(date(2027, 12, 10), 1) == date(2028, 1, 11)
    # Un mes desde el 03/12/2027 -> 03/01/2028 (en vacancia): también pasa al 11/01.
    assert CalendarUtils.vencimiento_calendario(date(2027, 12, 3), 1) == date(2028, 1, 11)


def test_perfil_por_defecto_es_judicial_ordinario():
    from app.engine.temporal.calendar import PerfilCalendario

    f = date(2024, 1, 3)  # miércoles dentro de la vacancia
    assert CalendarUtils.es_dia_habil(f) is False
    assert CalendarUtils.es_dia_habil(f, PerfilCalendario.JUDICIAL_ORDINARIO) is False


def test_perfil_administrativo_sin_vacancia_ni_semana_santa_pero_con_festivos():
    from app.engine.temporal.calendar import PerfilCalendario

    adm = PerfilCalendario.ADMINISTRATIVO
    assert CalendarUtils.es_dia_habil(date(2024, 1, 3), adm) is True  # vacancia no aplica
    assert CalendarUtils.es_dia_habil(date(2026, 3, 30), adm) is True  # Lunes Santo
    assert CalendarUtils.es_dia_habil(date(2026, 4, 2), adm) is False  # Jueves Santo festivo
    assert CalendarUtils.es_dia_habil(date(2026, 1, 3), adm) is False  # sábado
    assert CalendarUtils.es_dia_habil(date(2024, 1, 1), adm) is False  # Año Nuevo


def test_perfiles_tutela_y_habeas_corpus_todos_los_dias_son_habiles():
    from app.engine.temporal.calendar import PerfilCalendario

    for perfil in (PerfilCalendario.TUTELA, PerfilCalendario.HABEAS_CORPUS):
        assert CalendarUtils.es_dia_habil(date(2026, 1, 3), perfil) is True  # sábado
        assert CalendarUtils.es_dia_habil(date(2026, 1, 1), perfil) is True  # festivo
        assert CalendarUtils.es_dia_habil(date(2024, 1, 3), perfil) is True  # vacancia
        assert CalendarUtils.sumar_dias_habiles(date(2026, 1, 1), 3, perfil) == date(2026, 1, 4)


def test_sumar_y_contar_dias_habiles_respetan_el_perfil():
    from app.engine.temporal.calendar import PerfilCalendario

    adm = PerfilCalendario.ADMINISTRATIVO
    # Sin vacancia: 5 hábiles desde el 28/12/2027 (martes) -> 29, 30, 31, 3/1, 4/1.
    assert CalendarUtils.sumar_dias_habiles(date(2027, 12, 28), 5, adm) == date(2028, 1, 4)
    assert CalendarUtils.dias_habiles_entre(date(2027, 12, 28), date(2028, 1, 4), adm) == 5
    assert CalendarUtils.vencimiento_calendario(date(2027, 12, 3), 1, adm) == date(2028, 1, 3)


# --- Bloque D, parte 2: perfil MERCANTIL_CONVENCIONAL y calcular_vencimiento -------------


def test_mercantil_convencional_cuenta_dias_comunes_pero_cierra_en_habil():
    from app.engine.temporal.calendar import PerfilCalendario as P
    from app.engine.temporal.calendar import UnidadPlazo

    # Plazo convencional de 5 días: cuenta todos los días (sáb. y dom. incluidos).
    # Desde lun 02/03/2026 el día 5 es sáb 07/03; el cierre pasa al lunes hábil 09/03.
    r = CalendarUtils.calcular_vencimiento(
        date(2026, 3, 2), 5, UnidadPlazo.DIAS_CALENDARIO, P.MERCANTIL_CONVENCIONAL
    )
    assert r.fecha == date(2026, 3, 9)
    assert [s.fecha for s in r.saltos] == [date(2026, 3, 7), date(2026, 3, 8)]
    assert all("fin de semana" in s.motivo for s in r.saltos)


def test_mercantil_convencional_no_aplica_vacancia_judicial():
    from app.engine.temporal.calendar import PerfilCalendario as P

    assert CalendarUtils.es_dia_habil(date(2027, 12, 28), P.MERCANTIL_CONVENCIONAL) is True
    assert CalendarUtils.es_dia_habil(date(2027, 12, 28)) is False


def test_calcular_vencimiento_dias_habiles_registra_dias_saltados_con_motivo():
    from app.engine.temporal.calendar import UnidadPlazo

    # 5 días hábiles desde 05/01/2028 (oro del despacho): vence 17/01/2028.
    r = CalendarUtils.calcular_vencimiento(date(2028, 1, 5), 5, UnidadPlazo.DIAS_HABILES)
    assert r.fecha == date(2028, 1, 17)
    motivos = {s.fecha: s.motivo for s in r.saltos}
    assert "fin de semana" in motivos[date(2028, 1, 8)]
    assert "festivo" in motivos[date(2028, 1, 10)]  # Reyes Magos trasladado


def test_calcular_vencimiento_meses_en_vacancia_pasa_al_primer_habil():
    from app.engine.temporal.calendar import UnidadPlazo

    r = CalendarUtils.calcular_vencimiento(date(2027, 12, 3), 1, UnidadPlazo.MESES)
    assert r.fecha == date(2028, 1, 11)
    assert any("vacancia judicial" in s.motivo for s in r.saltos)
    assert r.saltos[0].fecha == date(2028, 1, 3)


def test_calcular_vencimiento_anios_y_dias_calendario_en_dia_inhabil():
    from app.engine.temporal.calendar import UnidadPlazo

    # 1 año desde 15/03/2025 cae en domingo 15/03/2026: pasa al lunes hábil 16/03.
    r = CalendarUtils.calcular_vencimiento(date(2025, 3, 15), 1, UnidadPlazo.ANIOS)
    assert r.fecha == date(2026, 3, 16)
    # 10 días calendario desde 01/03/2026 vencen el miércoles 11/03: hábil, sin saltos.
    r2 = CalendarUtils.calcular_vencimiento(date(2026, 3, 1), 10, UnidadPlazo.DIAS_CALENDARIO)
    assert r2.fecha == date(2026, 3, 11)
    assert r2.saltos == ()


def test_calcular_vencimiento_rechaza_cantidad_no_positiva():
    import pytest

    from app.engine.temporal.calendar import UnidadPlazo

    with pytest.raises(ValueError):
        CalendarUtils.calcular_vencimiento(date(2026, 3, 2), 0, UnidadPlazo.DIAS_HABILES)


def test_perfil_penal_no_se_calcula_automaticamente():
    import pytest

    from app.engine.temporal.calendar import PerfilCalendario, PerfilPorDespachoError, UnidadPlazo

    perfil = PerfilCalendario.PENAL
    with pytest.raises(PerfilPorDespachoError, match="por despacho"):
        CalendarUtils.es_dia_habil(date(2026, 3, 2), perfil)
    with pytest.raises(PerfilPorDespachoError):
        CalendarUtils.sumar_dias_habiles(date(2026, 3, 2), 5, perfil)
    with pytest.raises(PerfilPorDespachoError):
        CalendarUtils.dias_habiles_entre(date(2026, 3, 2), date(2026, 3, 9), perfil)
    with pytest.raises(PerfilPorDespachoError):
        CalendarUtils.vencimiento_calendario(date(2026, 3, 2), 1, perfil)
    with pytest.raises(PerfilPorDespachoError):
        CalendarUtils.calcular_vencimiento(date(2026, 3, 2), 5, UnidadPlazo.DIAS_HABILES, perfil)


def test_perfil_penal_es_error_de_valor_y_cita_la_norma():
    from app.engine.temporal.calendar import (
        REGLAS_POR_PERFIL,
        PerfilCalendario,
        PerfilPorDespachoError,
    )

    assert issubclass(PerfilPorDespachoError, ValueError)
    assert REGLAS_POR_PERFIL[PerfilCalendario.PENAL].requiere_perfil_por_despacho
    assert "Ley 31/1971" in REGLAS_POR_PERFIL[PerfilCalendario.PENAL].norma


def test_los_demas_perfiles_siguen_calculando():
    from app.engine.temporal.calendar import REGLAS_POR_PERFIL, PerfilCalendario

    for perfil, reglas in REGLAS_POR_PERFIL.items():
        if perfil is not PerfilCalendario.PENAL:
            assert not reglas.requiere_perfil_por_despacho
            CalendarUtils.es_dia_habil(date(2026, 3, 2), perfil)
