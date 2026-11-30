"""Generación de documentos del caso: plantilla → contexto → .docx → verificación → registro.

Flujo «como una macro, sin IA»: los datos del caso reemplazan las variables de la plantilla
del proceso. La IA solo interviene, si se pide, para redactar una sección argumentativa
(`seccion_redactada`), y el verificador revisa siempre el resultado.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from bastium.agentes.enrutador import Enrutador
from bastium.casos.servicio import ServicioCasos
from bastium.conocimiento.corpus import Corpus
from bastium.documentos.contexto import construir_contexto
from bastium.documentos.plantillas_base import PLANTILLAS, construir_plantillas
from bastium.documentos.render import renderizar, texto_docx
from bastium.nucleo.errores import NoEncontrado, ReglaIncumplida
from bastium.nucleo.huella import huella_archivo, json_canonico
from bastium.plataforma.bd import transaccion
from bastium.plataforma.contexto import Contexto
from bastium.verificador.servicio import Informe, revisar_argumentos, verificar_texto


def _nombre_seguro(texto: str) -> str:
    return re.sub(r"[^\w.-]+", "_", texto, flags=re.UNICODE).strip("_")[:60]


class ServicioDocumentos:
    def __init__(self, ctx: Contexto, casos: ServicioCasos, corpus: Corpus | None = None,
                 enrutador: Enrutador | None = None) -> None:
        self.ctx = ctx
        self.casos = casos
        self.corpus = corpus
        self.enrutador = enrutador

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    def ruta_plantilla(self, clave: str) -> Path:
        """La copia del despacho manda; si no existe, se crea desde la plantilla base."""
        if clave not in PLANTILLAS:
            raise NoEncontrado(f"No hay plantilla «{clave}». Las disponibles son: "
                               f"{', '.join(sorted(PLANTILLAS))}.")
        carpeta = self.ctx.config.carpeta_plantillas
        ruta = carpeta / f"{clave}.docx"
        if not ruta.exists():
            construir_plantillas(carpeta)
        return ruta

    def sugeridos(self, caso_id: int) -> list[dict[str, Any]]:
        """Documentos de la etapa actual según el catálogo, con su disponibilidad."""
        caso = self.casos.obtener(caso_id)
        etapa = caso["proceso"].etapa(caso["caso"]["etapa"])
        return [{"clave": c, "titulo": PLANTILLAS[c].titulo if c in PLANTILLAS else c,
                 "disponible": c in PLANTILLAS,
                 "requiere_liquidacion": c in PLANTILLAS and PLANTILLAS[c].requiere_liquidacion}
                for c in etapa.documentos]

    def generar(self, caso_id: int, clave: str, extras: dict[str, Any] | None = None,
                hoy: date | None = None) -> dict[str, Any]:
        base = PLANTILLAS.get(clave)
        if base is None:
            raise NoEncontrado(f"No hay plantilla «{clave}».")
        caso = self.casos.obtener(caso_id)
        liquidacion = self.casos.ultima_liquidacion(caso_id)
        if base.requiere_liquidacion and liquidacion is None:
            raise ReglaIncumplida("Este escrito lleva la liquidación: liquide primero el caso.")
        hoy = hoy or self.ctx.reloj.hoy()
        despacho = dict(self.ctx.config.seccion("despacho"))
        contexto = construir_contexto(caso, self.casos.catalogo, despacho, liquidacion, hoy,
                                      extras)
        version = self._bd.execute(
            "SELECT COALESCE(MAX(version), 0) + 1 FROM documentos WHERE caso_id = ? AND "
            "plantilla = ?", (caso_id, clave)).fetchone()[0]
        carpeta = self.ctx.config.carpeta_casos / _nombre_seguro(caso["caso"]["codigo"])
        destino = carpeta / "documentos" / f"{clave}-v{version}.docx"
        renderizar(self.ruta_plantilla(clave), contexto, destino)
        texto = texto_docx(destino)
        fechas_ok = {date.fromisoformat(t["vencimiento"]) for t in caso["terminos"]}
        informe = verificar_texto(texto, contexto, self.corpus, hoy, fechas_ok)
        if not base.revisada_por_despacho:
            informe.agregar("informativa", "plantilla",
                            "Plantilla base de Bastium aún no aprobada por el despacho.")
        if self.corpus is not None and self.enrutador is not None:
            revisar_argumentos(informe, texto, contexto, self.corpus, self.enrutador,
                               redactor=(extras or {}).get("_redactor"), caso_id=caso_id)
        huella = huella_archivo(destino)
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "INSERT INTO documentos (caso_id, plantilla, titulo, version, ruta, huella,"
                " estado, informe_json, creado_en) VALUES (?,?,?,?,?,?,?,?,?)",
                (caso_id, clave, base.titulo, version, str(destino), huella, informe.estado,
                 json_canonico(informe.como_dict()), self.ctx.ahora_iso()))
            documento_id = int(cursor.lastrowid)
            self.ctx.auditar("DOCUMENTO", "caso", caso_id,
                             {"plantilla": clave, "version": version, "huella": huella,
                              "estado": informe.estado})
        return {"id": documento_id, "ruta": destino, "huella": huella, "version": version,
                "estado": informe.estado, "informe": informe.como_dict()}

    def informe(self, documento_id: int) -> dict[str, Any]:
        fila = self._bd.execute("SELECT * FROM documentos WHERE id = ?",
                                (documento_id,)).fetchone()
        if fila is None:
            raise NoEncontrado("El documento no existe.")
        return dict(fila) | {"informe": json.loads(fila["informe_json"] or "{}")}

    def reverificar(self, documento_id: int) -> Informe:
        """Vuelve a verificar un documento que el abogado editó a mano en Word."""
        doc = self.informe(documento_id)
        caso = self.casos.obtener(doc["caso_id"])
        contexto = construir_contexto(caso, self.casos.catalogo,
                                      dict(self.ctx.config.seccion("despacho")),
                                      self.casos.ultima_liquidacion(doc["caso_id"]),
                                      self.ctx.reloj.hoy())
        texto = texto_docx(Path(doc["ruta"]))
        informe = verificar_texto(texto, contexto, self.corpus, self.ctx.reloj.hoy())
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE documentos SET estado = ?, informe_json = ?, huella = ? WHERE id = ?",
                (informe.estado, json_canonico(informe.como_dict()),
                 huella_archivo(Path(doc["ruta"])), documento_id))
        return informe
