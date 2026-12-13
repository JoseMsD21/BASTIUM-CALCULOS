from datetime import date

import pytest

from app.engine.tax.prescripcion_tributaria import (
    CausalInterrupcion,
    calcular_prescripcion_tributaria,
)


def test_cinco_anios_desde_la_fecha_de_inicio():
    r = calcular_prescripcion_tributaria(date(2020, 3, 15))
    assert r.plazo_anios == 5
    assert r.fecha_vencimiento == date(2025, 3, 15)
    assert r.esta_prescrita(date(2025, 3, 15)) is True
    assert r.esta_prescrita(date(2025, 3, 14)) is False
    assert r.alertas == ()


def test_la_interrupcion_reinicia_el_conteo_desde_la_causal():
    r = calcular_prescripcion_tributaria(
        date(2020, 3, 15),
        interrupciones=[(CausalInterrupcion.NOTIFICACION_MANDAMIENTO_PAGO, date(2024, 6, 1))],
    )
    assert r.fecha_vencimiento == date(2029, 6, 1)
    assert r.esta_prescrita(date(2026, 1, 1)) is False
    assert len(r.alertas) == 1


def test_una_interrupcion_posterior_al_vencimiento_no_revive_la_accion():
    r = calcular_prescripcion_tributaria(
        date(2015, 1, 10),
        interrupciones=[(CausalInterrupcion.FACILIDAD_DE_PAGO, date(2021, 1, 1))],
    )
    assert r.fecha_vencimiento == date(2020, 1, 10)
    assert r.esta_prescrita(date(2026, 1, 1)) is True


def test_varias_interrupciones_se_aplican_en_orden_cronologico():
    r = calcular_prescripcion_tributaria(
        date(2018, 2, 1),
        interrupciones=[
            (CausalInterrupcion.ADMISION_CONCORDATO, date(2023, 1, 1)),
            (CausalInterrupcion.NOTIFICACION_MANDAMIENTO_PAGO, date(2020, 1, 1)),
        ],
    )
    assert r.fecha_vencimiento == date(2028, 1, 1)


def test_interrupcion_anterior_al_inicio_es_error():
    with pytest.raises(ValueError):
        calcular_prescripcion_tributaria(
            date(2020, 1, 1),
            interrupciones=[(CausalInterrupcion.FACILIDAD_DE_PAGO, date(2019, 1, 1))],
        )
