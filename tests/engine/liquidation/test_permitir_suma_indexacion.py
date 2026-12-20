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


def test_pensional_no_permite_sumar_indexacion_e_intereses_moratorios():
    assert (
        permitir_suma_indexacion_intereses("PENSIONAL", interes_civil_sobre_indexado=False)
        is False
    )


def test_la_orden_expresa_de_la_providencia_activa_la_suma_en_cualquier_area():
    for area in ("LABORAL", "COMERCIAL", "PENSIONAL"):
        assert permitir_suma_indexacion_intereses(
            area,
            interes_civil_sobre_indexado=False,
            orden_expresa="Sentencia 12/2026, num. 3: indexación e intereses",
        )


def test_una_orden_vacia_o_en_blanco_no_activa_la_suma():
    for orden in (None, "", "   "):
        assert (
            permitir_suma_indexacion_intereses(
                "LABORAL", interes_civil_sobre_indexado=False, orden_expresa=orden
            )
            is False
        )


def test_aviso_de_suma_ordenada_imprime_la_orden_que_la_justifica():
    from app.engine.liquidation.politica import aviso_suma_ordenada

    assert aviso_suma_ordenada(" Sentencia 12/2026, num. 3 ") == (
        "Suma de indexación e intereses moratorios por orden expresa de la providencia: "
        "Sentencia 12/2026, num. 3"
    )
    assert aviso_suma_ordenada("  ") is None
    assert aviso_suma_ordenada(None) is None
