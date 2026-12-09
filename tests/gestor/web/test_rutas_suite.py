"""Pantallas de la suite conectada: formatos, anexos, abonos, diagnóstico, preguntas,
borrador blindado, blindaje, versión final, calidad, usuarios y trazabilidad."""

import asyncio
import re
import uuid
from pathlib import Path

import pytest

pytest.importorskip("starlette")
pytest.importorskip("multipart")

from app.gestor.documentos.ooxml import Documento, parrafo  # noqa: E402
from app.gestor.web.seguridad import COOKIE  # noqa: E402
from tests.gestor.ayudas import ClienteASGI  # noqa: E402


def multipart(
    cliente: ClienteASGI, ruta: str, campos: dict[str, str], archivos: dict[str, tuple[str, bytes]]
):
    """POST multipart/form-data por ASGI (sin red)."""
    frontera = uuid.uuid4().hex
    partes = []
    for nombre, valor in {"csrf": cliente.llave.ficha_csrf(), **campos}.items():
        partes.append(
            f'--{frontera}\r\nContent-Disposition: form-data; name="{nombre}"'
            f"\r\n\r\n{valor}\r\n".encode()
        )
    for nombre, (archivo, contenido) in archivos.items():
        partes.append(
            f'--{frontera}\r\nContent-Disposition: form-data; name="{nombre}"; '
            f'filename="{archivo}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
            + contenido
            + b"\r\n"
        )
    cuerpo = b"".join(partes) + f"--{frontera}--\r\n".encode()
    cabeceras = [
        (b"host", b"127.0.0.1:8765"),
        (b"content-type", f"multipart/form-data; boundary={frontera}".encode()),
        (b"cookie", f"{COOKIE}={cliente.llave.valor}".encode()),
    ]
    alcance = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": ruta,
        "raw_path": ruta.encode(),
        "query_string": b"",
        "headers": cabeceras,
        "client": ("127.0.0.1", 5000),
        "server": ("127.0.0.1", 8765),
        "root_path": "",
    }
    enviados = [{"type": "http.request", "body": cuerpo, "more_body": False}]
    salida = {"estado": None, "cabeceras": {}}

    async def ejecutar():
        terminado = asyncio.Event()

        async def recibir():
            if enviados:
                return enviados.pop(0)
            await terminado.wait()
            return {"type": "http.disconnect"}

        async def enviar(mensaje):
            if mensaje["type"] == "http.response.start":
                salida["estado"] = mensaje["status"]
                salida["cabeceras"] = {k.decode(): v.decode() for k, v in mensaje["headers"]}
            elif not mensaje.get("more_body"):
                terminado.set()

        await cliente.app(alcance, recibir, enviar)

    asyncio.run(ejecutar())
    return salida


def _caso_listo(sistema):
    cliente = sistema.clientes.crear("María Gómez", "52123456", genero="F", autoriza_datos=True)
    caso = sistema.casos.abrir_caso(cliente, "FAM_EJECUTIVO_ALIMENTOS", "Alimentos Sofía")
    sistema.casos.agregar_parte(
        caso,
        "demandado",
        "Carlos Pérez",
        genero="M",
        documento_numero="1075222333",
        direccion="Calle 5, Neiva",
    )
    sistema.casos.agregar_parte(
        caso, "alimentario", "Sofía Pérez", genero="F", fecha_nacimiento="2015-03-12"
    )
    sistema.casos.aplicar_datos(
        caso,
        {
            "ciudad_juzgado": "Neiva",
            "titulo_ejecutivo": "Acta de conciliación",
            "fecha_titulo": "2024-05-10",
            "autoridad_titulo": "Comisaría Segunda",
            "cuota_mensual": "300000",
            "dia_pago": "5",
            "tipo_reajuste": "Ninguno",
            "cuotas_adeudadas_desde": "2026-06-05",
        },
    )
    sistema.casos.agregar_hecho(caso, "El demandado no paga desde junio de 2026.")
    return caso


