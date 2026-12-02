"""Calidad (indicadores, Pareto, causa raíz) y usuarios responsables."""

import pytest

from bastium.calidad.servicio import ServicioCalidad
from bastium.nucleo.errores import DatoInvalido
from bastium.plataforma.usuarios import ServicioUsuarios


def test_indicadores_pareto_y_gestion(ctx, clientes, casos, caso_alimentos):
    cliente_id = casos.obtener(caso_alimentos)["cliente"]["id"]
    clientes.registrar_contacto(cliente_id, "telefono", "Seguimiento", calificacion=5,
                                horas_respuesta=4)
    clientes.registrar_contacto(cliente_id, "correo", "Reclamo", sentido="entrante",
                                calificacion=2, horas_respuesta=72)
    with pytest.raises(DatoInvalido, match="1 a 5"):
        clientes.registrar_contacto(cliente_id, "correo", "x", calificacion=9)
    ctx.registrar_calidad("documentos", "bloqueo_verificador", "Cifra sin respaldo",
                          severidad="alta", caso_id=caso_alimentos)
    calidad = ServicioCalidad(ctx)
    i = calidad.indicadores()
    assert i["clientes"]["calificacion_promedio"] == "3,5"
    assert i["clientes"]["horas_respuesta_promedio"] == "38"
    assert {e["tipo"] for e in i["eventos"]} == {"atencion_cliente", "bloqueo_verificador"}
    assert i["eventos"][-1]["acumulado"] == "100 %"
    evento = calidad.eventos()[0]
    with pytest.raises(DatoInvalido):
        calidad.gestionar(evento["id"], causa_raiz="", accion_mejora="x")
    calidad.gestionar(evento["id"], causa_raiz="Sin revisión", accion_mejora="Doble control")
    assert len(calidad.eventos()) == 1
    informe = calidad.informe_markdown()
    assert "## Pareto de eventos" in informe and "bloqueo_verificador" in informe
    assert calidad.eventos_csv().splitlines()[0].startswith("id;creado_en;modulo")
    traza = clientes.trazabilidad(cliente_id)
    assert {"contacto", "calidad"} <= {e["tipo"] for e in traza}


def test_usuarios_y_responsable(ctx, casos, caso_alimentos):
    usuarios = ServicioUsuarios(ctx)
    laura = usuarios.crear("Laura Abogada", "abogado", "Laura@Despacho.co")
    assert usuarios.obtener(laura)["correo"] == "laura@despacho.co"
    with pytest.raises(DatoInvalido, match="correo"):
        usuarios.crear("X", correo="no-es-correo")
    with pytest.raises(DatoInvalido, match="principal"):
        usuarios.actualizar(1, activo=False)
    lector = usuarios.crear("Practicante", "consulta")
    with pytest.raises(DatoInvalido, match="litigar"):
        usuarios.asignar_responsable(caso_alimentos, lector)
    usuarios.asignar_responsable(caso_alimentos, laura)
    assert casos.obtener(caso_alimentos)["caso"]["responsable_id"] == laura


def test_dias_por_etapa_y_salud_de_extraccion(ctx, casos, caso_alimentos):
    casos.registrar_relato(caso_alimentos, "Relato", {"campos": [{"clave": "x"}],
                                                      "partes": [], "descartados": ["a", "b"]})
    casos.cambiar_etapa(caso_alimentos, "radicada")
    i = ServicioCalidad(ctx).indicadores()
    assert i["extraccion"] == {"relatos": 1, "datos_propuestos": 1, "datos_descartados": 2,
                               "descartados_sobre_total": "67 %"}
    etapas = {(e["proceso"], e["etapa"]) for e in i["etapas"]}
    assert ("FAM_EJECUTIVO_ALIMENTOS", "preparacion") in etapas
    assert ("FAM_EJECUTIVO_ALIMENTOS", "radicada") in etapas
    assert i["clientes"]["al_dia_en_contacto"] == "0 %"
