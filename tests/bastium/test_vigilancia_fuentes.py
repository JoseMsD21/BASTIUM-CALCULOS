"""Fuentes de vigilancia: portal (orden e instancias), enlace web condicional, importación
manual y buzón judicial de solo lectura."""

from datetime import date, datetime
from email.message import EmailMessage

import pytest

from tests.bastium.conftest import APODERADO

from bastium.nucleo.errores import DatoInvalido
from bastium.nucleo.reloj import RelojFijo
from bastium.sistema import crear_sistema
from bastium.vigilancia import importador
from bastium.vigilancia.buzon import Buzon, radicados_en
from bastium.vigilancia.enlace_web import (
    ClienteWeb,
    RespuestaWeb,
    analizar_pagina,
    menciona_radicado,
    variantes_radicado,
)
from bastium.vigilancia.rama_judicial import (
    ProcesoPortal,
    interpretar_actuaciones,
    proceso_vigente,
)

RADICADO = "41001311000220250012300"


@pytest.fixture
def sistema(tmp_path):
    s = crear_sistema(tmp_path / "datos", RelojFijo(datetime(2026, 11, 30, 9)), ":memory:")
    s.config.datos["despacho"].update(APODERADO)
    yield s
    s.cerrar()


@pytest.fixture
def caso(sistema):
    cid = sistema.clientes.crear("Ana Gómez", "52111222", genero="F", autoriza_datos=True)
    return sistema.casos.abrir_caso(cid, "FAM_UNION_MARITAL", "Unión marital Ana",
                                    "demandante")


def test_actuaciones_ordenadas_por_consecutivo_y_termino_del_portal():
    datos = {"actuaciones": [
        {"idRegActuacion": 9, "consActuacion": 2, "fechaActuacion": "2026-11-10",
         "actuacion": "Fijación estado", "anotacion": ""},
        {"idRegActuacion": 8, "consActuacion": 1, "fechaActuacion": "2026-11-10",
         "actuacion": "Auto admite", "anotacion": "", "fechaInicial": "2026-11-12",
         "fechaFinal": "2026-12-10"}]}
    acts = interpretar_actuaciones(datos)
    assert [a.actuacion for a in acts] == ["Auto admite", "Fijación estado"]
    assert acts[0].fecha_final == date(2026, 12, 10)


def test_proceso_vigente_sigue_la_instancia_mas_reciente():
    p1 = ProcesoPortal("1", RADICADO, "Juzgado", date(2026, 1, 1), "")
    p2 = ProcesoPortal("2", RADICADO, "Tribunal", date(2026, 10, 1), "")
    assert proceso_vigente([p1, p2], RADICADO).id_proceso == "2"
    assert proceso_vigente([p1], "otro") is None


class WebFalsa:
    def __init__(self):
        self.paginas: dict[str, tuple[int, bytes, dict[str, str]]] = {}
        self.cabeceras_recibidas: list[dict[str, str]] = []

    def __call__(self, url, cabeceras, espera):
        self.cabeceras_recibidas.append(cabeceras)
        estado, contenido, cab = self.paginas[url]
        if cabeceras.get("If-None-Match") and cabeceras["If-None-Match"] == cab.get("etag"):
            return RespuestaWeb(304, cab, b"")
        return RespuestaWeb(estado, cab, contenido)


URL = "https://juzgado.ejemplo.gov.co/estados"


def _pagina(enlaces: list[str]) -> bytes:
    filas = "".join(f'<li><a href="{e}">Estado {i}</a></li>' for i, e in enumerate(enlaces))
    return (f"<html><script>var x=1;</script><body><h1>Estados</h1><ul>{filas}</ul>"
            f"</body></html>").encode()


