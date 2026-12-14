from datetime import date, timedelta

import pytest

from app.engine.tax.prescripcion_tributaria import (
    CausalInterrupcion,
    Interrupcion,
    calcular_prescripcion_tributaria,
)


def test_cinco_anios_desde_la_fecha_de_inicio():
    r = calcular_prescripcion_tributaria(date(2020, 3, 15))
    assert r.plazo_anios == 5
    assert r.fecha_vencimiento == date(2025, 3, 15)
    assert r.esta_prescrita(date(2025, 3, 15)) is True
    assert r.esta_prescrita(date(2025, 3, 14)) is False
    assert r.alertas == ()


def test_mandamiento_de_pago_reinicia_desde_el_dia_siguiente_a_la_notificacion():
    r = calcular_prescripcion_tributaria(
        date(2020, 3, 15),
        interrupciones=[
            Interrupcion(CausalInterrupcion.NOTIFICACION_MANDAMIENTO_PAGO, date(2024, 6, 1))
        ],
    )
    assert r.fecha_vencimiento == date(2029, 6, 2)
    assert r.esta_prescrita(date(2026, 1, 1)) is False
    assert len(r.alertas) == 1


def test_concordato_sin_fecha_de_terminacion_deja_el_termino_interrumpido():
    r = calcular_prescripcion_tributaria(
        date(2020, 3, 15),
        interrupciones=[Interrupcion(CausalInterrupcion.CONCORDATO, None, date(2022, 1, 1))],
    )
    assert r.fecha_vencimiento is None
    assert r.esta_prescrita(date(2099, 1, 1)) is False
    assert any("interrumpido" in a for a in r.alertas)


def test_concordato_terminado_reinicia_desde_la_terminacion():
    r = calcular_prescripcion_tributaria(
        date(2020, 3, 15),
        interrupciones=[
            Interrupcion(CausalInterrupcion.CONCORDATO, date(2024, 3, 10), date(2022, 1, 1))
        ],
    )
    assert r.fecha_vencimiento == date(2029, 3, 10)


def test_liquidacion_forzosa_terminada_reinicia_desde_la_terminacion():
    r = calcular_prescripcion_tributaria(
        date(2020, 3, 15),
        interrupciones=[
            Interrupcion(
                CausalInterrupcion.LIQUIDACION_FORZOSA, date(2023, 5, 20), date(2021, 1, 1)
            )
        ],
    )
    assert r.fecha_vencimiento == date(2028, 5, 20)


def test_facilidad_de_pago_no_reinicia_y_avisa():
    r = calcular_prescripcion_tributaria(
        date(2020, 3, 15),
        interrupciones=[Interrupcion(CausalInterrupcion.FACILIDAD_DE_PAGO, date(2024, 1, 1))],
    )
    assert r.fecha_vencimiento == date(2025, 3, 15)
    assert r.interrupciones_aplicadas == ()
    assert any("no dice" in a for a in r.alertas)


def test_un_mandamiento_posterior_al_vencimiento_no_revive_la_accion():
    r = calcular_prescripcion_tributaria(
        date(2015, 1, 10),
        interrupciones=[
            Interrupcion(CausalInterrupcion.NOTIFICACION_MANDAMIENTO_PAGO, date(2021, 1, 1))
        ],
    )
    assert r.fecha_vencimiento == date(2020, 1, 10)
    assert r.esta_prescrita(date(2026, 1, 1)) is True


def test_varias_interrupciones_se_aplican_en_orden_cronologico():
    r = calcular_prescripcion_tributaria(
        date(2018, 2, 1),
        interrupciones=[
            Interrupcion(CausalInterrupcion.CONCORDATO, date(2023, 1, 1), date(2022, 1, 1)),
            Interrupcion(CausalInterrupcion.NOTIFICACION_MANDAMIENTO_PAGO, date(2020, 1, 1)),
        ],
    )
    assert r.fecha_vencimiento == date(2028, 1, 1)


def test_la_suspension_corre_el_vencimiento_en_sus_dias():
    base = calcular_prescripcion_tributaria(date(2020, 3, 15))
    r = calcular_prescripcion_tributaria(date(2020, 3, 15), dias_suspension=100)
    assert r.fecha_vencimiento == base.fecha_vencimiento + timedelta(days=100)
    assert r.dias_suspension == 100


def test_suspension_negativa_es_error():
    with pytest.raises(ValueError):
        calcular_prescripcion_tributaria(date(2020, 3, 15), dias_suspension=-1)


def test_interrupcion_anterior_al_inicio_es_error():
    with pytest.raises(ValueError):
        calcular_prescripcion_tributaria(
            date(2020, 1, 1),
            interrupciones=[Interrupcion(CausalInterrupcion.FACILIDAD_DE_PAGO, date(2019, 1, 1))],
        )


def test_concordato_que_empezo_despues_del_vencimiento_no_revive_la_accion():
    r = calcular_prescripcion_tributaria(
        date(2015, 1, 1),
        interrupciones=[
            Interrupcion(CausalInterrupcion.CONCORDATO, date(2030, 1, 1), date(2025, 1, 1))
        ],
    )
    assert r.fecha_vencimiento == date(2020, 1, 1)
    assert r.interrupciones_aplicadas == ()
    assert any("prescrita" in a for a in r.alertas)


def test_concordato_posterior_al_vencimiento_sin_terminacion_deja_la_accion_prescrita():
    r = calcular_prescripcion_tributaria(
        date(2015, 1, 1),
        interrupciones=[Interrupcion(CausalInterrupcion.CONCORDATO, None, date(2025, 1, 1))],
    )
    assert r.fecha_vencimiento == date(2020, 1, 1)
    assert r.esta_prescrita(date(2026, 12, 14)) is True


def test_concordato_que_empezo_antes_del_vencimiento_reinicia_desde_su_terminacion():
    r = calcular_prescripcion_tributaria(
        date(2015, 1, 1),
        interrupciones=[
            Interrupcion(CausalInterrupcion.CONCORDATO, date(2019, 6, 30), date(2018, 1, 1))
        ],
    )
    assert r.fecha_vencimiento == date(2024, 6, 30)


def test_liquidacion_forzosa_posterior_al_vencimiento_no_revive_la_accion():
    r = calcular_prescripcion_tributaria(
        date(2015, 1, 1),
        interrupciones=[
            Interrupcion(CausalInterrupcion.LIQUIDACION_FORZOSA, None, date(2021, 1, 1))
        ],
    )
    assert r.fecha_vencimiento == date(2020, 1, 1)


def test_concordato_sin_fecha_de_inicio_es_error():
    with pytest.raises(ValueError):
        calcular_prescripcion_tributaria(
            date(2020, 1, 1),
            interrupciones=[Interrupcion(CausalInterrupcion.CONCORDATO, date(2022, 1, 1))],
        )


def test_terminacion_anterior_al_inicio_de_la_causal_es_error():
    with pytest.raises(ValueError):
        calcular_prescripcion_tributaria(
            date(2020, 1, 1),
            interrupciones=[
                Interrupcion(CausalInterrupcion.CONCORDATO, date(2021, 1, 1), date(2022, 1, 1))
            ],
        )
