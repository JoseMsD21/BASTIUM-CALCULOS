"""Usuarios del despacho, sus contraseñas y la asignación del abogado responsable de cada caso.

El responsable recibe los avisos y los borradores del caso en su correo.

Contraseñas (Sprint 131, bloque P-b): mientras ningún usuario tenga contraseña, Bastium funciona
como antes (un solo usuario, el administrador principal). Cuando el administrador pone la suya,
el acceso queda ACTIVO: desde ese momento cada persona entra con su usuario y contraseña, y la
bitácora registra a su nombre lo que hace. Solo se guarda una huella scrypt
(`plataforma.contrasenas`). Tras 5 intentos fallidos el usuario queda bloqueado 15 minutos.
Con el acceso activo, solo un administrador crea o edita usuarios y entrega contraseñas
temporales; el resto de permisos por rol espera la respuesta del despacho.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timedelta
from typing import Any

from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado, ReglaIncumplida
from app.gestor.plataforma import bitacora, contrasenas
from app.gestor.plataforma.bd import transaccion
from app.gestor.plataforma.contexto import Contexto

ROLES = ("administrador", "abogado", "auxiliar", "consulta")
MAX_INTENTOS = 5
MINUTOS_BLOQUEO = 15
_PRIVADOS = ("clave_hash",)
INGRESO_INCORRECTO = "Usuario o contraseña incorrectos."
_CORREO = re.compile(r"^[\w.+-]+@[\w-]+(?:\.[\w-]+)+$")


class ServicioUsuarios:
    def __init__(self, ctx: Contexto) -> None:
        self.ctx = ctx

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    @staticmethod
    def _correo(correo: str | None) -> str | None:
        correo = (correo or "").strip().lower() or None
        if correo and not _CORREO.match(correo):
            raise DatoInvalido("El correo no es válido.")
        return correo

    def crear(self, nombre: str, rol: str = "abogado", correo: str | None = None) -> int:
        self._exigir_administrador()
        if not nombre.strip():
            raise DatoInvalido("El usuario necesita un nombre.")
        if rol not in ROLES:
            raise DatoInvalido(f"Rol: {', '.join(ROLES)}.")
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "INSERT INTO usuarios (despacho_id, nombre, correo, rol) VALUES (?,?,?,?)",
                (self.ctx.despacho_id, nombre.strip(), self._correo(correo), rol),
            )
            self.ctx.auditar("USUARIO", "usuario", cursor.lastrowid, {"rol": rol})
        return int(cursor.lastrowid)

    def actualizar(
        self,
        usuario_id: int,
        *,
        nombre: str | None = None,
        correo: str | None = None,
        rol: str | None = None,
        activo: bool | None = None,
    ) -> None:
        self._exigir_administrador()
        self.obtener(usuario_id)
        cambios: dict[str, Any] = {}
        if nombre is not None:
            if not nombre.strip():
                raise DatoInvalido("El nombre no puede quedar vacío.")
            cambios["nombre"] = nombre.strip()
        if correo is not None:
            cambios["correo"] = self._correo(correo)
        if rol is not None:
            if rol not in ROLES:
                raise DatoInvalido(f"Rol: {', '.join(ROLES)}.")
            if usuario_id == 1 and rol != "administrador":
                raise DatoInvalido("El administrador principal no puede cambiar de rol.")
            cambios["rol"] = rol
        if activo is not None:
            if not activo and usuario_id == 1:
                raise DatoInvalido("El administrador principal no se puede desactivar.")
            cambios["activo"] = int(activo)
        if not cambios:
            return
        with transaccion(self._bd):
            asignaciones = ", ".join(f"{k} = ?" for k in cambios)
            self._bd.execute(
                f"UPDATE usuarios SET {asignaciones} WHERE id = ?", (*cambios.values(), usuario_id)
            )
            self.ctx.auditar("USUARIO_EDITAR", "usuario", usuario_id, {"campos": sorted(cambios)})

    def obtener(self, usuario_id: int) -> dict[str, Any]:
        fila = self._bd.execute(
            "SELECT * FROM usuarios WHERE id = ? AND despacho_id = ?",
            (usuario_id, self.ctx.despacho_id),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("El usuario no existe.")
        return _publico(fila)

    def listar(self, solo_activos: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM usuarios WHERE despacho_id = ?"
        if solo_activos:
            sql += " AND activo = 1"
        return [
            _publico(f)
            for f in self._bd.execute(sql + " ORDER BY nombre", (self.ctx.despacho_id,))
        ]

    def asignar_responsable(self, caso_id: int, usuario_id: int) -> None:
        usuario = self.obtener(usuario_id)
        if not usuario["activo"] or usuario["rol"] == "consulta":
            raise DatoInvalido("El responsable debe ser un usuario activo que pueda litigar.")
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "UPDATE casos SET responsable_id = ?, actualizado_en = ? WHERE id = ? AND"
                " despacho_id = ?",
                (usuario_id, self.ctx.ahora_iso(), caso_id, self.ctx.despacho_id),
            )
            if cursor.rowcount != 1:
                raise NoEncontrado("El caso no existe.")
            self.ctx.auditar("RESPONSABLE", "caso", caso_id, {"usuario": usuario_id})

    # ── Contraseñas e ingreso ─────────────────────────────────────────────────────────────
    def acceso_activo(self) -> bool:
        """El acceso con contraseña está activo si algún usuario activo tiene contraseña."""
        fila = self._bd.execute(
            "SELECT 1 FROM usuarios WHERE despacho_id = ? AND activo = 1 AND clave_hash IS NOT"
            " NULL LIMIT 1",
            (self.ctx.despacho_id,),
        ).fetchone()
        return fila is not None

    def pueden_ingresar(self) -> list[dict[str, Any]]:
        """Usuarios activos con contraseña: los que aparecen en la pantalla de ingreso."""
        return [u for u in self.listar(solo_activos=True) if u["tiene_clave"]]

    def establecer_clave(self, usuario_id: int, nueva: str, actual: str | None = None) -> None:
        """Cada usuario pone o cambia SU contraseña. Si ya tenía una, debe dar la actual.

        Para otro usuario, el administrador usa `asignar_temporal`."""
        if usuario_id != self.ctx.usuario_id:
            raise ReglaIncumplida("Cada usuario cambia solo su propia contraseña.")
        usuario = self.obtener(usuario_id)
        guardada = self._huella(usuario_id)
        if guardada is not None:
            if not contrasenas.comprobar(actual or "", guardada):
                raise DatoInvalido("La contraseña actual no es correcta.")
            if contrasenas.comprobar(nueva, guardada):
                raise DatoInvalido("La contraseña nueva debe ser distinta de la actual.")
        contrasenas.validar(nueva, usuario["nombre"])
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE usuarios SET clave_hash = ?, clave_temporal = 0, clave_cambiada_en = ?,"
                " intentos_fallidos = 0, bloqueado_hasta = NULL WHERE id = ?",
                (contrasenas.huella(nueva), self.ctx.ahora_iso(), usuario_id),
            )
            accion = "CLAVE_CAMBIADA" if guardada is not None else "CLAVE_CREADA"
            self.ctx.auditar(accion, "usuario", usuario_id)

    def asignar_temporal(self, usuario_id: int) -> str:
        """El administrador entrega una contraseña temporal (crear acceso o restablecerlo).

        Se muestra una sola vez; el usuario debe cambiarla al entrar. Quita el bloqueo."""
        self._exigir_administrador()
        usuario = self.obtener(usuario_id)
        if not usuario["activo"]:
            raise DatoInvalido("El usuario está inactivo: actívelo antes de darle acceso.")
        if not self.acceso_activo():
            raise ReglaIncumplida(
                "Primero el administrador debe poner su propia contraseña para activar el acceso."
            )
        clave = contrasenas.temporal()
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE usuarios SET clave_hash = ?, clave_temporal = 1, clave_cambiada_en = ?,"
                " intentos_fallidos = 0, bloqueado_hasta = NULL WHERE id = ?",
                (contrasenas.huella(clave), self.ctx.ahora_iso(), usuario_id),
            )
            self.ctx.auditar("CLAVE_TEMPORAL", "usuario", usuario_id)
        return clave

    def autenticar(self, usuario_id: int, clave: str) -> dict[str, Any]:
        """Comprueba la contraseña. Devuelve el usuario o lanza un error en español.

        El mensaje de error es el mismo si el usuario no existe, está inactivo, no tiene
        contraseña o la contraseña no coincide: no revela cuál de las cuatro falló."""
        fila = self._bd.execute(
            "SELECT * FROM usuarios WHERE id = ? AND despacho_id = ?",
            (usuario_id, self.ctx.despacho_id),
        ).fetchone()
        if fila is None or not fila["activo"] or fila["clave_hash"] is None:
            raise DatoInvalido(INGRESO_INCORRECTO)
        ahora = self.ctx.reloj.ahora()
        if fila["bloqueado_hasta"] and datetime.fromisoformat(fila["bloqueado_hasta"]) > ahora:
            hora = datetime.fromisoformat(fila["bloqueado_hasta"]).strftime("%H:%M")
            raise ReglaIncumplida(
                f"Demasiados intentos fallidos. Intente de nuevo después de las {hora} o pida"
                " al administrador una contraseña temporal."
            )
        if not contrasenas.comprobar(clave, fila["clave_hash"]):
            self._intento_fallido(fila, ahora)
            raise DatoInvalido(INGRESO_INCORRECTO)
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE usuarios SET intentos_fallidos = 0, bloqueado_hasta = NULL,"
                " ultimo_ingreso = ? WHERE id = ?",
                (self.ctx.ahora_iso(), usuario_id),
            )
            self._registrar(usuario_id, "INGRESO", usuario_id)
        return self.obtener(usuario_id)

    def registrar_salida(self, usuario_id: int, motivo: str = "salir") -> None:
        with transaccion(self._bd):
            self._registrar(usuario_id, "SALIDA", usuario_id, {"motivo": motivo})

    def _intento_fallido(self, fila: sqlite3.Row, ahora: datetime) -> None:
        intentos = int(fila["intentos_fallidos"]) + 1
        bloqueo = None
        if intentos >= MAX_INTENTOS:
            bloqueo = (ahora + timedelta(minutes=MINUTOS_BLOQUEO)).isoformat(timespec="seconds")
            intentos = 0
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE usuarios SET intentos_fallidos = ?, bloqueado_hasta = ? WHERE id = ?",
                (intentos, bloqueo, fila["id"]),
            )
            # Sin actor: quien falló la contraseña no se sabe quién es.
            accion = "INGRESO_BLOQUEADO" if bloqueo else "INGRESO_FALLIDO"
            self._registrar(None, accion, fila["id"])

    def _registrar(
        self,
        actor: int | None,
        accion: str,
        usuario_id: int,
        datos: dict[str, Any] | None = None,
    ) -> None:
        bitacora.registrar(self._bd, self.ctx.reloj, accion, "usuario", usuario_id, datos, actor)

    def _huella(self, usuario_id: int) -> str | None:
        fila = self._bd.execute(
            "SELECT clave_hash FROM usuarios WHERE id = ?", (usuario_id,)
        ).fetchone()
        return None if fila is None else fila["clave_hash"]

    def _exigir_administrador(self) -> None:
        """Con el acceso activo, solo un administrador gestiona usuarios y contraseñas."""
        if not self.acceso_activo():
            return
        fila = self._bd.execute(
            "SELECT rol, activo FROM usuarios WHERE id = ?", (self.ctx.usuario_id,)
        ).fetchone()
        if fila is None or not fila["activo"] or fila["rol"] != "administrador":
            raise ReglaIncumplida("Solo un administrador puede gestionar usuarios y contraseñas.")


def _publico(fila: sqlite3.Row) -> dict[str, Any]:
    """El usuario sin su huella de contraseña: nunca sale del servicio."""
    datos = {k: fila[k] for k in fila.keys() if k not in _PRIVADOS}
    datos["tiene_clave"] = fila["clave_hash"] is not None
    return datos
