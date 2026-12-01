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
    """Une SOLO los runs por los que pasa una etiqueta Jinja partida por Word.

    Word parte el texto en runs según la ortografía, el historial de edición o el formato:
    `{{ deman` en un run y `dante.nombre }}` en otro. Se unen únicamente los runs que cubre
    cada etiqueta (con el formato del primero de ellos); el resto del párrafo conserva sus
    negritas, cursivas y subrayados intactos.
    """
    runs = list(_RUN.finditer(parrafo))
    if len(runs) < 2:
        return parrafo
    textos = ["".join(_TEXTO.findall(r.group(0))) for r in runs]
    completo = "".join(textos)
    if "{{" not in completo and "{%" not in completo:
        return parrafo
    limites, acumulado = [], 0
    for texto in textos:
        limites.append((acumulado, acumulado + len(texto)))
        acumulado += len(texto)

    def indice(posicion: int) -> int:
        for n, (a, b) in enumerate(limites):
            if a <= posicion < b:
                return n
        return len(limites) - 1

    grupos: list[list[int]] = []
    for m in _ETIQUETA.finditer(completo):
        primero, ultimo = indice(m.start()), indice(m.end() - 1)
        if primero == ultimo:
            continue
        if grupos and primero <= grupos[-1][1]:
            grupos[-1][1] = max(grupos[-1][1], ultimo)
        else:
            grupos.append([primero, ultimo])
    if not grupos:
        return parrafo
    reemplazos: dict[int, str] = {}
    for primero, ultimo in grupos:
        rpr = _RPR.search(runs[primero].group(0))
        texto = "".join(textos[primero:ultimo + 1])
        reemplazos[primero] = (f"<w:r>{rpr.group(0) if rpr else ''}"
                               f'<w:t xml:space="preserve">{texto}</w:t></w:r>')
        for n in range(primero + 1, ultimo + 1):
            reemplazos[n] = ""
    salida, cursor = [], 0
    for n, run in enumerate(runs):
        salida.append(parrafo[cursor:run.start()])
        salida.append(reemplazos.get(n, run.group(0)))
        cursor = run.end()
    salida.append(parrafo[cursor:])
    return "".join(salida)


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


def restos_de_plantilla(texto: str) -> list[str]:
    """Marcas que no deben quedar en un escrito ya renderizado."""
    hallazgos = [m for m in ("{{", "}}", "{%", "%}") if m in texto]
    if re.search(r"\bNone\b", texto):
        hallazgos.append("None")
    return hallazgos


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