def test_enlace_web_condicional_y_radicado_en_estados(sistema, caso):
    sistema.casos.vincular_radicado(caso, RADICADO)
    sistema.ctx.conexion.execute("UPDATE vigilancias SET activa = 0 WHERE fuente = "
                                 "'rama_judicial'")
    sistema.casos.vincular_enlace(caso, URL)
    web = WebFalsa()
    web.paginas[URL] = (200, _pagina(["/e1.txt"]), {"etag": '"v1"'})
    sistema.vigilancia.web = ClienteWeb(web)
    assert sistema.vigilancia.revisar_todo()["novedades"] == 0  # primera vez: línea base
    assert sistema.vigilancia.revisar_todo()["novedades"] == 0  # 304: nada se descarga
    assert web.cabeceras_recibidas[-1]["If-None-Match"] == '"v1"'
    otro = b"Estado 121. Proceso 2025-00999 de Pedro contra Juan."
    propio = (b"Estado 122. Rad. 41001-31-10-002-2025-00123-00 Ana Gomez: auto admite "
              b"la demanda y corre traslado por 20 dias.")
    web.paginas[URL] = (200, _pagina(["/e2.pdf", "/e3.pdf"]), {"etag": '"v2"'})
    web.paginas["https://juzgado.ejemplo.gov.co/e2.pdf"] = (200, otro, {})
    web.paginas["https://juzgado.ejemplo.gov.co/e3.pdf"] = (200, propio, {})
    sistema.vigilancia.web = ClienteWeb(web)

    import bastium.vigilancia.servicio as modulo
    original = modulo.extraer_texto
    modulo.extraer_texto = lambda ruta: ruta.read_bytes().decode()
    try:
        resumen = sistema.vigilancia.revisar_todo()
    finally:
        modulo.extraer_texto = original
    assert resumen["novedades"] == 1  # solo el estado que menciona el radicado del caso
    act = sistema.ctx.conexion.execute(
        "SELECT origen, estado, anotacion FROM actuaciones WHERE caso_id = ?",
        (caso,)).fetchone()
    assert act["origen"] == "enlace_web" and act["estado"] == "propuesta"
    assert "2025-00123" in act["anotacion"]


def test_analizar_pagina_ignora_scripts_y_resuelve_enlaces():
    a = analizar_pagina(_pagina(["doc.pdf", "https://otro.co/x.docx", "http://inseguro/x.pdf"]),
                        "https://j.gov.co/estados/")
    assert set(a.documentos) == {"https://j.gov.co/estados/doc.pdf", "https://otro.co/x.docx"}
    b = analizar_pagina(b"<html><script>cambia()</script><p>Estados</p></html>", URL)
    c = analizar_pagina(b"<html><script>otra()</script><p>Estados</p></html>", URL)
    assert b.huella == c.huella


def test_variantes_y_mencion_de_radicado():
    assert "2025-00123" in variantes_radicado(RADICADO)
    assert menciona_radicado("RADICADO 41001311000220250012300 auto", RADICADO)
    assert menciona_radicado("nada que ver 2024-00001", RADICADO) is None


def test_web_rechaza_http_y_errores():
    web = WebFalsa()
    web.paginas[URL] = (500, b"", {})
    with pytest.raises(DatoInvalido, match="https"):
        ClienteWeb(web).obtener("http://inseguro.co")
    with pytest.raises(DatoInvalido, match="500"):
        ClienteWeb(web).obtener(URL)


