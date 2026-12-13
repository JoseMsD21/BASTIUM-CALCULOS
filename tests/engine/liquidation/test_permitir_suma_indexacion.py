"""Sprint 131, bloque M: `permitir_suma_indexacion_intereses` (despacho, 29/11/2026, P2)."""

from app.engine.liquidation.politica import permitir_suma_indexacion_intereses


def test_laboral_no_permite_sumar_indexacion_e_intereses_moratorios():
    assert (
        permitir_suma_indexacion_intereses("LABORAL", interes_civil_sobre_indexado=False) is False
    )
    assert (
        permitir_suma_indexacion_intereses("LABORAL", interes_civil_sobre_indexado=True) is False
    )


def test_comercial_solo_permite_la_suma_con_el_interes_civil_sobre_el_capital_indexado():
    assert (
        permitir_suma_indexacion_intereses("COMERCIAL", interes_civil_sobre_indexado=False)
        is False
    )
    assert (
        permitir_suma_indexacion_intereses("COMERCIAL", interes_civil_sobre_indexado=True) is True
    )


def test_civil_con_el_6_por_ciento_si_permite_la_suma():
    assert permitir_suma_indexacion_intereses("CIVIL_FAMILIA", interes_civil_sobre_indexado=True)
