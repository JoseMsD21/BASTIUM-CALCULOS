"""Corpus jurídico local: ingesta, fragmentación por artículos y búsqueda BM25 (SQLite FTS5).

Cada fragmento conserva documento, ubicación (`ART-129` o `§12`) y la huella del archivo de
origen: una cita del gestor siempre se puede abrir y comprobar. Las colecciones son las
áreas del derecho (Familia, Civil, Laboral…), igual que los cuadernos de NotebookLM.
"""

from __future__ import annotations

import html
import re
import shutil
import sqlite3
import zipfile
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree

from app.gestor.conocimiento.citas import Cita, articulo, referencia_de_fuente
from app.gestor.nucleo.errores import DatoInvalido
from app.gestor.nucleo.huella import huella_archivo
from app.gestor.plataforma.bd import transaccion
from app.gestor.plataforma.contexto import Contexto

TIPOS = ("norma", "sentencia", "doctrina", "concepto", "otro")
_ENCABEZADO_ARTICULO = re.compile(r"(?im)^\s*art[íi]culo\s+(\d+[A-Za-z]?(?:-\d+)?)\s*[.ºo°:-]?")
TAMANO_FRAGMENTO = 1400
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


@dataclass(frozen=True)
class Fragmento:
    id: int
    documento_id: int
    titulo: str
    referencia: str
    coleccion: str
    ubicacion: str
    texto: str
    huella: str
    verificado: bool
    puntaje: Decimal = Decimal("0")

    @property
    def etiqueta(self) -> str:
        return f"F{self.id}"


def extraer_texto(ruta: Path) -> str:
    """Texto plano de .txt, .md, .html, .docx y .pdf (este último solo si hay `pypdf`)."""
    sufijo = ruta.suffix.lower()
    if sufijo in (".txt", ".md"):
        return ruta.read_text(encoding="utf-8", errors="replace")
    if sufijo in (".html", ".htm"):
        crudo = ruta.read_text(encoding="utf-8", errors="replace")
        crudo = re.sub(r"(?is)<(script|style).*?</\1>", " ", crudo)
        crudo = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h\d>|</li>", "\n", crudo)
        return html.unescape(re.sub(r"<[^>]+>", " ", crudo))
    if sufijo == ".docx":
        with zipfile.ZipFile(ruta) as zf:
            raiz = ElementTree.fromstring(zf.read("word/document.xml"))
        parrafos = ["".join(t.text or "" for t in p.iter(f"{_W}t")) for p in raiz.iter(f"{_W}p")]
        return "\n".join(parrafos)
    if sufijo == ".pdf":
        try:
            from pypdf import PdfReader  # dependencia opcional
        except ImportError as exc:
            raise DatoInvalido(
                "Para leer PDF instale pypdf (pip install pypdf) o guarde el documento como "
                "texto o Word."
            ) from exc
        return "\n".join(pagina.extract_text() or "" for pagina in PdfReader(str(ruta)).pages)
    raise DatoInvalido(f"Formato no admitido: {sufijo}. Use .txt, .md, .html, .docx o .pdf.")


def fragmentar(texto: str, tipo: str) -> list[tuple[str, str]]:
    """(ubicación, texto). Normas: un fragmento por artículo; el resto, por bloques."""
    texto = texto.replace("\r\n", "\n")
    if tipo == "norma":
        encabezados = list(_ENCABEZADO_ARTICULO.finditer(texto))
        if encabezados:
            partes = []
            for i, m in enumerate(encabezados):
                fin = encabezados[i + 1].start() if i + 1 < len(encabezados) else len(texto)
                cuerpo = texto[m.start() : fin].strip()
                if cuerpo:
                    partes.append((articulo(m.group(1)), cuerpo))
            return partes
    bloques, actual = [], ""
    for parrafo in (p.strip() for p in re.split(r"\n\s*\n|\n", texto)):
        if not parrafo:
            continue
        if actual and len(actual) + len(parrafo) > TAMANO_FRAGMENTO:
            bloques.append(actual)
            actual = parrafo
        else:
            actual = f"{actual}\n{parrafo}" if actual else parrafo
    if actual:
        bloques.append(actual)
    return [(f"§{i}", b) for i, b in enumerate(bloques, start=1)]


def _consulta_fts(texto: str) -> str:
    palabras = [p for p in re.findall(r"\w+", texto.lower()) if len(p) > 2]
    return " OR ".join(f'"{p}"' for p in dict.fromkeys(palabras))