def test_importador_json_csv_y_texto_pegado(sistema, caso):
    como_json = ('{"actuaciones": [{"idRegActuacion": 5, "fechaActuacion": "2026-11-25",'
                 ' "actuacion": "Auto admite demanda", "anotacion": "Traslado 20 días"}]}')
    como_csv = ("Fecha de Actuación;Actuación;Anotación;Fecha inicia Término\n"
                "2026-11-26;Fijación estado;Estado 130;2026-11-27\n")
    pegado = "27/11/2026\t27/11/2026\tRequerimiento\tAportar registro civil en 5 días\n"
    assert importador.interpretar(como_json)[0].actuacion == "Auto admite demanda"
    assert importador.interpretar(como_csv)[0].fecha_inicial == date(2026, 11, 27)
    assert importador.interpretar(pegado)[0].actuacion == "Requerimiento"
    with pytest.raises(DatoInvalido):
        importador.interpretar("texto sin fechas")
    r = sistema.vigilancia.importar(caso, como_json)
    assert r == {"leidas": 1, "nuevas": 1, "repetidas": 0}
    assert sistema.vigilancia.importar(caso, como_json)["repetidas"] == 1
    terminos = sistema.casos.terminos(caso)
    assert all("provisional" in t["descripcion"] for t in terminos)


class ImapFalso:
    """Servidor IMAP mínimo: registra que la carpeta se abre en solo lectura."""

    def __init__(self, correos: dict[int, bytes]):
        self.correos = correos
        self.solo_lectura = None
        self.comandos: list[tuple] = []

    def __call__(self, servidor, puerto):
        return self

    def login(self, usuario, clave):
        return "OK", [b""]

    def select(self, carpeta, readonly=False):
        self.solo_lectura = readonly
        return "OK", [b"3"]

    def response(self, codigo):
        return codigo, [b"777"]

    def uid(self, comando, *args):
        self.comandos.append((comando, *args))
        if comando == "SEARCH":
            return "OK", [" ".join(str(u) for u in self.correos).encode()]
        uid = int(args[0])
        return "OK", [(b"1 (BODY[] {10}", self.correos[uid]), b")"]

    def logout(self):
        return "BYE", [b""]


def _correo(asunto: str, cuerpo: str) -> bytes:
    m = EmailMessage()
    m["From"] = "j02fcneiva@cendoj.ramajudicial.gov.co"
    m["To"] = "litigio@bastium.co"
    m["Subject"] = asunto
    m["Date"] = "Fri, 27 Nov 2026 10:00:00 -0500"
    m.set_content(cuerpo)
    return bytes(m)


def test_buzon_solo_lectura_une_por_radicado_y_no_repite(sistema, caso):
    sistema.casos.vincular_radicado(caso, RADICADO)
    imap = ImapFalso({
        10: _correo("Notificación auto 41001-31-10-002-2025-00123-00",
                    "Se notifica el auto que admite la demanda."),
        11: _correo("Boletín general", "Sin radicados de este despacho."),
    })
    sistema.config.datos["buzon"] = {"servidor": "imap.ejemplo.co", "usuario": "litigio"}
    sistema.vigilancia.buzon = Buzon("imap.ejemplo.co", "litigio", clave="x", fabrica=imap)
    assert sistema.vigilancia.revisar_buzon() == 1
    assert imap.solo_lectura is True
    assert all("PEEK" in str(c) for c in imap.comandos if c[0] == "FETCH")
    act = sistema.ctx.conexion.execute("SELECT origen, fecha FROM actuaciones").fetchone()
    assert act["origen"] == "correo" and act["fecha"] == "2026-11-27"
    codigo = sistema.casos.obtener(caso)["caso"]["codigo"]
    assert list((sistema.config.carpeta_casos / codigo / "correo").glob("*.eml"))
    # Segunda lectura: pide solo UIDs posteriores al último leído.
    imap.comandos.clear()
    sistema.vigilancia.revisar_buzon()
    assert imap.comandos[0] == ("SEARCH", None, "UID", "12:*")


def test_buzon_sin_clave_explica(monkeypatch):
    monkeypatch.delenv("BASTIUM_BUZON_CLAVE", raising=False)
    with pytest.raises(DatoInvalido, match="BASTIUM_BUZON_CLAVE"):
        Buzon("imap.x.co", "u").leer({}, date(2026, 11, 1), date(2026, 11, 30))
    assert radicados_en("rad 41001311000220250012300 y 41001-31-10-002-2025-00123-00") == (
        RADICADO,)
