"""Prescripción laboral, Ley 2452 de 2025 (arts. 298, 300, 317-322)."""

from datetime import date

import pytest

from app.engine.labor.prescripcion_laboral import (
    ALERTA_DEMANDA_NO_INTERRUMPE,
    AccionLaboral,
    calcular_prescripcion_laboral,
)
from app.engine.temporal.ley_aplicable import LeyProcesalLaboral

NUEVA = date(2026, 6, 1)  # radicación con el nuevo CPT (vigente desde 06/04/2026)
VIEJA = date(2026, 3, 1)


def test_ordinaria_tres_anios():
    r = calcular_prescripcion_laboral(date(2024, 2, 5), NUEVA)
    assert r.plazo_meses == 36
    assert r.fecha_vencimiento == date(2027, 2, 5)  # viernes hábil
    assert r.ley is LeyProcesalLaboral.NUEVO_CPT


def test_esta_prescrita_en_la_fecha_limite():
    r = calcular_prescripcion_laboral(date(2024, 2, 5), NUEVA)
    assert not r.esta_prescrita(date(2027, 2, 4))
    assert r.esta_prescrita(date(2027, 2, 5))


def test_estabilidad_reforzada_cambia_de_3_a_2_anios_segun_radicacion():
    nueva = calcular_prescripcion_laboral(
        date(2025, 7, 1), NUEVA, AccionLaboral.ESTABILIDAD_REFORZADA
    )
    vieja = calcular_prescripcion_laboral(
        date(2025, 7, 1), VIEJA, AccionLaboral.ESTABILIDAD_REFORZADA
    )
    assert nueva.plazo_meses == 24
    assert vieja.plazo_meses == 36


def test_fuero_sindical_un_anio_y_antes_dos_meses():
    nuevo = calcular_prescripcion_laboral(
        date(2026, 1, 12), NUEVA, AccionLaboral.FUERO_SINDICAL_EMPLEADOR
    )
    viejo = calcular_prescripcion_laboral(
        date(2026, 1, 12), VIEJA, AccionLaboral.FUERO_SINDICAL_EMPLEADOR
    )
    assert nuevo.plazo_meses == 12
    assert viejo.plazo_meses == 2


def test_reclamo_escrito_interrumpe_una_sola_vez():
    r = calcular_prescripcion_laboral(
        date(2024, 2, 5),
        NUEVA,
        fecha_reclamo_escrito=date(2025, 3, 3),
    )
    assert r.fecha_vencimiento == date(2028, 3, 3)


def test_reclamo_posterior_al_vencimiento_no_revive():
    r = calcular_prescripcion_laboral(
        date(2020, 2, 5), NUEVA, fecha_reclamo_escrito=date(2026, 1, 5)
    )
    assert r.fecha_vencimiento == date(2023, 2, 6)  # 05/02/2023 es domingo


def test_reconocimiento_reinicia_el_conteo():
    r = calcular_prescripcion_laboral(
        date(2024, 2, 5), NUEVA, fecha_reconocimiento=date(2026, 8, 10)
    )
    assert r.fecha_vencimiento == date(2029, 8, 10)


def test_suspension_suma_los_dias():
    r = calcular_prescripcion_laboral(date(2024, 2, 5), NUEVA, dias_suspension=30)
    assert r.fecha_vencimiento == date(2027, 3, 8)  # 07/03/2027 es domingo: lunes hábil


def test_suspension_negativa_es_error():
    with pytest.raises(ValueError):
        calcular_prescripcion_laboral(date(2024, 2, 5), NUEVA, dias_suspension=-1)


def test_demanda_notificada_dentro_del_anio_interrumpe_desde_la_radicacion():
    r = calcular_prescripcion_laboral(
        date(2024, 2, 5),
        NUEVA,
        fecha_radicacion_demanda=date(2027, 1, 20),
        fecha_notificacion_demandado=date(2027, 6, 1),
    )
    assert r.fecha_interrupcion_demanda == date(2027, 1, 20)
    assert r.interrumpida_por_demanda
    assert not r.esta_prescrita(date(2030, 1, 1))
    assert r.alertas == ()