def test_pantallas_nuevas_responden(web):
    cliente, sistema = web
    caso = _caso_listo(sistema)
    for ruta in (
        "/plantillas",
        "/plantillas/demanda_ejecutiva_alimentos",
        "/calidad",
        "/calidad?dias=7",
        "/ajustes",
        f"/casos/{caso}",
        f"/casos/{caso}/linea",
    ):
        r = cliente.pedir("GET", ruta)
        assert r["estado"] == 200, ruta
        assert 'style="' not in r["texto"], ruta
    assert "Siguiente paso" in cliente.pedir("GET", f"/casos/{caso}")["texto"]
    for ruta in ("/calidad/informe.md", "/calidad/eventos.csv", "/plantillas/guia"):
        assert cliente.pedir("GET", ruta)["estado"] == 200, ruta


def test_subir_formato_aprobar_y_borrador_blindado(web, tmp_path):
    cliente, sistema = web
    caso = _caso_listo(sistema)
    archivo = (
        Documento(pie="F")
        .agregar(
            parrafo("JUEZ DE FAMILIA DE {{ caso.ciudad_juzgado|upper }}"),
            parrafo("{{ cliente.nombre }} contra {{ contraparte.nombre }} · {{ variable_rara }}"),
        )
        .guardar(tmp_path / "f.docx")
    )
    r = multipart(
        cliente,
        "/plantillas/accion/subir",
        {"clave": "demanda_web", "titulo": "Demanda web", "tipo": "demanda", "area": "FAMILIA"},
        {"archivo": ("f.docx", archivo.read_bytes())},
    )
    assert r["estado"] == 303 and "/plantillas/demanda_web" in r["cabeceras"]["location"]
    detalle = cliente.pedir("GET", "/plantillas/demanda_web")["texto"]
    assert "variable_rara" in detalle and "Aprobar para casos reales" not in detalle
    bueno = (
        Documento(pie="F")
        .agregar(
            parrafo("JUEZ DE FAMILIA DE {{ caso.ciudad_juzgado|upper }}"),
            parrafo("{{ cliente.nombre }} contra {{ contraparte.nombre }}"),
        )
        .guardar(tmp_path / "g.docx")
    )
    multipart(
        cliente,
        "/plantillas/accion/subir",
        {"clave": "demanda_web", "titulo": "Demanda web", "tipo": "demanda", "area": "FAMILIA"},
        {"archivo": ("g.docx", bueno.read_bytes())},
    )
    assert "Aprobar para casos reales" in cliente.pedir("GET", "/plantillas/demanda_web")["texto"]
    cliente.pedir("POST", "/plantillas/accion/aprobar", {"clave": "demanda_web"})
    assert sistema.documentos.registro.obtener("demanda_web").revisada
    r = cliente.pedir("POST", f"/casos/{caso}/suite/borrador", {"plantilla": "demanda_web"})
    assert r["estado"] == 303 and "/blindaje" in r["cabeceras"]["location"]
    blindaje = cliente.pedir("GET", r["cabeceras"]["location"].split("?")[0])["texto"]
    assert "Cómo atacaría la contraparte" in blindaje and "título ejecutivo" in blindaje
    assert sistema.ctx.conexion.execute("SELECT COUNT(*) FROM envios_abogado").fetchone()[0] == 1
    documento_id = int(
        re.search(r"/documentos/(\d+)/blindaje", r["cabeceras"]["location"]).group(1)
    )
    final = sistema.documentos.informe(documento_id)["ruta"]
    r = multipart(
        cliente,
        f"/documentos/{documento_id}/final",
        {},
        {"archivo": ("final.docx", Path(final).read_bytes())},
    )
    assert r["estado"] == 303 and "Versi" in r["cabeceras"]["location"]


