"""Conocimiento (corpus, citas, NotebookLM), documentos .docx y verificador."""

import zipfile
from datetime import date
from decimal import Decimal

import pytest

from bastium.conocimiento import cuadernos
from bastium.conocimiento.citas import encontrar
from bastium.conocimiento.corpus import Corpus, fragmentar
from bastium.conocimiento.servicio import ServicioConocimiento
from bastium.documentos.plantillas_base import PLANTILLAS, construir_plantillas
from bastium.documentos.render import renderizar, texto_docx
from bastium.documentos.servicio import ServicioDocumentos
from bastium.motor import ParametrosManuales
from bastium.nucleo.errores import DatoInvalido, ReglaIncumplida
from bastium.verificador.servicio import verificar_texto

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
    c.ingerir(ruta, "CIVIL", "Código Civil (extracto)", "norma", "Código Civil",
              "http://www.secretariasenado.gov.co", verificado=True)
    return c


@pytest.fixture
def caso_completo(casos, caso_alimentos):
    casos.agregar_parte(caso_alimentos, "demandado", "Carlos Andrés Pérez", genero="M",
                        documento_numero="1075222333", direccion="Calle 5 # 10-20, Neiva",
                        correo="carlos@ejemplo.co")
    casos.agregar_parte(caso_alimentos, "alimentario", "Sofía Pérez Gómez", genero="F",
                        fecha_nacimiento="2015-03-12")
    casos.aplicar_datos(caso_alimentos, {
        "ciudad_juzgado": "Neiva", "titulo_ejecutivo": "Acta de conciliación",
        "fecha_titulo": "2024-05-10", "autoridad_titulo": "Comisaría Segunda de Familia de Neiva",
        "cuota_mensual": "300000", "dia_pago": "5", "tipo_reajuste": "Ninguno",
        "cuotas_adeudadas_desde": "2026-06-05"})
    casos.agregar_hecho(caso_alimentos, "El 10 de mayo de 2024 las partes conciliaron una cuota "
                        "de alimentos.", date(2024, 5, 10))
    casos.agregar_hecho(caso_alimentos, "Desde junio de 2026 Carlos Andrés Pérez no paga la "
                        "cuota.")
    casos.liquidar(caso_alimentos, date(2026, 11, 30), parametros=ParametrosManuales())
    return caso_alimentos


def test_fragmentar_por_articulos():
    partes = fragmentar(CODIGO_CIVIL, "norma")
    assert [u for u, _ in partes] == ["ART-1617", "ART-1653"]


def test_buscar_y_estado_de_citas(corpus):
    resultados = corpus.buscar("interés legal mora dinero", "CIVIL")
    assert resultados and resultados[0].ubicacion == "ART-1617"
    estados = {c.clave: corpus.estado_cita(c)[0] for c in encontrar(
        "art. 1617 del Código Civil, art. 9999 del Código Civil y CGP art. 422")}
    assert estados == {"CC/ART-1617": "VERIFICADA", "CC/ART-9999": "ARTICULO_INEXISTENTE",
                       "CGP/ART-422": "NO_ENCONTRADA"}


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
    pregunta = cuadernos.preparar_pregunta(casos.paquete_para_conocimiento(caso_completo),
                                           "¿Procede el embargo del salario?")
    assert "Carlos Andrés Pérez" not in pregunta and "[PERSONA_" in pregunta
    revision = cuadernos.registrar_respuesta(
        corpus, "CIVIL", "¿Interés?", "Según el art. 1617 del Código Civil y la T-999 de 2099.")
    assert {c["estado"] for c in revision["citas"]} == {"VERIFICADA", "NO_ENCONTRADA"}
    assert len(revision["sin_respaldo"]) == 1


def test_plantillas_base_validas_y_reproducibles(tmp_path):
    hechas = construir_plantillas(tmp_path)
    assert len(hechas) == len(PLANTILLAS)
    for ruta in hechas:
        with zipfile.ZipFile(ruta) as zf:
            assert "word/document.xml" in zf.namelist()
    otra = construir_plantillas(tmp_path / "b")
    assert hechas[0].read_bytes() == otra[0].read_bytes()


