"""Avisos al abogado responsable, solo en la bandeja interna del gestor.

Los avisos por correo y Telegram de la suite original esperan el Sprint 131, bloque P (ADR-010):
nada del caso sale del equipo. El detalle se abre en la bandeja local (Ley 1581 de 2012).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from app.gestor.nucleo.huella import json_canonico
from app.gestor.plataforma.contexto import Contexto


@dataclass(frozen=True)
class Aviso:
    nivel: str  # informativa | advertencia | urgente
    titulo: str
    cuerpo: str
    caso_id: int | None = None
    codigo_caso: str = ""
    enlace: str = ""
    # Resumen sin datos personales para el canal externo del bloque P; hoy no sale del equipo.
    resumen_externo: str = ""


class Notificador:
    def __init__(self, ctx: Contexto) -> None:
        self.ctx = ctx

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    def avisar(self, aviso: Aviso, usuario_id: int | None = None) -> int:
        canales = ["bandeja"]
        cursor = self._bd.execute(
            "INSERT INTO notificaciones (usuario_id, caso_id, nivel, titulo, cuerpo, enlace,"
            " canales_json, creado_en) VALUES (?,?,?,?,?,?,?,?)",
            (
                usuario_id or self.ctx.usuario_id,
                aviso.caso_id,
                aviso.nivel,
                aviso.titulo,
                aviso.cuerpo,
                aviso.enlace,
                json_canonico(canales),
                self.ctx.ahora_iso(),
            ),
        )
        return int(cursor.lastrowid)

    def pendientes(self, limite: int = 50) -> list[dict[str, object]]:
        return [
            dict(f)
            for f in self._bd.execute(
                "SELECT * FROM notificaciones WHERE leida = 0 ORDER BY "
                "CASE nivel WHEN 'urgente' THEN 0 WHEN 'advertencia' THEN 1 ELSE 2 END, id DESC "
                "LIMIT ?",
                (limite,),
            )
        ]

    def marcar_leida(self, notificacion_id: int) -> None:
        self._bd.execute("UPDATE notificaciones SET leida = 1 WHERE id = ?", (notificacion_id,))
