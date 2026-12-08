"""Usuarios del despacho y asignación del abogado responsable de cada caso.

El responsable recibe los avisos y los borradores del caso en su correo. Sin contraseñas:
Bastium corre en el equipo del despacho y el acceso lo controla la sesión del sistema
operativo y la llave de la interfaz local.
"""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado
from app.gestor.plataforma.bd import transaccion
from app.gestor.plataforma.contexto import Contexto

ROLES = ("administrador", "abogado", "auxiliar", "consulta")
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
        return dict(fila)

    def listar(self, solo_activos: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM usuarios WHERE despacho_id = ?"
        if solo_activos:
            sql += " AND activo = 1"
        return [
            dict(f) for f in self._bd.execute(sql + " ORDER BY nombre", (self.ctx.despacho_id,))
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
