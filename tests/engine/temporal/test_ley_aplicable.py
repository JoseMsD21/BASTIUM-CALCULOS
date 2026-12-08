from datetime import date

from app.engine.temporal.ley_aplicable import (
    FECHA_VIGENCIA_CPT,
    LeyProcesalLaboral,
    ley_aplicable,
)


def test_fecha_vigencia_cpt_por_defecto_es_6_de_abril_de_2026():
    assert FECHA_VIGENCIA_CPT == date(2026, 4, 6)


def test_termino_iniciado_antes_de_la_vigencia_sigue_la_ley_anterior_con_alerta():
    r = ley_aplicable(date(2026, 4, 5))
    assert r.ley is LeyProcesalLaboral.CPT_ANTERIOR
    assert r.alerta == (
        "Término iniciado antes de la vigencia del nuevo Código Procesal del Trabajo: "
        "se aplica la ley vigente al iniciar el término"
    )


def test_termino_iniciado_desde_la_vigencia_aplica_el_nuevo_codigo_sin_alerta():
    for dia in (date(2026, 4, 6), date(2027, 1, 1)):
        r = ley_aplicable(dia)
        assert r.ley is LeyProcesalLaboral.NUEVO_CPT
        assert r.alerta is None


def test_la_fecha_de_vigencia_es_parametro():
    # Otras fuentes citan el 2 de abril de 2026: se puede cambiar al cotejar el Diario Oficial.
    r = ley_aplicable(date(2026, 4, 3), fecha_vigencia_cpt=date(2026, 4, 2))
    assert r.ley is LeyProcesalLaboral.NUEVO_CPT
    assert r.fecha_vigencia_cpt == date(2026, 4, 2)
