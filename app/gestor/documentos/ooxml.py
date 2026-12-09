"""Escritor mínimo de .docx (WordprocessingML) para construir las plantillas base de Bastium.

Sin python-docx: el resultado es reproducible byte a byte y queda abierto para que el despacho
lo edite en Word o LibreOffice. Estilo de los escritos (guía de identidad): Garamond 12 pt,
interlineado 1,15, márgenes 3 cm izquierdo y 2,5 cm los demás, tinta #18181B, títulos
centrados, tablas solo con líneas horizontales finas y cifras alineadas a la derecha.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

FECHA_ZIP = (2026, 1, 1, 0, 0, 0)
TINTA = "18181B"
BORGONA = "AE1C21"
FUENTE = "Garamond"

_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
    'relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-'
    'officedocument.wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-'
    'officedocument.wordprocessingml.styles+xml"/>'
    '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-'
    'officedocument.wordprocessingml.footer+xml"/>'
    "</Types>"
)
_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships/officeDocument" Target="word/document.xml"/></Relationships>'
)
_DOC_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships/styles" Target="styles.xml"/>'
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships/footer" Target="footer1.xml"/></Relationships>'
)
_NS = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)
_STYLES = (
    f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {_NS}>'
    f'<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FUENTE}" w:hAnsi="{FUENTE}" '
    f'w:cs="{FUENTE}"/><w:color w:val="{TINTA}"/><w:sz w:val="24"/><w:szCs w:val="24"/>'
    '<w:lang w:val="es-CO"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
    '<w:spacing w:after="160" w:line="276" w:lineRule="auto"/><w:jc w:val="both"/>'
    "</w:pPr></w:pPrDefault></w:docDefaults>"
    '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>'
    "</w:style>"
    '<w:style w:type="paragraph" w:styleId="Titulo"><w:name w:val="Título Bastium"/>'
    '<w:pPr><w:jc w:val="center"/><w:spacing w:before="240" w:after="240"/></w:pPr>'
    '<w:rPr><w:b/><w:caps/><w:sz w:val="26"/></w:rPr></w:style>'
    '<w:style w:type="paragraph" w:styleId="Seccion"><w:name w:val="Sección Bastium"/>'
    '<w:pPr><w:keepNext/><w:spacing w:before="280" w:after="120"/><w:jc w:val="left"/></w:pPr>'
    "<w:rPr><w:b/><w:caps/></w:rPr></w:style>"
    '<w:style w:type="paragraph" w:styleId="Destinatario"><w:name w:val="Destinatario"/>'
    '<w:pPr><w:spacing w:after="0"/><w:jc w:val="left"/></w:pPr></w:style>'
    '<w:style w:type="paragraph" w:styleId="Cifra"><w:name w:val="Cifra"/>'
    '<w:pPr><w:spacing w:after="0"/><w:jc w:val="right"/></w:pPr></w:style>'
    '<w:style w:type="paragraph" w:styleId="Pie"><w:name w:val="Pie Bastium"/>'
    '<w:pPr><w:jc w:val="center"/><w:spacing w:after="0"/></w:pPr>'
    '<w:rPr><w:sz w:val="16"/></w:rPr></w:style>'
    "</w:styles>"
)


def _run(texto: str, *, negrita: bool = False, color: str | None = None) -> str:
    rpr = ""
    if negrita or color:
        rpr = (
            "<w:rPr>"
            + ("<w:b/>" if negrita else "")
            + (f'<w:color w:val="{color}"/>' if color else "")
            + "</w:rPr>"
        )
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(texto)}</w:t></w:r>'


def parrafo(
    texto: str,
    estilo: str | None = None,
    *,
    negrita: bool = False,
    sangria: bool = False,
    color: str | None = None,
) -> str:
    ppr = ""
    if estilo or sangria:
        ppr = (
            "<w:pPr>"
            + (f'<w:pStyle w:val="{estilo}"/>' if estilo else "")
            + ('<w:ind w:firstLine="709"/>' if sangria else "")
            + "</w:pPr>"
        )
    return f"<w:p>{ppr}{_run(texto, negrita=negrita, color=color)}</w:p>"


def salto_pagina() -> str:
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def control(etiqueta: str) -> str:
    """Párrafo de control `{%p … %}` (desaparece al renderizar)."""
    return f"<w:p>{_run('{%p ' + etiqueta + ' %}')}</w:p>"


def _celda(texto: str, ancho: int, *, derecha: bool = False, negrita: bool = False) -> str:
    estilo = '<w:pStyle w:val="Cifra"/>' if derecha else ""
    return (
        f'<w:tc><w:tcPr><w:tcW w:w="{ancho}" w:type="dxa"/></w:tcPr>'
        f'<w:p><w:pPr>{estilo}<w:spacing w:after="0"/></w:pPr>'
        f"{_run(texto, negrita=negrita)}</w:p></w:tc>"
    )


def tabla(
    encabezados: list[str], celdas: list[str], anchos: list[int], bucle: str, derecha: set[int]
) -> str:
    """Tabla con fila de encabezado, una fila repetida por `{%tr for … %}`, líneas finas."""
    bordes = (
        '<w:tblBorders><w:top w:val="single" w:sz="8" w:color="18181B"/>'
        '<w:bottom w:val="single" w:sz="8" w:color="18181B"/>'
        '<w:insideH w:val="single" w:sz="2" w:color="E5E5E5"/></w:tblBorders>'
    )
    grid = "".join(f'<w:gridCol w:w="{a}"/>' for a in anchos)
    total = sum(anchos)

    def fila(textos: list[str], negrita: bool = False) -> str:
        return (
            "<w:tr>"
            + "".join(
                _celda(t, anchos[i], derecha=i in derecha, negrita=negrita)
                for i, t in enumerate(textos)
            )
            + "</w:tr>"
        )

    def fila_control(etiqueta: str) -> str:
        return (
            "<w:tr>"
            + _celda("{%tr " + etiqueta + " %}", anchos[0])
            + "".join(_celda("", a) for a in anchos[1:])
            + "</w:tr>"
        )

    return (
        f'<w:tbl><w:tblPr><w:tblW w:w="{total}" w:type="dxa"/>{bordes}</w:tblPr>'
        f"<w:tblGrid>{grid}</w:tblGrid>"
        + fila(encabezados, True)
        + fila_control(bucle)
        + fila(celdas)
        + fila_control("endfor")
        + "</w:tbl>"
    )


def tabla_estatica(encabezados: list[str], filas: list[list[str]], anchos: list[int]) -> str:
    """Tabla fija (sin repetición), con las mismas líneas finas de las tablas de Bastium."""
    bordes = (
        '<w:tblBorders><w:top w:val="single" w:sz="8" w:color="18181B"/>'
        '<w:bottom w:val="single" w:sz="8" w:color="18181B"/>'
        '<w:insideH w:val="single" w:sz="2" w:color="E5E5E5"/></w:tblBorders>'
    )
    grid = "".join(f'<w:gridCol w:w="{a}"/>' for a in anchos)

    def fila(textos: list[str], negrita: bool = False) -> str:
        return (
            "<w:tr>"
            + "".join(_celda(t, anchos[i], negrita=negrita) for i, t in enumerate(textos))
            + "</w:tr>"
        )

    return (
        f'<w:tbl><w:tblPr><w:tblW w:w="{sum(anchos)}" w:type="dxa"/>{bordes}</w:tblPr>'
        f"<w:tblGrid>{grid}</w:tblGrid>"
        + fila(encabezados, True)
        + "".join(fila(f) for f in filas)
        + "</w:tbl>"
    )


@dataclass
class Documento:
    cuerpo: list[str] = field(default_factory=list)
    pie: str = "{{ despacho.nombre }} · {{ caso.codigo }}"

    def agregar(self, *bloques: str) -> Documento:
        self.cuerpo.extend(bloques)
        return self

    def guardar(self, ruta: Path) -> Path:
        seccion = (
            '<w:sectPr><w:footerReference w:type="default" r:id="rId2"/>'
            '<w:pgSz w:w="12240" w:h="15840"/>'  # carta (21,6 × 27,9 cm)
            '<w:pgMar w:top="1418" w:right="1418" w:bottom="1418" w:left="1701" '
            'w:header="709" w:footer="709" w:gutter="0"/></w:sectPr>'
        )
        documento = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f"<w:document {_NS}><w:body>{''.join(self.cuerpo)}{seccion}</w:body>"
            "</w:document>"
        )
        pie = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {_NS}>'
            f"{parrafo(self.pie, 'Pie')}</w:ftr>"
        )
        ruta.parent.mkdir(parents=True, exist_ok=True)
        partes = {
            "[Content_Types].xml": _CONTENT_TYPES,
            "_rels/.rels": _RELS,
            "word/_rels/document.xml.rels": _DOC_RELS,
            "word/styles.xml": _STYLES,
            "word/document.xml": documento,
            "word/footer1.xml": pie,
        }
        with zipfile.ZipFile(ruta, "w") as zf:
            for nombre, contenido in partes.items():
                info = zipfile.ZipInfo(nombre, date_time=FECHA_ZIP)
                info.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(info, contenido.encode("utf-8"))
        return ruta
