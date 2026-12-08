from datetime import date

import pytest

from app.engine.temporal.notificacion import (
    ALERTA_NOTIFICACION_NO_ACREDITADA,
    ALERTA_SIN_ACUSE,
    notificar_por_mensaje_de_datos,
)


def test_ejemplo_del_despacho_envio_lunes_inicia_el_jueves():
    # Envío lun 02/03/2026 → mar 03 y mié 04 → notificado el mié 04 → término desde jue 05/03.
    r = notificar_por_mensaje_de_datos(date(2026, 3, 2))
    assert r.fecha_notificada == date(2026, 3, 4)
    assert r.inicio_termino == date(2026, 3, 5)
    assert r.alertas == (ALERTA_SIN_ACUSE, ALERTA_NOTIFICACION_NO_ACREDITADA)


def test_envio_en_dia_inhabil_cuenta_desde_el_siguiente_habil():
    # Sáb 07/03/2026: los dos días son lun 09 y mar 10; el término empieza el mié 11.
    r = notificar_por_mensaje_de_datos(date(2026, 3, 7))
    assert r.fecha_notificada == date(2026, 3, 10)
    assert r.inicio_termino == date(2026, 3, 11)


def test_acuse_posterior_al_plazo_de_dos_dias_manda():
    r = notificar_por_mensaje_de_datos(date(2026, 3, 2), fecha_acuse=date(2026, 3, 9))
    assert r.fecha_notificada == date(2026, 3, 4)
    assert r.inicio_termino == date(2026, 3, 10)
    assert r.alertas == ()


def test_acuse_anterior_no_adelanta_la_notificacion():
    r = notificar_por_mensaje_de_datos(date(2026, 3, 2), fecha_acuse=date(2026, 3, 3))
    assert r.inicio_termino == date(2026, 3, 5)
    assert r.alertas == ()


def test_acuse_en_dia_inhabil_inicia_el_primer_habil_siguiente():
    # Acuse sáb 14/03/2026 → el término empieza el primer hábil después: lun 16.
    r = notificar_por_mensaje_de_datos(date(2026, 3, 2), fecha_acuse=date(2026, 3, 14))
    assert r.inicio_termino == date(2026, 3, 16)


def test_el_envio_cruza_la_vacancia_judicial():
    r = notificar_por_mensaje_de_datos(date(2027, 12, 17))
    assert r.fecha_notificada == date(2028, 1, 12)
    assert r.inicio_termino == date(2028, 1, 13)


def test_acuse_anterior_al_envio_es_error():
    with pytest.raises(ValueError):
        notificar_por_mensaje_de_datos(date(2026, 3, 2), fecha_acuse=date(2026, 3, 1))
