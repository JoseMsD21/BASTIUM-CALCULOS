"""Avisos al abogado responsable: bandeja interna siempre; correo y Telegram si se configuran.

Por fuera de Bastium (correo, Telegram) solo viaja lo mínimo: código del caso, tipo de
novedad, urgencia y vencimiento. Nombres, documentos y contenido quedan en el equipo
(Ley 1581 de 2012); el detalle se abre en la bandeja local.
"""

from __future__ import annotations

import logging
import os
import smtplib
import sqlite3
from dataclasses import dataclass
from email.message import EmailMessage

from bastium.agentes.http import Transporte, pedir_json, transporte_urllib
from bastium.nucleo.huella import json_canonico
from bastium.plataforma.contexto import Contexto

registro = logging.getLogger("bastium.notificador")


@dataclass(frozen=True)
class Aviso:
    nivel: str  # informativa | advertencia | urgente
    titulo: str
    cuerpo: str
    caso_id: int | None = None
    codigo_caso: str = ""
    enlace: str = ""
    resumen_externo: str = ""  # sin datos personales


class Notificador:
    def __init__(self, ctx: Contexto, transporte: Transporte = transporte_urllib,
                 smtp: type[smtplib.SMTP] = smtplib.SMTP) -> None:
        self.ctx = ctx
        self._transporte = transporte
        self._smtp = smtp

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    def avisar(self, aviso: Aviso, usuario_id: int | None = None) -> int:
        canales = ["bandeja"]
        externo = aviso.resumen_externo or f"Bastium · {aviso.codigo_caso}: {aviso.titulo}"
        if aviso.nivel in ("urgente", "advertencia"):
            if self._telegram(externo):
                canales.append("telegram")
            if self._correo(externo):
                canales.append("correo")
        cursor = self._bd.execute(
            "INSERT INTO notificaciones (usuario_id, caso_id, nivel, titulo, cuerpo, enlace,"
            " canales_json, creado_en) VALUES (?,?,?,?,?,?,?,?)",
            (usuario_id or self.ctx.usuario_id, aviso.caso_id, aviso.nivel, aviso.titulo,
             aviso.cuerpo, aviso.enlace, json_canonico(canales), self.ctx.ahora_iso()))
        return int(cursor.lastrowid)

    def _telegram(self, texto: str) -> bool:
        token = os.environ.get("TELEGRAM_BOT_TOKEN")
        chat = self.ctx.config.valor("notificaciones", "telegram_chat_id")
        if not token or not chat:
            return False
        try:
            pedir_json(f"https://api.telegram.org/bot{token}/sendMessage",
                       {"chat_id": chat, "text": texto}, transporte=self._transporte,
                       reintentos=1)
            return True
        except Exception:  # un canal caído no impide la bandeja
            registro.warning("No se pudo avisar por Telegram")
            return False

    def _correo(self, texto: str) -> bool:
        servidor = self.ctx.config.valor("notificaciones", "correo_smtp")
        usuario = self.ctx.config.valor("notificaciones", "correo_usuario")
        destino = self.ctx.config.valor("notificaciones", "correo_destino")
        clave = os.environ.get("BASTIUM_SMTP_CLAVE")
        if not (servidor and usuario and destino and clave):
            return False
        host, _, puerto = servidor.partition(":")
        mensaje = EmailMessage()
        mensaje["Subject"] = texto[:120]
        mensaje["From"] = usuario
        mensaje["To"] = destino
        mensaje.set_content(texto + "\n\nAbra Bastium para ver el detalle.")
        try:
            with self._smtp(host, int(puerto or 587), timeout=20) as smtp:
                smtp.starttls()
                smtp.login(usuario, clave)
                smtp.send_message(mensaje)
            return True
        except Exception:
            registro.warning("No se pudo avisar por correo")
            return False

    def pendientes(self, limite: int = 50) -> list[dict[str, object]]:
        return [dict(f) for f in self._bd.execute(
            "SELECT * FROM notificaciones WHERE leida = 0 ORDER BY "
            "CASE nivel WHEN 'urgente' THEN 0 WHEN 'advertencia' THEN 1 ELSE 2 END, id DESC "
            "LIMIT ?", (limite,))]

    def marcar_leida(self, notificacion_id: int) -> None:
        self._bd.execute("UPDATE notificaciones SET leida = 1 WHERE id = ?", (notificacion_id,))
