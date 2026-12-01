"""Entrega del borrador verificado y blindado al abogado responsable del caso.

Modos ([envio] modo en bastium.toml):
- `bandeja_eml` (por defecto, nada sale del equipo): se crea un correo .eml con el .docx
  editable y el informe; al abrirlo, el cliente de correo lo muestra listo para enviar.
- `enlace_local`: correo SIN adjuntos con la ruta local del documento (lo mínimo sale del
  equipo); por SMTP si está configurado, si no queda como .eml.
- `adjunto_smtp`: envía el .docx por el servidor SMTP del despacho. Úselo solo con un
  servidor propio o institucional: el escrito contiene datos personales (Ley 1581 de 2012).
Destinatario: el correo del usuario responsable del caso; si no tiene, el del despacho.
Cada entrega queda en `envios_abogado` y en la bitácora.
"""

from __future__ import annotations

import logging
import mimetypes
import os
import smtplib
import sqlite3
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from bastium.nucleo.errores import DatoInvalido
from bastium.plataforma.contexto import Contexto

registro = logging.getLogger("bastium.envio")
MODOS = ("bandeja_eml", "enlace_local", "adjunto_smtp")


class EnvioAbogado:
    def __init__(self, ctx: Contexto, smtp: type[smtplib.SMTP] = smtplib.SMTP) -> None:
        self.ctx = ctx
        self._smtp = smtp

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    @property
    def modo(self) -> str:
        modo = str(self.ctx.config.valor("envio", "modo", "bandeja_eml"))
        if modo not in MODOS:
            raise DatoInvalido(f"[envio] modo debe ser uno de: {', '.join(MODOS)}.")
        return modo

    def destinatario(self, caso_id: int) -> tuple[int | None, str | None, str]:
        fila = self._bd.execute(
            "SELECT u.id, u.nombre, u.correo FROM casos c LEFT JOIN usuarios u ON u.id ="
            " c.responsable_id WHERE c.id = ?", (caso_id,)).fetchone()
        despacho = self.ctx.config.seccion("despacho")
        if fila and fila["correo"]:
            return int(fila["id"]), str(fila["correo"]), str(fila["nombre"])
        return (int(fila["id"]) if fila and fila["id"] else None,
                despacho.get("correo") or None, str(despacho.get("abogado") or "Abogado"))

    def _mensaje(self, caso: dict[str, Any], documento: dict[str, Any],
                 revision: dict[str, Any], destino: str | None, nombre: str,
                 adjuntar: bool) -> EmailMessage:
        codigo = caso["caso"]["codigo"]
        informe = documento["informe"]
        conteo = {n: sum(1 for h in informe["hallazgos"] if h["nivel"] == n)
                  for n in ("bloqueante", "advertencia", "informativa")}
        estado = documento["estado"].replace("_", " ")
        mensaje = EmailMessage()
        mensaje["Subject"] = (f"Bastium · {codigo}: borrador «{documento['titulo']}» "
                              f"v{documento['version']} · {estado} · riesgo {revision['riesgo']}")
        mensaje["From"] = str(self.ctx.config.valor("notificaciones", "correo_usuario")
                              or self.ctx.config.valor("despacho", "correo") or "bastium@local")
        mensaje["To"] = destino or "abogado@despacho.local"
        mensaje["X-Unsent"] = "1"  # Outlook y Thunderbird lo abren como borrador para enviar
        lineas = [
            f"{nombre}:", "",
            f"Caso {codigo} · {caso['proceso'].nombre} · etapa {caso['caso']['etapa']}.",
            f"Documento: {documento['titulo']} (versión {documento['version']}).",
            f"Verificación: {estado} — {conteo['bloqueante']} bloqueantes, "
            f"{conteo['advertencia']} advertencias.",
            f"Revisión de la contraparte: {revision['resumen']}", "",
        ]
        pendientes = [h for h in informe["hallazgos"] if h["nivel"] != "informativa"]
        if pendientes:
            lineas.append("ANTES DE FIRMAR, CORRIJA:")
            lineas += [f"  • [{h['nivel']}] {h['mensaje']}" for h in pendientes[:20]]
            lineas.append("")
        if revision["ataques"]:
            lineas.append("CÓMO ATACARÍA LA CONTRAPARTE Y CÓMO BLINDARSE:")
            for i, a in enumerate(revision["ataques"][:15], 1):
                norma = f" ({a['norma']})" if a.get("norma") else ""
                lineas += [f"  {i}. [{a['gravedad']}] {a['ataque']}{norma}",
                           f"     Blindaje: {a['blindaje']}"]
            lineas.append("")
        if not adjuntar:
            lineas.append(f"El documento está en el equipo del despacho: {documento['ruta']}")
        lineas += [
            "Pasos: 1) edite el .docx; 2) resuelva cada punto; 3) firme y radique;",
            "4) suba la versión final en Bastium (Documentos → Versión final) para que el",
            "   sistema aprenda de sus correcciones.", "",
            f"Huella SHA-256 del borrador: {documento['huella']}",
        ]
        mensaje.set_content("\n".join(lineas))
        if adjuntar:
            ruta = Path(documento["ruta"])
            tipo, _ = mimetypes.guess_type(ruta.name)
            principal, _, sub = (tipo or "application/octet-stream").partition("/")
            mensaje.add_attachment(ruta.read_bytes(), maintype=principal, subtype=sub,
                                   filename=ruta.name)
        return mensaje

    def enviar(self, caso: dict[str, Any], documento: dict[str, Any],
               revision: dict[str, Any]) -> dict[str, Any]:
        caso_id = caso["caso"]["id"]
        usuario_id, correo, nombre = self.destinatario(caso_id)
        modo = self.modo
        mensaje = self._mensaje(caso, documento, revision, correo, nombre,
                                adjuntar=modo != "enlace_local")
        estado, detalle, ruta_eml = "preparado", "", None
        if modo in ("adjunto_smtp", "enlace_local") and correo and self._smtp_listo():
            try:
                self._enviar_smtp(mensaje)
                estado, detalle = "enviado", f"SMTP a {correo}"
            except (OSError, smtplib.SMTPException) as exc:
                estado, detalle = "error", f"SMTP: {exc}"[:300]
                registro.warning("Envío del borrador falló: %s", exc)
        if estado != "enviado":
            ruta_eml = self._guardar_eml(caso["caso"]["codigo"], documento, mensaje)
            if estado == "preparado":
                detalle = ("Correo listo para abrir y enviar" if correo else
                           "Sin correo del responsable: configúrelo en Ajustes → Usuarios")
        self._bd.execute(
            "INSERT INTO envios_abogado (caso_id, documento_id, usuario_id, correo, modo,"
            " ruta_eml, estado, detalle, creado_en) VALUES (?,?,?,?,?,?,?,?,?)",
            (caso_id, documento["id"], usuario_id, correo, modo,
             str(ruta_eml) if ruta_eml else None, estado, detalle, self.ctx.ahora_iso()))
        self.ctx.auditar("ENVIO_BORRADOR", "caso", caso_id,
                         {"documento": documento["id"], "modo": modo, "estado": estado})
        if estado == "error":
            self.ctx.registrar_calidad("documentos", "envio_fallido", detalle, severidad="media",
                                       caso_id=caso_id, documento_id=documento["id"])
        return {"estado": estado, "modo": modo, "correo": correo, "eml": ruta_eml,
                "detalle": detalle}

    def _smtp_listo(self) -> bool:
        conf = self.ctx.config.seccion("notificaciones")
        return bool(conf.get("correo_smtp") and conf.get("correo_usuario")
                    and os.environ.get("BASTIUM_SMTP_CLAVE"))

    def _enviar_smtp(self, mensaje: EmailMessage) -> None:
        conf = self.ctx.config.seccion("notificaciones")
        host, _, puerto = str(conf["correo_smtp"]).partition(":")
        del mensaje["X-Unsent"]
        with self._smtp(host, int(puerto or 587), timeout=30) as smtp:
            smtp.starttls()
            smtp.login(str(conf["correo_usuario"]), os.environ["BASTIUM_SMTP_CLAVE"])
            smtp.send_message(mensaje)

    def _guardar_eml(self, codigo: str, documento: dict[str, Any], mensaje: EmailMessage
                     ) -> Path:
        carpeta = self.ctx.config.carpeta / "salida_correo" / codigo
        carpeta.mkdir(parents=True, exist_ok=True)
        ruta = carpeta / f"{Path(documento['ruta']).stem}.eml"
        ruta.write_bytes(bytes(mensaje))
        return ruta

    def historial(self, caso_id: int) -> list[dict[str, Any]]:
        return [dict(f) for f in self._bd.execute(
            "SELECT * FROM envios_abogado WHERE caso_id = ? ORDER BY id DESC", (caso_id,))]
