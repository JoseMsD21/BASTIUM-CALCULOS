"""Diagnóstico del caso: qué falta para redactar y liquidar."""

import pytest

from app.gestor.casos.auto_calculo import CalculoAutomatico
from app.gestor.flujo.diagnostico import ServicioDiagnostico


def _completar_alimentos(casos, caso_id, reajuste="Ninguno"):
    casos.agregar_parte(
        caso_id,
        "demandado",
        "Carlos Andrés Pérez",
        genero="M",
        documento_numero="1075222333",
        direccion="Calle 5 # 10-20, Neiva",
    )
    casos.agregar_parte(
        caso_id, "alimentario", "Sofía Pérez Gómez", genero="F", fecha_nacimiento="12/03/2015"
    )
    return casos.aplicar_datos(
        caso_id,
        {
            "ciudad_juzgado": "Neiva",
            "titulo_ejecutivo": "acta de conciliación",
            "fecha_titulo": "10 de mayo de 2024",
            "autoridad_titulo": "Comisaría Segunda de Neiva",
            "cuota_mensual": "$ 300.000",
            "dia_pago": "5",
            "tipo_reajuste": reajuste,
            "cuotas_adeudadas_desde": "05/11/2025",
        },
    )


@pytest.fixture
def auto(casos, ctx):
    calculo = CalculoAutomatico(casos)
    calculo.conectar()
    return calculo


def test_diagnostico_guia_el_siguiente_paso(casos, caso_alimentos, ctx, auto):
    diagnostico = ServicioDiagnostico(casos, None, auto)
    d = diagnostico.diagnosticar(caso_alimentos)
    assert d.etapa == "preparacion" and d.etapas[0]["estado"] == "actual"
    assert d.siguiente_paso.startswith("Complete el dato")
    _completar_alimentos(casos, caso_alimentos)
    ctx.despachar()
    d = diagnostico.diagnosticar(caso_alimentos)
    assert d.completitud == 100 and not d.faltan_para_liquidar
    assert [doc.clave for doc in d.documentos] == ["poder_especial", "demanda_ejecutiva_alimentos"]
    assert "formato" in d.siguiente_paso
