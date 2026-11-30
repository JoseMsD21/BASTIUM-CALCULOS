"""Renderizador .docx propio (ADR-012): Jinja2 + `zipfile`, sin docxtpl.

Admite el subconjunto de docxtpl que usan las plantillas de Bastium:
- `{{ variable }}` dentro del texto (valores escapados para XML).
- `{%p if/for … %}` en un párrafo propio: controla párrafos completos.
- `{%tr for … %}` en una fila de tabla: repite filas (tabla de liquidación).
- Filtro `saltos`: convierte saltos de línea en saltos de Word.
Variables estrictas: una variable que falta detiene el render con su nombre (nunca sale un
escrito con un hueco). El XML resultante se valida antes de guardar. El .docx es reproducible
byte a byte (fecha fija en el ZIP): dos renders iguales tienen la misma huella.
"""

from __future__ import annotations

import html
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from jinja2 import Environment, StrictUndefined, TemplateError, UndefinedError
from markupsafe import Markup, escape

from bastium.nucleo.errores import DatoInvalido

FECHA_ZIP = (2026, 1, 1, 0, 0, 0)
_PARTES = re.compile(r"word/(document|header\d*|footer\d*)\.xml$")
_PARRAFO = re.compile(r"<w:p[ >].*?</w:p>", re.DOTALL)
_FILA = re.compile(r"<w:tr[ >].*?</w:tr>", re.DOTALL)
_RUN = re.compile(r"<w:r[ >].*?</w:r>", re.DOTALL)
_TEXTO = re.compile(r"<w:t(?: [^>]*)?>(.*?)</w:t>", re.DOTALL)
_RPR = re.compile(r"<w:rPr>.*?</w:rPr>", re.DOTALL)
_ETIQUETA = re.compile(r"(\{\{.*?\}\}|\{%.*?%\})", re.DOTALL)


def _texto_de(xml: str) -> str:
    return "".join(_TEXTO.findall(xml))


def _fusionar_runs(parrafo: str) -> str:
    """Si el párrafo tiene etiquetas Jinja, une sus runs (Word suele partirlas)."""
    texto = _texto_de(parrafo)
    if "{{" not in texto and "{%" not in texto:
        return parrafo
    runs = _RUN.findall(parrafo)
    if not runs:
        return parrafo
    rpr = _RPR.search(runs[0])
    nuevo = (f"<w:r>{rpr.group(0) if rpr else ''}<w:t xml:space=\"preserve\">{texto}</w:t>"
             "</w:r>")
    inicio = parrafo.index(runs[0])
    fin = parrafo.rindex(runs[-1]) + len(runs[-1])
    return parrafo[:inicio] + nuevo + parrafo[fin:]


def _control(bloque: str, prefijo: str) -> str | None:
    texto = html.unescape(_texto_de(bloque)).strip()
    m = re.fullmatch(r"\{%" + prefijo + r"\s+(.*?)\s*%\}", texto, re.DOTALL)
    return "{% " + m.group(1) + " %}" if m else None


def preparar(xml: str) -> str:
    """XML de Word -> fuente Jinja."""
    xml = _PARRAFO.sub(lambda m: _fusionar_runs(m.group(0)), xml)
    xml = _FILA.sub(lambda m: _control(m.group(0), "tr") or m.group(0), xml)
    xml = _PARRAFO.sub(lambda m: _control(m.group(0), "p") or m.group(0), xml)
    # Dentro de las etiquetas Jinja, las entidades XML vuelven a ser caracteres.
    return _ETIQUETA.sub(lambda m: html.unescape(m.group(0)), xml)


def _saltos(valor: object) -> Markup:
    partes = str(valor).split("\n")
    return Markup('</w:t><w:br/><w:t xml:space="preserve">').join(escape(p) for p in partes)


def _entorno() -> Environment:
    entorno = Environment(autoescape=True, undefined=StrictUndefined, keep_trailing_newline=True)
    entorno.filters["saltos"] = _saltos
    return entorno


def renderizar(plantilla: Path, contexto: dict[str, Any], destino: Path) -> Path:
    """Renderiza `plantilla` con `contexto` y escribe `destino`. Errores en español."""
    entorno = _entorno()
    salida: list[tuple[zipfile.ZipInfo, bytes]] = []
    with zipfile.ZipFile(plantilla) as zf:
        for info in zf.infolist():
            datos = zf.read(info.filename)
            if _PARTES.match(info.filename):
                fuente = preparar(datos.decode("utf-8"))
                try:
                    xml = entorno.from_string(fuente).render(**contexto)
                except UndefinedError as exc:
                    raise DatoInvalido(f"Falta un dato para el documento: {exc.message}") from exc
                except TemplateError as exc:
                    raise DatoInvalido(f"La plantilla tiene un error: {exc}") from exc
                try:
                    ElementTree.fromstring(xml.encode("utf-8"))
                except ElementTree.ParseError as exc:
                    raise DatoInvalido(f"El documento quedó mal formado: {exc}") from exc
                datos = xml.encode("utf-8")
            nueva = zipfile.ZipInfo(info.filename, date_time=FECHA_ZIP)
            nueva.compress_type = zipfile.ZIP_DEFLATED
            salida.append((nueva, datos))
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w") as zf:
        for info, datos in salida:
            zf.writestr(info, datos)
    return destino


def texto_docx(ruta: Path) -> str:
    """Texto plano de un .docx (para el verificador)."""
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(ruta) as zf:
        partes = [n for n in zf.namelist() if _PARTES.match(n)]
        lineas = []
        for nombre in sorted(partes, key=lambda n: (not n.endswith("document.xml"), n)):
            raiz = ElementTree.fromstring(zf.read(nombre))
            for p in raiz.iter(f"{w}p"):
                trozos = []
                for nodo in p.iter():
                    if nodo.tag == f"{w}t":
                        trozos.append(nodo.text or "")
                    elif nodo.tag == f"{w}br":
                        trozos.append("\n")
                    elif nodo.tag == f"{w}tab":
                        trozos.append("\t")
                lineas.append("".join(trozos))
    return "\n".join(lineas)