def test_anexo_abono_y_calculo_automatico_desde_la_web(web):
    cliente, sistema = web
    caso = _caso_listo(sistema)
    r = multipart(
        cliente,
        f"/casos/{caso}/suite/anexo",
        {"titulo": "Recibo"},
        {"archivo": ("recibo.txt", "Recibo de consignación por $50.000 del 01/10/2026".encode())},
    )
    assert r["estado"] == 303 and "50000" in r["cabeceras"]["location"]
    anexo = sistema.anexos.listar(caso)[0]
    assert cliente.pedir("GET", f"/anexos/{anexo['id']}")["estado"] == 200
    cliente.pedir(
        "POST",
        f"/casos/{caso}/suite/abono",
        {
            "fecha": "2026-10-01",
            "monto": "50.000",
            "referencia": "Consignación",
            "anexo_id": str(anexo["id"]),
        },
    )
    liq = sistema.casos.ultima_liquidacion(caso)  # el POST entregó los eventos: ya liquidó
    assert liq is not None and any(f["abono"] != "0.00" for f in liq["resultado"]["filas"])
    aviso = sistema.ctx.conexion.execute(
        "SELECT nivel FROM notificaciones WHERE titulo LIKE 'Liquidación actualizada%'"
    ).fetchone()
    assert aviso is not None and aviso[0] == "informativa"  # antes se perdía: nivel «info»


def test_preguntas_importar_actuaciones_usuarios_y_calidad(web):
    cliente, sistema = web
    caso = _caso_listo(sistema)
    cliente.pedir("POST", f"/casos/{caso}/suite/preguntas", {"tipo": "demanda"})
    assert sistema.preguntas.listar(caso)
    pregunta = sistema.preguntas.listar(caso)[0]
    cliente.pedir(
        "POST",
        f"/casos/{caso}/suite/pregunta_responder",
        {"pregunta_id": str(pregunta["id"]), "respuesta": "Juez de familia."},
    )
    assert sistema.preguntas.listar(caso)[0]["estado"] == "verificada"
    r = multipart(
        cliente,
        f"/casos/{caso}/suite/importar",
        {"texto": "25/11/2026\tAuto admite demanda\tTraslado por 10 días"},
        {},
    )
    assert (
        "Importadas 1" in r["cabeceras"]["location"].replace("+", " ")
        or "Importadas%201" in r["cabeceras"]["location"]
    )
    cliente.pedir(
        "POST", "/usuarios/crear", {"nombre": "Laura", "correo": "laura@d.co", "rol": "abogado"}
    )
    laura = next(u for u in sistema.usuarios.listar() if u["nombre"] == "Laura")
    cliente.pedir("POST", f"/casos/{caso}/suite/responsable", {"usuario_id": str(laura["id"])})
    assert sistema.envio.destinatario(caso)[1] == "laura@d.co"
    cliente_id = sistema.casos.obtener(caso)["cliente"]["id"]
    cliente.pedir(
        "POST",
        f"/clientes/{cliente_id}",
        {
            "canal": "telefono",
            "resumen": "Llamó molesta",
            "sentido": "entrante",
            "calificacion": "1",
            "falla": "No le devolvimos la llamada",
        },
    )
    evento = sistema.calidad.eventos()[0]
    assert evento["tipo"] == "atencion_cliente"
    assert "Trazabilidad" in cliente.pedir("GET", f"/clientes/{cliente_id}")["texto"]
    cliente.pedir(
        "POST",
        "/calidad/gestionar",
        {
            "evento_id": str(evento["id"]),
            "causa_raiz": "Sin turno de devolución",
            "accion_mejora": "Turno diario de llamadas",
            "cerrar": "si",
        },
    )
    assert sistema.calidad.eventos(estado="cerrado")[0]["id"] == evento["id"]


def test_aplicativo_solo_y_fuentes_locales(tmp_path):
    from datetime import datetime

    from app.gestor.nucleo.reloj import RelojFijo
    from app.gestor.sistema import crear_sistema
    from app.gestor.web.app import crear_app
    from app.gestor.web.seguridad import Llave

    sistema = crear_sistema(
        tmp_path / "d", RelojFijo(datetime(2026, 11, 30, 9)), ":memory:", solo="conocimiento"
    )
    try:
        assert sistema.documentos is None and sistema.vigilancia is None
        assert sistema.corpus is not None
        llave = Llave("x")
        cliente = ClienteASGI(crear_app(sistema, llave), llave)
        texto = cliente.pedir("GET", "/conocimiento")["texto"]
        assert 'href="/casos/nuevo"' not in texto and 'href="/conocimiento"' in texto
        fuente = cliente.pedir("GET", "/estaticos/fuentes/AncizarSans-Regular.ttf")
        assert fuente["estado"] == 200
    finally:
        sistema.cerrar()
