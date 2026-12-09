"""Seguridad de la interfaz local (ADR-010).

- Solo escucha en 127.0.0.1 y rechaza cabeceras `Host` ajenas (evita ataques de reenlace DNS).
- Llave de sesión nueva en cada arranque: el lanzador abre el navegador con `?llave=…`, que
  se cambia por una cookie `HttpOnly; SameSite=Strict`. Sin la cookie, nada responde.
- Ficha anti-falsificación (CSRF) en todo formulario POST.
- Política de contenido: solo recursos propios; un único script propio (formato de cifras).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

COOKIE = "bastium_sesion"
HOSTS_PERMITIDOS = {"127.0.0.1", "localhost"}
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)
RUTAS_LIBRES = ("/salud", "/estaticos/")


class Llave:
    def __init__(self, valor: str | None = None) -> None:
        self.valor = valor or secrets.token_urlsafe(32)

    def ficha_csrf(self) -> str:
        return hmac.new(self.valor.encode(), b"csrf", hashlib.sha256).hexdigest()

    def valida(self, candidata: str | None) -> bool:
        return bool(candidata) and hmac.compare_digest(candidata, self.valor)


PAGINA_SIN_SESION = """<!doctype html><html lang="es"><meta charset="utf-8">
<title>Bastium</title><link rel="stylesheet" href="/estaticos/bastium.css">
<main class="vacio"><h1>Abra Bastium desde su acceso directo</h1>
<p>Por seguridad, esta ventana solo funciona cuando se abre con el ícono de Bastium.</p></main>
</html>"""


class SeguridadLocal:
    """Middleware ASGI puro: guarda el cuerpo del POST para validar la ficha CSRF y lo
    reenvía intacto a la ruta (un middleware de alto nivel lo consumiría)."""

    def __init__(self, app: ASGIApp, llave: Llave) -> None:
        self.app = app
        self.llave = llave

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        host = (request.headers.get("host") or "").split(":")[0]
        if host not in HOSTS_PERMITIDOS:
            await Response("Origen no permitido", status_code=400)(scope, receive, send)
            return
        ruta = request.url.path
        if not ruta.startswith(RUTAS_LIBRES):
            if self.llave.valida(request.query_params.get("llave")):
                destino = RedirectResponse(ruta, status_code=303)
                destino.set_cookie(COOKIE, self.llave.valor, httponly=True, samesite="strict")
                await destino(scope, receive, send)
                return
            if not self.llave.valida(request.cookies.get(COOKIE)):
                await HTMLResponse(PAGINA_SIN_SESION, status_code=403)(scope, receive, send)
                return
            if request.method == "POST":
                cuerpo = b""
                while True:
                    mensaje = await receive()
                    cuerpo += mensaje.get("body", b"")
                    if not mensaje.get("more_body"):
                        break
                original = receive
                receive = _reproducir(cuerpo, original)
                formulario = await Request(scope, _reproducir(cuerpo, original)).form()
                ficha = str(formulario.get("csrf", ""))
                await formulario.close()
                if not hmac.compare_digest(ficha, self.llave.ficha_csrf()):
                    respuesta = Response(
                        "Formulario vencido. Recargue la página.", status_code=403
                    )
                    await respuesta(scope, receive, send)
                    return

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                cabeceras = MutableHeaders(scope=mensaje)
                cabeceras["Content-Security-Policy"] = CSP
                cabeceras["X-Content-Type-Options"] = "nosniff"
                cabeceras["Referrer-Policy"] = "no-referrer"
                cabeceras["Cache-Control"] = "no-store"
            await send(mensaje)

        await self.app(scope, receive, enviar)


def _reproducir(cuerpo: bytes, original: Receive) -> Receive:
    """Entrega el cuerpo guardado; después delega en el canal real, que solo informa la
    desconexión cuando el navegador de verdad se va (si no, una respuesta en curso se
    cancelaría antes de tiempo)."""
    entregado = False

    async def recibir() -> Message:
        nonlocal entregado
        if entregado:
            return await original()
        entregado = True
        return {"type": "http.request", "body": cuerpo, "more_body": False}

    return recibir
