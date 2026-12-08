"""Conocimiento del gestor: corpus local, citas y consultas.

Las pruebas de documentos de la suite llegan con su fase (ADR-010).
"""

from datetime import date

import pytest

from app.gestor.agentes.base import Nivel, Respuesta
from app.gestor.agentes.enrutador import Enrutador, Eslabon
from app.gestor.conocimiento import cuadernos
from app.gestor.conocimiento.citas import encontrar
from app.gestor.conocimiento.corpus import Corpus, fragmentar
from app.gestor.conocimiento.servicio import ServicioConocimiento, nivel_por_complejidad
from app.gestor.motor import ParametrosManuales
from app.gestor.nucleo.errores import DatoInvalido

CODIGO_CIVIL = """ARTÍCULO 1617. INDEMNIZACIÓN POR MORA EN OBLIGACIONES DE DINERO. Si la
obligación es de pagar una cantidad de dinero, la indemnización de perjuicios por la mora
está sujeta a las reglas siguientes: el interés legal se fija en seis por ciento anual.
ARTÍCULO 1653. IMPUTACIÓN DEL PAGO A INTERESES. Si se deben capital e intereses, el pago se
imputará primeramente a los intereses, salvo que el acreedor consienta expresamente.
"""


@pytest.fixture
def corpus(ctx, tmp_path):
    c = Corpus(ctx)
    ruta = tmp_path / "codigo_civil.txt"
    ruta.write_text(CODIGO_CIVIL, encoding="utf-8")
    c.ingerir(
        ruta,
        "CIVIL",
        "Código Civil (extracto)",
        "norma",
        "Código Civil",
        "http://www.secretariasenado.gov.co",
        verificado=True,
    )
    return c


@pytest.fixture
def caso_completo(casos, caso_alimentos):
    casos.agregar_parte(
        caso_alimentos,
        "demandado",
        "Carlos Andrés Pérez",
        genero="M",
        documento_numero="1075222333",
        direccion="Calle 5 # 10-20, Neiva",
        correo="carlos@ejemplo.co",
    )
    casos.agregar_parte(
        caso_alimentos,
        "alimentario",
        "Sofía Pérez Gómez",
        genero="F",
        fecha_nacimiento="2015-03-12",
    )
    casos.aplicar_datos(
        caso_alimentos,
        {
            "ciudad_juzgado": "Neiva",
            "titulo_ejecutivo": "Acta de conciliación",
            "fecha_titulo": "2024-05-10",
            "autoridad_titulo": "Comisaría Segunda de Familia de Neiva",
            "cuota_mensual": "300000",
            "dia_pago": "5",
            "tipo_reajuste": "Ninguno",
            "cuotas_adeudadas_desde": "2026-06-05",
        },
    )
    casos.agregar_hecho(
        caso_alimentos,
        "El 10 de mayo de 2024 las partes conciliaron una cuota de alimentos.",
        date(2024, 5, 10),
    )
    casos.agregar_hecho(
        caso_alimentos, "Desde junio de 2026 Carlos Andrés Pérez no paga la cuota."
    )
    casos.liquidar(caso_alimentos, date(2026, 11, 30), parametros=ParametrosManuales())
    return caso_alimentos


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