def test_render_reporta_dato_faltante(tmp_path):
    [ruta] = [p for p in construir_plantillas(tmp_path) if p.stem == "memorial_impulso"]
    with pytest.raises(DatoInvalido, match="Falta un dato"):
        renderizar(ruta, {"caso": {}}, tmp_path / "salida.docx")


def test_demanda_ejecutiva_alimentos_completa_y_verificada(ctx, casos, caso_completo, corpus):
    docs = ServicioDocumentos(ctx, casos, corpus)
    resultado = docs.generar(caso_completo, "demanda_ejecutiva_alimentos")
    texto = texto_docx(resultado["ruta"])
    assert "JUEZ DE FAMILIA DE NEIVA (REPARTO)" in texto
    assert "la señora María Fernanda Gómez Ruiz, mayor de edad, identificada con cédula de " \
           "ciudadanía 52.123.456" in texto
    assert "el señor Carlos Andrés Pérez, identificado con cédula de ciudadanía " \
           "1.075.222.333" in texto
    assert "la niña Sofía Pérez Gómez (11 años)" in texto
    assert "UN MILLÓN OCHOCIENTOS MIL PESOS M/CTE ($1.800.000,00)" in texto  # 6 cuotas
    assert "1. El 10 de mayo de 2024 las partes conciliaron" in texto
    assert "{{" not in texto and "{%" not in texto
    bloqueantes = [h for h in resultado["informe"]["hallazgos"] if h["nivel"] == "bloqueante"]
    assert bloqueantes == []
    assert resultado["estado"] in ("verificado", "con_observaciones")
    assert docs.generar(caso_completo, "demanda_ejecutiva_alimentos")["version"] == 2


def test_documento_con_liquidacion_exige_liquidar(ctx, casos, clientes):
    cliente = clientes.crear("Pedro Gil", "123456", genero="M", autoriza_datos=True)
    caso = casos.abrir_caso(cliente, "CIV_EJECUTIVO_SINGULAR", "Cobro")
    with pytest.raises(ReglaIncumplida, match="liquide"):
        ServicioDocumentos(ctx, casos).generar(caso, "liquidacion_credito")


def test_verificador_detecta_errores_sembrados(corpus):
    contexto = {
        "demandante": {"nombre": "María Gómez", "genero": "F", "documento": "cédula 52.123.456",
                       "tratamiento": "señora"},
        "demandado": {"nombre": "Carlos Pérez", "genero": "M", "documento": "cédula 1.075.222"},
        "alimentarios": [], "abogado": {"documento": ""},
        "caso": {"radicado": "41001311000220250012300"},
        "m": {}, "liquidacion": None,
    }
    texto = ("El señor María Gómez, identificada con C.C. 52.123.456, cobra a Carlos Pérez "
             "identificada con C.C. 99.999.999 la suma de DOS MIL PESOS M/CTE ($3.000,00). "
             "Radicado 41001-31-10-002-2025-00999-00. Hecho del 31 de febrero de 2025. "
             "Según el art. 9999 del Código Civil. Queda {{ pendiente }} y el/la demandante.")
    informe = verificar_texto(texto, contexto, corpus, date(2026, 11, 30))
    controles = {(h.nivel, h.control) for h in informe.hallazgos}
    for esperado in [("bloqueante", "plantilla"), ("bloqueante", "letras"),
                     ("bloqueante", "radicado"), ("bloqueante", "fechas"),
                     ("bloqueante", "concordancia"), ("bloqueante", "citas"),
                     ("advertencia", "cifras"), ("advertencia", "documentos"),
                     ("advertencia", "concordancia")]:
        assert esperado in controles, esperado
    assert informe.estado == "bloqueado"


def test_monto_en_letras_correcto_no_se_marca(corpus):
    contexto = {"m": {}, "liquidacion": None, "caso": {}, "abogado": {},
                "montos_adicionales": {Decimal("1500000")}}
    informe = verificar_texto("UN MILLÓN QUINIENTOS MIL PESOS M/CTE ($1.500.000,00).", contexto,
                              corpus)
    assert informe.estado == "verificado"
