"""Ayudantes compartidos por las pruebas del gestor."""

import asyncio
import urllib.parse

from app.gestor.agentes.base import Respuesta
from app.gestor.agentes.enrutador import Enrutador, parsear_cadena

APODERADO = {
    "abogado": "Sebastián Prueba",
    "abogado_documento": "1.075.000.111",
    "tarjeta_profesional": "123.456",
    "correo": "litigio@bastium.co",
    "abogado_genero": "M",
}

CODIGO_CIVIL = """ARTÍCULO 1617. INDEMNIZACIÓN POR MORA EN OBLIGACIONES DE DINERO. Si la
obligación es de pagar una cantidad de dinero, la indemnización de perjuicios por la mora
está sujeta a las reglas siguientes: el interés legal se fija en seis por ciento anual.
ARTÍCULO 1653. IMPUTACIÓN DEL PAGO A INTERESES. Si se deben capital e intereses, el pago se
imputará primeramente a los intereses, salvo que el acreedor consienta expresamente.
"""


class ProveedorFalso:
    def __init__(self, nombre, respuestas, es_local=False):
        self.nombre, self.es_local = nombre, es_local
        self.respuestas, self.recibidos = list(respuestas), []

    def generar(self, modelo, solicitud):
        self.recibidos.append(solicitud)
        r = self.respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return Respuesta(r, self.nombre, modelo, 100, 50)


def enrutador(ctx, proveedores, cadena=("falso:m1",), presupuesto=10_000):
    cadenas = {k: parsear_cadena(list(cadena)) for k in ("bajo", "medio", "alto", "verificador")}
    return Enrutador(
        ctx, {p.nombre: p for p in proveedores}, cadenas, presupuesto_diario=presupuesto
    )


class ClienteASGI:
    """Cliente ASGI mínimo para probar la interfaz web sin red ni httpx."""

    def __init__(self, app, llave):
        from app.gestor.web.seguridad import COOKIE

        self.app, self.llave = app, llave
        self.cookies = {COOKIE: llave.valor}

    def pedir(self, metodo, ruta, datos=None, host="127.0.0.1:8765", cookies=True):
        ruta, _, consulta = ruta.partition("?")
        cuerpo = b""
        cabeceras = [(b"host", host.encode())]
        if datos is not None:
            datos = {"csrf": self.llave.ficha_csrf(), **datos}
            cuerpo = urllib.parse.urlencode(datos).encode()
            cabeceras.append((b"content-type", b"application/x-www-form-urlencoded"))
        if cookies:
            cabeceras.append(
                (b"cookie", "; ".join(f"{k}={v}" for k, v in self.cookies.items()).encode())
            )
        alcance = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": metodo,
            "scheme": "http",
            "path": ruta,
            "raw_path": ruta.encode(),
            "query_string": consulta.encode(),
            "headers": cabeceras,
            "client": ("127.0.0.1", 5000),
            "server": ("127.0.0.1", 8765),
            "root_path": "",
        }
        enviados = [{"type": "http.request", "body": cuerpo, "more_body": False}]
        salida = {"estado": None, "cabeceras": {}, "cuerpo": b""}

        async def ejecutar():
            terminado = asyncio.Event()

            async def recibir():
                if enviados:
                    return enviados.pop(0)
                await terminado.wait()  # como un navegador: no se va antes de la respuesta
                return {"type": "http.disconnect"}

            async def enviar(mensaje):
                if mensaje["type"] == "http.response.start":
                    salida["estado"] = mensaje["status"]
                    salida["cabeceras"] = {k.decode(): v.decode() for k, v in mensaje["headers"]}
                elif mensaje["type"] == "http.response.body":
                    salida["cuerpo"] += mensaje.get("body", b"")
                    if not mensaje.get("more_body"):
                        terminado.set()

            await self.app(alcance, recibir, enviar)

        asyncio.run(ejecutar())
        salida["texto"] = salida["cuerpo"].decode("utf-8", "replace")
        return salida
