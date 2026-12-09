"""Conocimiento del gestor: corpus local, citas y consultas.

Las pruebas de documentos de la suite llegan con su fase (ADR-010).
"""

import pytest

from app.gestor.agentes.base import Nivel, Respuesta
from app.gestor.agentes.enrutador import Enrutador, Eslabon
from app.gestor.conocimiento import cuadernos
from app.gestor.conocimiento.citas import encontrar
from app.gestor.conocimiento.corpus import fragmentar
from app.gestor.conocimiento.servicio import ServicioConocimiento, nivel_por_complejidad
from app.gestor.nucleo.errores import DatoInvalido
from tests.gestor.ayudas import CODIGO_CIVIL


def test_fragmentar_por_articulos():
    partes = fragmentar(CODIGO_CIVIL, "norma")
    assert [u for u, _ in partes] == ["ART-1617", "ART-1653"]


def test_buscar_y_estado_de_citas(corpus):
    resultados = corpus.buscar("interés legal mora dinero", "CIVIL")
    assert resultados and resultados[0].ubicacion == "ART-1617"
    estados = {
        c.clave: corpus.estado_cita(c)[0]
        for c in encontrar("art. 1617 del Código Civil, art. 9999 del Código Civil y CGP art. 422")
    }
    assert estados == {
        "CC/ART-1617": "VERIFICADA",
        "CC/ART-9999": "ARTICULO_INEXISTENTE",
        "CGP/ART-422": "NO_ENCONTRADA",
    }


def test_ingesta_idempotente_y_formato_rechazado(corpus, tmp_path):
    ruta = tmp_path / "otra.txt"
    ruta.write_text(CODIGO_CIVIL, encoding="utf-8")
    assert corpus.ingerir(ruta, "CIVIL", "X", "norma", "Código Civil") == 1
    with pytest.raises(DatoInvalido):
        corpus.ingerir(tmp_path / "x.exe", "CIVIL", "X", "norma", "X")


def test_conocimiento_sin_ia_devuelve_fragmentos_reales(corpus):
    r = ServicioConocimiento(corpus).responder("¿Cómo se imputan los pagos a intereses?")
    assert r.fragmentos and r.fragmentos[0].ubicacion == "ART-1653"


def test_puente_notebooklm(corpus, casos, caso_completo, tmp_path):
    carpeta = cuadernos.exportar_coleccion(corpus, "CIVIL", tmp_path)
    assert (carpeta / "INDICE.md").read_text(encoding="utf-8").count("CC") >= 1
    pregunta = cuadernos.preparar_pregunta(
        casos.paquete_para_conocimiento(caso_completo), "¿Procede el embargo del salario?"
    )
    assert "Carlos Andrés Pérez" not in pregunta and "[PERSONA_" in pregunta
    revision = cuadernos.registrar_respuesta(
        corpus, "CIVIL", "¿Interés?", "Según el art. 1617 del Código Civil y la T-999 de 2099."
    )
    assert {c["estado"] for c in revision["citas"]} == {"VERIFICADA", "NO_ENCONTRADA"}
    assert len(revision["sin_respaldo"]) == 1


class _ProveedorFalso:
    """Proveedor en memoria (sin red) para probar la validación de lo que devuelve la IA."""

    nombre = "falso"
    es_local = True

    def __init__(self, texto: str) -> None:
        self.texto = texto
        self.recibido: list[str] = []

    def generar(self, modelo, solicitud):
        self.recibido.append(solicitud.usuario)
        return Respuesta(self.texto, self.nombre, modelo, 10, 5)


def _enrutador(ctx, texto):
    cadena = [Eslabon("falso", "modelo-prueba")]
    proveedor = _ProveedorFalso(texto)
    cadenas = {"bajo": cadena, "medio": cadena, "alto": cadena}
    return Enrutador(ctx, {"falso": proveedor}, cadenas), proveedor


def test_consulta_sin_fuentes_lo_dice(corpus):
    respuesta = ServicioConocimiento(corpus).responder("criptomonedas en el espacio")
    assert respuesta.fragmentos == [] and not respuesta.fundada


def test_consulta_con_el_enrutador_real_sigue_sin_ia(ctx, corpus):
    respuesta = ServicioConocimiento(corpus, Enrutador.desde_config(ctx)).responder(
        "interés legal por mora en dinero"
    )
    assert respuesta.fragmentos and respuesta.modelo is None
    assert respuesta.texto.startswith("Fragmentos encontrados")


def test_citas_inventadas_se_marcan(ctx, corpus):
    fragmento = corpus.buscar("interés legal mora dinero")[0]
    enrutador, _ = _enrutador(ctx, f"Según F{fragmento.id} y F99999 se debe el interés legal.")
    respuesta = ServicioConocimiento(corpus, enrutador).responder(
        "interés legal por mora en dinero"
    )
    assert respuesta.citas_invalidas == ["F99999"]
    assert not respuesta.fundada
    assert respuesta.modelo == "falso:modelo-prueba"


def test_nivel_por_complejidad(corpus):
    fragmentos = corpus.buscar("interés legal mora dinero")
    assert nivel_por_complejidad("¿Cuál es la cuota?", fragmentos) is Nivel.MEDIO
    assert nivel_por_complejidad("¿Qué jurisprudencia aplica?", fragmentos) is Nivel.ALTO


def test_analizar_actuacion(ctx, corpus):
    paquete = {"proceso": {"area": "CIVIL"}}
    actuacion = {"descripcion": "Auto que inadmite", "anotacion": "interés legal por mora"}
    servicio = ServicioConocimiento(corpus, Enrutador.desde_config(ctx))
    assert servicio.analizar_actuacion(paquete, actuacion, 1) is None
    assert ServicioConocimiento(corpus).analizar_actuacion(paquete, actuacion, 1) is None

    enrutador, _ = _enrutador(ctx, '{"que_pide": "Subsanar", "citas": ["F99999"]}')
    analisis = ServicioConocimiento(corpus, enrutador).analizar_actuacion(paquete, actuacion, 1)
    assert analisis["que_pide"] == "Subsanar"
    assert analisis["pasos"] == [] and analisis["citas_invalidas"] == ["F99999"]