def test_demanda_notificada_tarde_interrumpe_desde_la_notificacion():
    r = calcular_prescripcion_laboral(
        date(2024, 2, 5),
        NUEVA,
        fecha_radicacion_demanda=date(2027, 1, 20),
        fecha_notificacion_demandado=date(2028, 6, 1),
    )
    assert r.fecha_interrupcion_demanda == date(2028, 6, 1)
    assert not r.interrumpida_por_demanda
    assert r.esta_prescrita(date(2028, 6, 1))
    assert r.alertas == (ALERTA_DEMANDA_NO_INTERRUMPE,)


def test_reclamo_dentro_de_la_prorroga_por_suspension_cuenta():
    sin_reclamo = calcular_prescripcion_laboral(date(2024, 2, 5), NUEVA, dias_suspension=30)
    r = calcular_prescripcion_laboral(
        date(2024, 2, 5),
        NUEVA,
        dias_suspension=30,
        fecha_reclamo_escrito=date(2027, 2, 20),
    )
    assert sin_reclamo.fecha_vencimiento == date(2027, 3, 8)
    assert r.fecha_vencimiento > date(2030, 2, 19)


def test_anio_del_art_318_se_cuenta_desde_la_notificacion_al_demandante():
    r = calcular_prescripcion_laboral(
        date(2024, 2, 5),
        NUEVA,
        fecha_radicacion_demanda=date(2027, 1, 20),
        fecha_notificacion_demandante=date(2027, 3, 15),
        fecha_notificacion_demandado=date(2028, 3, 10),
    )
    assert r.fecha_interrupcion_demanda == date(2027, 1, 20)
    assert r.interrumpida_por_demanda
    assert r.alertas == ()


def test_notificacion_al_demandante_anterior_a_la_radicacion_es_error():
    with pytest.raises(ValueError):
        calcular_prescripcion_laboral(
            date(2024, 2, 5),
            NUEVA,
            fecha_radicacion_demanda=date(2027, 1, 20),
            fecha_notificacion_demandante=date(2027, 1, 10),
            fecha_notificacion_demandado=date(2027, 3, 1),
        )


def test_con_fechas_registradas_sin_radicacion_usa_hoy_y_lo_marca_como_estimada():
    from app.engine.labor.prescripcion_laboral import (
        calcular_prescripcion_con_fechas_registradas,
    )

    resultado, estimada = calcular_prescripcion_con_fechas_registradas(
        date(2026, 5, 4), date(2026, 2, 1), AccionLaboral.FUERO_SINDICAL_TRABAJADOR
    )

    assert estimada is True
    assert resultado.plazo_meses == 2  # CPT anterior: hoy (01/02/2026) es antes del 06/04/2026
    assert resultado.fecha_vencimiento == date(2026, 7, 6)  # 04/07 es sábado


def test_con_fechas_registradas_la_radicacion_real_define_el_regimen():
    from app.engine.labor.prescripcion_laboral import (
        calcular_prescripcion_con_fechas_registradas,
    )

    resultado, estimada = calcular_prescripcion_con_fechas_registradas(
        date(2026, 5, 4),
        date(2026, 2, 1),
        AccionLaboral.FUERO_SINDICAL_TRABAJADOR,
        fecha_radicacion_demanda=date(2026, 6, 1),
    )

    assert estimada is False
    assert resultado.plazo_meses == 12  # nuevo CPT
    assert resultado.fecha_vencimiento == date(2027, 5, 4)


def test_con_fechas_registradas_reclamo_reconocimiento_y_suspension():
    from app.engine.labor.prescripcion_laboral import (
        calcular_prescripcion_con_fechas_registradas,
    )

    base = dict(fecha_radicacion_demanda=date(2026, 6, 1))
    args = (date(2026, 5, 4), date(2026, 2, 1), AccionLaboral.FUERO_SINDICAL_TRABAJADOR)

    reclamo, _ = calcular_prescripcion_con_fechas_registradas(
        *args, **base, fecha_reclamo_escrito=date(2026, 9, 1)
    )
    reconocimiento, _ = calcular_prescripcion_con_fechas_registradas(
        *args, **base, fecha_reconocimiento=date(2026, 10, 1)
    )
    suspension, _ = calcular_prescripcion_con_fechas_registradas(*args, **base, dias_suspension=10)

    assert reclamo.fecha_vencimiento == date(2027, 9, 1)
    assert reconocimiento.fecha_vencimiento == date(2027, 10, 1)
    assert suspension.fecha_vencimiento == date(2027, 5, 14)
