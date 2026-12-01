"""Vigilancia de un enlace web del expediente (micrositio del juzgado, estados electrónicos,
página pública de un expediente).

Reglas:
1. Solo https, GET condicional (If-None-Match / If-Modified-Since): sin cambios, el servidor
   responde 304 y no se descarga nada.
2. De la página se guarda la huella del TEXTO visible (no del HTML, que cambia por publicidad
   o contadores) y la lista de enlaces a documentos (PDF, Word).
3. Un documento nuevo es novedad. Si el caso tiene radicado y el documento es un listado
   general (estados electrónicos), solo cuenta si el radicado aparece dentro del texto.
4. Límite de tamaño por descarga y sin credenciales: lo que exija sesión no se vigila aquí.
"""

from __future__ import annotations

import html
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from html.parser import HTMLParser

from bastium.nucleo.errores import DatoInvalido
from bastium.nucleo.huella import huella_texto

MAXIMO_BYTES = 15 * 1024 * 1024
EXTENSIONES_DOCUMENTO = (".pdf", ".docx", ".doc", ".rtf")


@dataclass(frozen=True)
class RespuestaWeb:
    estado: int
    cabeceras: dict[str, str]
    contenido: bytes

    def cabecera(self, nombre: str) -> str | None:
        return self.cabeceras.get(nombre.lower())


TransporteWeb = Callable[[str, dict[str, str], int], RespuestaWeb]


def transporte_web(url: str, cabeceras: dict[str, str], espera: int) -> RespuestaWeb:
    peticion = urllib.request.Request(url, headers=cabeceras, method="GET")
    try:
        with urllib.request.urlopen(peticion, timeout=espera) as r:
            contenido = r.read(MAXIMO_BYTES + 1)
            return RespuestaWeb(r.status, {k.lower(): v for k, v in r.headers.items()},
                                contenido)
    except urllib.error.HTTPError as exc:
        return RespuestaWeb(exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()},
                            b"")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise DatoInvalido(f"No se pudo abrir el enlace del expediente: {exc}") from exc


class _Lector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.textos: list[str] = []
        self.enlaces: list[tuple[str, str]] = []
        self._omitir = 0
        self._href: str | None = None
        self._texto_enlace: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self._omitir += 1
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._texto_enlace = []

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self._omitir:
            self._omitir -= 1
        if tag == "a" and self._href:
            self.enlaces.append((self._href, " ".join(self._texto_enlace).strip()))
            self._href = None

    def handle_data(self, data: str) -> None:
        if self._omitir:
            return
        limpio = data.strip()
        if limpio:
            self.textos.append(limpio)
            if self._href is not None:
                self._texto_enlace.append(limpio)


@dataclass
class InstantaneaWeb:
    huella: str
    documentos: dict[str, str] = field(default_factory=dict)  # url absoluta → texto del enlace


def _decodificar(contenido: bytes, cabeceras: dict[str, str]) -> str:
    tipo = cabeceras.get("content-type", "")
    m = re.search(r"charset=([\w-]+)", tipo)
    for codificacion in (m.group(1) if m else "utf-8", "utf-8", "latin-1"):
        try:
            return contenido.decode(codificacion)
        except (LookupError, UnicodeDecodeError):
            continue
    return contenido.decode("utf-8", "replace")


def analizar_pagina(contenido: bytes, url_base: str,
                    cabeceras: dict[str, str] | None = None) -> InstantaneaWeb:
    lector = _Lector()
    lector.feed(_decodificar(contenido, cabeceras or {}))
    texto = re.sub(r"\s+", " ", html.unescape(" ".join(lector.textos)))
    # Fechas y horas «de consulta» que algunas páginas imprimen siempre se ignoran.
    texto = re.sub(r"(?i)(consultad[oa]|generad[oa]|fecha de consulta)[^.]{0,40}", "", texto)
    documentos = {}
    for href, etiqueta in lector.enlaces:
        absoluta = urllib.parse.urljoin(url_base, href.strip())
        ruta = urllib.parse.urlparse(absoluta).path.lower()
        if absoluta.startswith("https://") and ruta.endswith(EXTENSIONES_DOCUMENTO):
            documentos[absoluta] = etiqueta[:200]
    return InstantaneaWeb(huella_texto(texto), documentos)


def variantes_radicado(radicado: str) -> list[str]:
    """Formas en que un juzgado escribe un radicado en sus estados: completo, con guiones,
    y el corto «año-consecutivo» (p. ej. 2025-00123)."""
    d = re.sub(r"\D", "", radicado)
    if len(d) != 23:
        return [radicado]
    guiones = f"{d[:5]}-{d[5:7]}-{d[7:9]}-{d[9:12]}-{d[12:16]}-{d[16:21]}-{d[21:]}"
    return [d, guiones, f"{d[12:16]}-{d[16:21]}", f"{d[12:16]}{d[16:21]}"]


def menciona_radicado(texto: str, radicado: str) -> str | None:
    """Fragmento del texto donde aparece el radicado (o None)."""
    plano = re.sub(r"[ \t]+", " ", texto)
    compacto = re.sub(r"[\s.\-]", "", plano)
    variantes = variantes_radicado(radicado)
    for variante in variantes:
        if len(variante) >= 9 and (i := plano.find(variante)) >= 0:
            return plano[max(0, i - 160): i + len(variante) + 240].strip()
    digitos = variantes[0]
    if len(digitos) == 23 and digitos in compacto:  # escrito con espacios o puntos
        return f"Radicado {digitos} mencionado en el documento."
    return None


class ClienteWeb:
    def __init__(self, transporte: TransporteWeb = transporte_web, espera: int = 30
                 ) -> None:
        self._transporte = transporte
        self._espera = espera

    def obtener(self, url: str, etag: str | None = None, modificado: str | None = None
                ) -> RespuestaWeb:
        if not url.startswith("https://"):
            raise DatoInvalido("Solo se vigilan enlaces https.")
        cabeceras = {"User-Agent": "Bastium/0.2 (vigilancia de expediente propio)",
                     "Accept": "text/html,application/pdf,*/*;q=0.5"}
        if etag:
            cabeceras["If-None-Match"] = etag
        if modificado:
            cabeceras["If-Modified-Since"] = modificado
        respuesta = self._transporte(url, cabeceras, self._espera)
        if respuesta.estado not in (200, 304):
            raise DatoInvalido(f"El enlace respondió {respuesta.estado}.")
        if len(respuesta.contenido) > MAXIMO_BYTES:
            raise DatoInvalido("La página o documento supera 15 MB: no se descarga.")
        return respuesta
