"""Inicio de sesión por usuario en la interfaz local (Sprint 131, bloque P-b).

La llave de arranque (`seguridad.py`) prueba que la ventana la abrió el acceso directo de
Bastium en este equipo. Esta capa, debajo de ella, dice QUIÉN está trabajando:

- Mientras el acceso con contraseña no esté activo (`usuarios.acceso_activo()`), todo sigue
  como antes: trabaja el administrador principal.
- Con el acceso activo, cada petición necesita una sesión de usuario (cookie `HttpOnly;
  SameSite=Strict` con una ficha al azar). Sin sesión, se va a `/ingresar`.
- La sesión vence tras 8 horas sin uso, al salir, al cerrar Bastium (vive en memoria) o si el
  usuario queda inactivo. Con contraseña temporal solo puede cambiarla o salir.
- Mientras atiende la petición, `ctx.usuario_id` es el usuario conectado: la bitácora y todo
  lo que se audita queda a su nombre. Corre dentro de `UnaPeticionALaVez`, así que nunca hay
  dos usuarios a la vez sobre el mismo contexto.
"""

from __future__ import annotations

import secrets
import threading
from datetime import datetime, timedelta
from typing import Any

from starlette.requests import Request
from starlette.responses import RedirectResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.gestor.nucleo.errores import NoEncontrado
from app.gestor.nucleo.reloj import Reloj

COOKIE_USUARIO = "bastium_usuario"
HORAS_SIN_USO = 8
RUTAS_LIBRES = ("/salud", "/estaticos/")
INGRESAR = "/ingresar"
MI_CLAVE = "/mi-clave"
SALIR = "/salir"
USUARIO_SIN_ACCESO = 1  # el administrador principal, mientras no haya contraseñas


class Sesiones:
    """Sesiones en memoria: se pierden al cerrar Bastium (hay que volver a entrar)."""

    def __init__(self, reloj: Reloj, horas_sin_uso: int = HORAS_SIN_USO) -> None:
        self.reloj = reloj
        self.limite = timedelta(hours=horas_sin_uso)
        self._datos: dict[str, tuple[int, datetime]] = {}
        self._cerrojo = threading.Lock()

    def abrir(self, usuario_id: int) -> str:
        ficha = secrets.token_urlsafe(32)
        with self._cerrojo:
            self._datos[ficha] = (usuario_id, self.reloj.ahora())
        return ficha

    def vigente(self, ficha: str | None) -> int | None:
        """El usuario de la sesión, o None si no existe o venció. Renueva el último uso."""
        if not ficha:
            return None
        ahora = self.reloj.ahora()
        with self._cerrojo:
            dato = self._datos.get(ficha)
            if dato is None:
                return None
            usuario_id, ultimo = dato
            if ahora - ultimo > self.limite:
                del self._datos[ficha]
                return None
            self._datos[ficha] = (usuario_id, ahora)
            return usuario_id

    def cerrar(self, ficha: str | None) -> None:
        with self._cerrojo:
            self._datos.pop(ficha or "", None)

    def cerrar_usuario(self, usuario_id: int) -> None:
        with self._cerrojo:
            for ficha in [f for f, (u, _) in self._datos.items() if u == usuario_id]:
                del self._datos[ficha]


class AccesoUsuarios:
    def __init__(self, app: ASGIApp, sistema: Any, sesiones: Sesiones) -> None:
        self.app = app
        self.sistema = sistema
        self.sesiones = sesiones

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"].startswith(RUTAS_LIBRES):
            await self.app(scope, receive, send)
            return
        ctx = self.sistema.ctx
        ruta = scope["path"]
        estado = scope.setdefault("state", {})
        estado["usuario"] = None
        ctx.usuario_id = USUARIO_SIN_ACCESO
        usuarios = self.sistema.usuarios
        if not usuarios.acceso_activo():
            if ruta == INGRESAR:
                await RedirectResponse("/", status_code=303)(scope, receive, send)
                return
            await self.app(scope, receive, send)
            return

        ficha = Request(scope).cookies.get(COOKIE_USUARIO)
        usuario_id = self.sesiones.vigente(ficha)
        usuario = None
        if usuario_id is not None:
            try:
                usuario = usuarios.obtener(usuario_id)
            except NoEncontrado:
                usuario = None
            if usuario is None or not usuario["activo"] or not usuario["tiene_clave"]:
                self.sesiones.cerrar(ficha)
                usuario = None
        if ruta == INGRESAR:
            if usuario is not None:
                await RedirectResponse("/", status_code=303)(scope, receive, send)
                return
            await self.app(scope, receive, send)
            return
        if usuario is None:
            await RedirectResponse(INGRESAR, status_code=303)(scope, receive, send)
            return
        if usuario["clave_temporal"] and ruta not in (MI_CLAVE, SALIR):
            await RedirectResponse(MI_CLAVE, status_code=303)(scope, receive, send)
            return
        estado["usuario"] = usuario
        ctx.usuario_id = usuario["id"]
        try:
            await self.app(scope, receive, send)
        finally:
            ctx.usuario_id = USUARIO_SIN_ACCESO