class Corpus:
    def __init__(self, ctx: Contexto) -> None:
        self.ctx = ctx

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    def ingerir(
        self,
        ruta: Path,
        coleccion: str,
        titulo: str,
        tipo: str,
        referencia: str,
        fuente_url: str = "",
        verificado: bool = False,
    ) -> int:
        """Copia el archivo a la carpeta del corpus y lo indexa. Idempotente por huella."""
        ruta = Path(ruta)
        if tipo not in TIPOS:
            raise DatoInvalido(f"Tipo: {', '.join(TIPOS)}.")
        if not coleccion.strip() or not titulo.strip() or not referencia.strip():
            raise DatoInvalido("Colección, título y referencia son obligatorios.")
        if ruta.suffix.lower() not in (".txt", ".md", ".html", ".htm", ".docx", ".pdf"):
            raise DatoInvalido(
                f"Formato no admitido: {ruta.suffix}. Use .txt, .md, .html, .docx o .pdf."
            )
        huella = huella_archivo(ruta)
        existente = self._bd.execute(
            "SELECT id FROM corpus_documentos WHERE huella = ?", (huella,)
        ).fetchone()
        if existente:
            return int(existente["id"])
        texto = extraer_texto(ruta)
        fragmentos = fragmentar(texto, tipo)
        if not fragmentos:
            raise DatoInvalido("El documento no tiene texto legible.")
        destino = self.ctx.config.carpeta_corpus / coleccion / f"{huella[:16]}{ruta.suffix}"
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ruta, destino)
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "INSERT INTO corpus_documentos (coleccion, titulo, tipo, referencia, fuente_url,"
                " ruta, huella, verificado, creado_en) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    coleccion,
                    titulo.strip(),
                    tipo,
                    referencia_de_fuente(referencia),
                    fuente_url,
                    str(destino),
                    huella,
                    int(verificado),
                    self.ctx.ahora_iso(),
                ),
            )
            documento_id = int(cursor.lastrowid)
            self._bd.executemany(
                "INSERT INTO fragmentos (documento_id, ubicacion, texto) VALUES (?,?,?)",
                [(documento_id, u, t) for u, t in fragmentos],
            )
            self.ctx.auditar(
                "CORPUS_INGESTA",
                "corpus",
                documento_id,
                {"titulo": titulo, "fragmentos": len(fragmentos)},
            )
        return documento_id

    def marcar_verificado(self, documento_id: int, verificado: bool = True) -> None:
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE corpus_documentos SET verificado = ? WHERE id = ?",
                (int(verificado), documento_id),
            )
            self.ctx.auditar("CORPUS_VERIFICAR", "corpus", documento_id, {"valor": verificado})

    def buscar(
        self, consulta: str, coleccion: str | None = None, limite: int = 8
    ) -> list[Fragmento]:
        expresion = _consulta_fts(consulta)
        if not expresion:
            return []
        sql = (
            "SELECT f.id, f.documento_id, f.ubicacion, f.texto, d.titulo, d.referencia,"
            " d.coleccion, d.huella, d.verificado, bm25(fragmentos_fts) AS puntaje"
            " FROM fragmentos_fts JOIN fragmentos f ON f.id = fragmentos_fts.rowid"
            " JOIN corpus_documentos d ON d.id = f.documento_id"
            " WHERE fragmentos_fts MATCH ?"
        )
        args: list[object] = [expresion]
        if coleccion:
            sql += " AND d.coleccion = ?"
            args.append(coleccion)
        sql += " ORDER BY puntaje LIMIT ?"
        args.append(limite)
        return [self._fragmento(f) for f in self._bd.execute(sql, args)]

    def fragmento(self, fragmento_id: int) -> Fragmento | None:
        fila = self._bd.execute(
            "SELECT f.id, f.documento_id, f.ubicacion, f.texto, d.titulo, d.referencia,"
            " d.coleccion, d.huella, d.verificado, 0 AS puntaje FROM fragmentos f"
            " JOIN corpus_documentos d ON d.id = f.documento_id WHERE f.id = ?",
            (fragmento_id,),
        ).fetchone()
        return self._fragmento(fila) if fila else None

    def _fragmento(self, f: sqlite3.Row) -> Fragmento:
        return Fragmento(
            f["id"],
            f["documento_id"],
            f["titulo"],
            f["referencia"],
            f["coleccion"],
            f["ubicacion"],
            f["texto"],
            f["huella"],
            bool(f["verificado"]),
            Decimal(str(f["puntaje"])),
        )

    def estado_cita(self, cita: Cita) -> tuple[str, Fragmento | None]:
        """VERIFICADA | EN_CORPUS | ARTICULO_INEXISTENTE | NO_ENCONTRADA, y el fragmento."""
        documentos = self._bd.execute(
            "SELECT id, verificado FROM corpus_documentos WHERE referencia = ?", (cita.referencia,)
        ).fetchall()
        if not documentos:
            return "NO_ENCONTRADA", None
        if cita.articulo is None:
            verificado = any(d["verificado"] for d in documentos)
            return ("VERIFICADA" if verificado else "EN_CORPUS"), None
        for doc in documentos:
            fila = self._bd.execute(
                "SELECT id FROM fragmentos WHERE documento_id = ? AND ubicacion = ?",
                (doc["id"], cita.articulo),
            ).fetchone()
            if fila:
                frag = self.fragmento(fila["id"])
                return ("VERIFICADA" if doc["verificado"] else "EN_CORPUS"), frag
        return "ARTICULO_INEXISTENTE", None

    def colecciones(self) -> list[dict[str, object]]:
        return [
            dict(f)
            for f in self._bd.execute(
                "SELECT coleccion, COUNT(*) AS documentos, SUM(verificado) AS verificados"
                " FROM corpus_documentos GROUP BY coleccion ORDER BY coleccion"
            )
        ]

    def documentos(self, coleccion: str | None = None) -> list[dict[str, object]]:
        sql = "SELECT * FROM corpus_documentos"
        args: tuple[object, ...] = ()
        if coleccion:
            sql += " WHERE coleccion = ?"
            args = (coleccion,)
        return [dict(f) for f in self._bd.execute(sql + " ORDER BY coleccion, titulo", args)]
