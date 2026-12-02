"""Buzón judicial del despacho: lee (sin marcar ni borrar) los correos de los juzgados y los
une al caso por su radicado.

- IMAP sobre TLS (puerto 993), carpeta abierta en SOLO LECTURA (`EXAMINE`): Bastium nunca
  cambia el estado de un correo ni lo borra.
- La contraseña vive en la variable de entorno `BASTIUM_BUZON_CLAVE` (nunca en archivos).
- Cada correo con un radicado de un caso se guarda íntegro (.eml) en la carpeta del caso, con
  su huella, y entra como actuación PROPUESTA de origen «correo».
- Estado por UID con UIDVALIDITY: si el servidor reinicia la numeración, se vuelve a leer
  desde la fecha de la última revisión, sin duplicar (la actuación es idempotente por huella).
"""

from __future__ import annotations

import email
import email.policy
import imaplib
import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Protocol

from bastium.nucleo.errores import DatoInvalido
from bastium.nucleo.huella import huella_bytes

_RADICADO = re.compile(r"(?<!\d)(\d{5})[-\s.]?(\d{2})[-\s.]?(\d{2})[-\s.]?(\d{3})[-\s.]?"
                       r"(\d{4})[-\s.]?(\d{5})[-\s.]?(\d{2})(?!\d)")
MAXIMO_CORREOS = 200


class ConexionImap(Protocol):
    def login(self, usuario: str, clave: str) -> Any: ...
    def select(self, carpeta: str, readonly: bool = ...) -> Any: ...
    def uid(self, comando: str, *args: Any) -> Any: ...
    def response(self, codigo: str) -> Any: ...
    def logout(self) -> Any: ...


FabricaImap = Callable[[str, int], ConexionImap]


@dataclass(frozen=True)
class CorreoJudicial:
    uid: int
    fecha: date
    remitente: str
    asunto: str
    cuerpo: str
    radicados: tuple[str, ...]
    crudo: bytes

    @property
    def huella(self) -> str:
        return huella_bytes(self.crudo)


def radicados_en(texto: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys("".join(m.groups()) for m in _RADICADO.finditer(texto)))


def _texto(mensaje: EmailMessage) -> str:
    cuerpo = mensaje.get_body(preferencelist=("plain", "html"))
    if cuerpo is None:
        return ""
    contenido = cuerpo.get_content()
    if cuerpo.get_content_type() == "text/html":
        contenido = re.sub(r"(?is)<(script|style).*?</\1>|<[^>]+>", " ", contenido)
    return re.sub(r"\s+", " ", contenido).strip()


def interpretar(uid: int, crudo: bytes, hoy: date) -> CorreoJudicial:
    mensaje = email.message_from_bytes(crudo, policy=email.policy.default)
    if not isinstance(mensaje, EmailMessage):
        raise DatoInvalido("Correo ilegible.")
    try:
        fecha = parsedate_to_datetime(str(mensaje["Date"])).date()
    except (TypeError, ValueError):
        fecha = hoy
    asunto = str(mensaje["Subject"] or "")
    cuerpo = _texto(mensaje)
    adjuntos = " ".join(p.get_filename() or "" for p in mensaje.iter_attachments())
    return CorreoJudicial(uid, fecha, str(mensaje["From"] or ""), asunto, cuerpo,
                          radicados_en(f"{asunto} {cuerpo} {adjuntos}"), crudo)


class Buzon:
    def __init__(self, servidor: str, usuario: str, *, puerto: int = 993,
                 carpeta: str = "INBOX", clave: str | None = None,
                 fabrica: FabricaImap = imaplib.IMAP4_SSL) -> None:
        if not servidor or not usuario:
            raise DatoInvalido("Configure [buzon] servidor y usuario en bastium.toml.")
        self.servidor, self.usuario, self.puerto, self.carpeta = (servidor, usuario, puerto,
                                                                  carpeta)
        self._clave = clave if clave is not None else os.environ.get("BASTIUM_BUZON_CLAVE")
        self._fabrica = fabrica

    def leer(self, estado: dict[str, Any], desde: date, hoy: date
             ) -> tuple[list[CorreoJudicial], dict[str, Any]]:
        """Correos nuevos desde el último UID leído (o desde `desde` si cambió UIDVALIDITY)."""
        if not self._clave:
            raise DatoInvalido("Falta la variable de entorno BASTIUM_BUZON_CLAVE.")
        try:
            imap = self._fabrica(self.servidor, self.puerto)
            imap.login(self.usuario, self._clave)
        except (OSError, imaplib.IMAP4.error) as exc:
            raise DatoInvalido(f"No se pudo entrar al buzón: {exc}") from exc
        try:
            imap.select(self.carpeta, readonly=True)
            bruto = (imap.response("UIDVALIDITY")[1] or [b""])[0] or b""
            validez = bruto.decode() if isinstance(bruto, bytes) else str(bruto)
            ultimo = int(estado.get("ultimo_uid", 0)) if estado.get("uidvalidity") == validez \
                else 0
            if ultimo:
                criterio: tuple[str, ...] = ("UID", f"{ultimo + 1}:*")
            else:
                criterio = ("SINCE", desde.strftime("%d-%b-%Y"))
            _, datos = imap.uid("SEARCH", None, *criterio)
            uids = sorted(int(u) for u in (datos[0] or b"").split() if int(u) > ultimo)
            correos = []
            for uid in uids[-MAXIMO_CORREOS:]:
                _, partes = imap.uid("FETCH", str(uid), "(BODY.PEEK[])")
                crudo = next((p[1] for p in partes if isinstance(p, tuple)), b"")
                if crudo:
                    correos.append(interpretar(uid, crudo, hoy))
            nuevo = {"uidvalidity": validez,
                     "ultimo_uid": max([ultimo, *uids]) if uids else ultimo,
                     "revisado": hoy.isoformat()}
            return correos, nuevo
        finally:
            try:
                imap.logout()
            except (OSError, imaplib.IMAP4.error):
                pass


def cargar_estado(ruta: Path) -> dict[str, Any]:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def guardar_estado(ruta: Path, estado: dict[str, Any]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(estado, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def desde_por_defecto(estado: dict[str, Any], hoy: date, dias: int = 30) -> date:
    try:
        return date.fromisoformat(estado["revisado"]) - timedelta(days=2)
    except (KeyError, ValueError):
        return hoy - timedelta(days=dias)
