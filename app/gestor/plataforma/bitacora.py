"""Bitácora encadenada: cada registro guarda la huella del anterior.

Si alguien altera un registro directamente en el archivo de la base (los disparadores impiden
hacerlo por SQL normal), `verificar_cadena` señala el primer eslabón roto.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from app.gestor.nucleo.huella import huella_texto, json_canonico
from app.gestor.nucleo.reloj import Reloj

GENESIS = "0" * 64


def registrar(
    conexion: sqlite3.Connection,
    reloj: Reloj,
    accion: str,
    entidad: str,
    entidad_id: object = None,
    datos: dict[str, Any] | None = None,
    usuario_id: int | None = None,
) -> str:
    fila = conexion.execute("SELECT huella FROM bitacora ORDER BY id DESC LIMIT 1").fetchone()
    anterior = fila["huella"] if fila else GENESIS
    fecha = reloj.ahora().isoformat(timespec="seconds")
    cuerpo = json_canonico(datos or {})
    eid = None if entidad_id is None else str(entidad_id)
    huella = huella_texto(
        "|".join([anterior, fecha, str(usuario_id), accion, entidad, str(eid), cuerpo])
    )
    conexion.execute(
        "INSERT INTO bitacora (fecha, usuario_id, accion, entidad, entidad_id, datos_json,"
        " huella_anterior, huella) VALUES (?,?,?,?,?,?,?,?)",
        (fecha, usuario_id, accion, entidad, eid, cuerpo, anterior, huella),
    )
    return huella


def verificar_cadena(conexion: sqlite3.Connection) -> int | None:
    """Id del primer registro alterado, o None si la cadena está íntegra."""
    anterior = GENESIS
    for fila in conexion.execute("SELECT * FROM bitacora ORDER BY id"):
        esperado = huella_texto(
            "|".join(
                [
                    anterior,
                    fila["fecha"],
                    str(fila["usuario_id"]),
                    fila["accion"],
                    fila["entidad"],
                    str(fila["entidad_id"]),
                    fila["datos_json"],
                ]
            )
        )
        if fila["huella_anterior"] != anterior or fila["huella"] != esperado:
            return int(fila["id"])
        anterior = fila["huella"]
    return None


def ultimos(conexion: sqlite3.Connection, limite: int = 50) -> list[dict[str, Any]]:
    filas = conexion.execute(
        "SELECT * FROM bitacora ORDER BY id DESC LIMIT ?", (limite,)
    ).fetchall()
    return [dict(f) | {"datos": json.loads(f["datos_json"])} for f in filas]
