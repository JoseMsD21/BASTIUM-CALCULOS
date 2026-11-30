"""Contexto compartido por los servicios: conexión, reloj, configuración y eventos.

Eventos con bandeja de salida transaccional (ADR-011): `publicar` escribe el evento en la
misma transacción que el cambio; `despachar` lo entrega después del COMMIT a los manejadores
suscritos, con reintentos e idempotencia. Sin colas residentes ni servicios externos.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from bastium.nucleo.huella import json_canonico
from bastium.nucleo.reloj import Reloj, RelojSistema
from bastium.plataforma import bitacora
from bastium.plataforma.config import Config

registro = logging.getLogger("bastium")
Manejador = Callable[[dict[str, Any]], None]
MAX_INTENTOS = 5


@dataclass
class Contexto:
    conexion: sqlite3.Connection
    config: Config
    reloj: Reloj = field(default_factory=RelojSistema)
    usuario_id: int = 1
    despacho_id: int = 1
    _manejadores: dict[str, list[Manejador]] = field(default_factory=lambda: defaultdict(list))

    def ahora_iso(self) -> str:
        return self.reloj.ahora().isoformat(timespec="seconds")

    def auditar(self, accion: str, entidad: str, entidad_id: object = None,
                datos: dict[str, Any] | None = None) -> None:
        bitacora.registrar(self.conexion, self.reloj, accion, entidad, entidad_id, datos,
                           self.usuario_id)

    def publicar(self, tipo: str, datos: dict[str, Any]) -> None:
        self.conexion.execute(
            "INSERT INTO bandeja_salida (tipo, datos_json, creado_en) VALUES (?,?,?)",
            (tipo, json_canonico(datos), self.ahora_iso()),
        )

    def suscribir(self, tipo: str, manejador: Manejador) -> None:
        self._manejadores[tipo].append(manejador)

    def despachar(self, limite: int = 100) -> int:
        """Entrega los eventos pendientes. Devuelve cuántos se procesaron con éxito."""
        filas = self.conexion.execute(
            "SELECT * FROM bandeja_salida WHERE procesado_en IS NULL AND intentos < ? "
            "ORDER BY id LIMIT ?", (MAX_INTENTOS, limite),
        ).fetchall()
        exitos = 0
        for fila in filas:
            datos = json.loads(fila["datos_json"])
            try:
                for manejador in self._manejadores.get(fila["tipo"], []):
                    manejador(datos)
            except Exception as exc:  # un manejador roto no detiene a los demás eventos
                registro.exception("Error al despachar %s", fila["tipo"])
                self.conexion.execute(
                    "UPDATE bandeja_salida SET intentos = intentos + 1, error = ? WHERE id = ?",
                    (str(exc)[:500], fila["id"]),
                )
                continue
            self.conexion.execute(
                "UPDATE bandeja_salida SET procesado_en = ?, intentos = intentos + 1 "
                "WHERE id = ?", (self.ahora_iso(), fila["id"]),
            )
            exitos += 1
        return exitos
