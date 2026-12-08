"""Anexos del caso en orden cronológico y línea de tiempo del expediente.

Cada archivo subido se guarda intacto en `casos/<código>/anexos/` con su huella, se extrae su
texto, se sugiere su fecha y su categoría (el abogado confirma) y se numera por fecha:
Anexo 1 es el documento más antiguo. La línea de tiempo une hechos, anexos, abonos,
actuaciones, términos y liquidaciones en una sola vista ordenada.
"""

from __future__ import annotations

import re
import shutil
import sqlite3
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from app.gestor.casos.dominio import leer_fecha
from app.gestor.casos.servicio import ServicioCasos
from app.gestor.conocimiento.corpus import extraer_texto
from app.gestor.extraccion import pre_extractor
from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado
from app.gestor.nucleo.huella import huella_archivo
from app.gestor.nucleo.texto import fechas_en, normalizar
from app.gestor.plataforma.bd import transaccion
from app.gestor.plataforma.contexto import Contexto

CATEGORIAS = {
    "titulo_ejecutivo": "Título ejecutivo",
    "prueba_documental": "Prueba documental",
    "recibo_abono": "Recibo o comprobante de pago",
    "registro_civil": "Registro civil",
    "historia_clinica": "Historia clínica",
    "poder": "Poder",
    "notificacion": "Notificación",
    "providencia": "Providencia judicial",
    "identificacion": "Documento de identidad",
    "contrato": "Contrato",
    "otro": "Otro",
}
_PISTAS = (
    ("registro_civil", r"registro civil"),
    ("historia_clinica", r"historia clinica|epicrisis|formula medica|orden medica"),
    ("recibo_abono", r"recibo|consignacion|comprobante|transferencia|pago recibido"),
    ("poder", r"\bpoder\b|otorgo poder|confiero poder"),
    (
        "titulo_ejecutivo",
        r"acta de conciliacion|pagare|letra de cambio|sentencia que fija|"
        r"titulo ejecutivo|cheque",
    ),
    ("providencia", r"\bauto\b|providencia|sentencia|juzgado .* resuelve"),
    ("notificacion", r"notificacion|citatorio|aviso judicial"),
    ("contrato", r"contrato"),
    ("identificacion", r"cedula de ciudadania|tarjeta de identidad"),
)
_FECHA_NOMBRE = re.compile(r"(\d{4})[-_.]?(\d{2})[-_.]?(\d{2})|(\d{2})[-_.](\d{2})[-_.](\d{4})")
EXTENSIONES = {".pdf", ".docx", ".txt", ".md", ".jpg", ".jpeg", ".png", ".xlsx", ".html", ".eml"}
MAXIMO_BYTES = 50 * 1024 * 1024


@dataclass(frozen=True)
class Sugerencia:
    fecha: date | None
    categoria: str
    abono: str | None  # monto sugerido si parece un recibo de pago


def _slug(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normalizar(texto)).strip("-")[:40] or "anexo"


def _texto_seguro(ruta: Path) -> str:
    """Texto extraíble del anexo; vacío si el formato no lo permite (imagen, PDF escaneado)."""
    if ruta.suffix.lower() not in {".pdf", ".docx", ".txt", ".md", ".html"}:
        return ""
    try:
        return extraer_texto(ruta)
    except (DatoInvalido, OSError, KeyError, ValueError, zipfile.BadZipFile):
        return ""


def sugerir(nombre: str, texto: str) -> Sugerencia:
    """Fecha (del nombre o del texto) y categoría probables. El abogado confirma."""
    fecha = None
    if m := _FECHA_NOMBRE.search(nombre):
        try:
            fecha = (
                date(int(m[1]), int(m[2]), int(m[3]))
                if m[1]
                else date(int(m[6]), int(m[5]), int(m[4]))
            )
        except ValueError:
            fecha = None
    if fecha is None:
        validas = [f for f, *_ in fechas_en(texto[:4000]) if f is not None]
        fecha = validas[0] if validas else None
    base = normalizar(f"{nombre} {texto[:3000]}")
    categoria = next((c for c, patron in _PISTAS if re.search(patron, base)), "prueba_documental")
    abono = None
    if categoria == "recibo_abono":
        montos = sorted(pre_extractor.montos(pre_extractor.extraer(texto[:3000])), reverse=True)
        abono = format(montos[0], "f") if montos else None
    return Sugerencia(fecha, categoria, abono)


class ServicioAnexos:
    def __init__(self, ctx: Contexto, casos: ServicioCasos) -> None:
        self.ctx = ctx
        self.casos = casos

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    def subir(
        self,
        caso_id: int,
        archivo: Path,
        nombre_original: str,
        *,
        categoria: str | None = None,
        titulo: str = "",
        fecha_documento: str | None = None,
        descripcion: str = "",
        hecho_id: int | None = None,
    ) -> dict[str, Any]:
        """Guarda el anexo (idempotente por huella) y devuelve su ficha y la sugerencia."""
        caso = self.casos.obtener(caso_id)["caso"]
        archivo = Path(archivo)
        extension = Path(nombre_original).suffix.lower()
        if extension not in EXTENSIONES:
            raise DatoInvalido(
                f"Formato no admitido ({extension}). Use: {', '.join(sorted(EXTENSIONES))}."
            )
        if archivo.stat().st_size > MAXIMO_BYTES:
            raise DatoInvalido("El archivo supera 50 MB: divídalo o comprímalo.")
        if categoria is not None and categoria not in CATEGORIAS:
            raise DatoInvalido(f"Categoría: {', '.join(CATEGORIAS)}.")
        huella = huella_archivo(archivo)
        existente = self._bd.execute(
            "SELECT id FROM anexos WHERE caso_id = ? AND huella = ?", (caso_id, huella)
        ).fetchone()
        if existente:
            return self.obtener(int(existente["id"])) | {"repetido": True}
        carpeta = self.ctx.config.carpeta_casos / caso["codigo"] / "anexos"
        carpeta.mkdir(parents=True, exist_ok=True)
        temporal = carpeta / f".{huella}{extension}"
        shutil.copyfile(archivo, temporal)
        texto = _texto_seguro(temporal)
        sugerencia = sugerir(nombre_original, texto)
        fecha = (
            leer_fecha(fecha_documento).isoformat()
            if fecha_documento
            else (sugerencia.fecha.isoformat() if sugerencia.fecha else None)
        )
        destino = temporal.with_name(
            f"{fecha or 'sin-fecha'}_{_slug(titulo or nombre_original)}_{huella[:8]}{extension}"
        )
        temporal.replace(destino)
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "INSERT INTO anexos (caso_id, fecha_documento, fecha_sugerida, categoria, titulo,"
                " descripcion, nombre_original, ruta, huella, hecho_id, texto, creado_en)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    caso_id,
                    fecha,
                    int(fecha_documento is None and fecha is not None),
                    categoria or sugerencia.categoria,
                    (titulo or Path(nombre_original).stem.replace("_", " ")).strip()[:120],
                    descripcion,
                    nombre_original,
                    str(destino),
                    huella,
                    hecho_id,
                    texto[:200_000],
                    self.ctx.ahora_iso(),
                ),
            )
            anexo_id = int(cursor.lastrowid)
            self.reordenar(caso_id)
            self.ctx.auditar("ANEXO", "caso", caso_id, {"anexo": anexo_id, "huella": huella})
            self.ctx.publicar("caso.anexo", {"caso_id": caso_id, "anexo_id": anexo_id})
        return self.obtener(anexo_id) | {"repetido": False, "abono_sugerido": sugerencia.abono}

    def obtener(self, anexo_id: int) -> dict[str, Any]:
        fila = self._bd.execute("SELECT * FROM anexos WHERE id = ?", (anexo_id,)).fetchone()
        if fila is None:
            raise NoEncontrado("El anexo no existe.")
        return dict(fila)

    def listar(self, caso_id: int) -> list[dict[str, Any]]:
        return [
            dict(f)
            for f in self._bd.execute(
                "SELECT id, orden, fecha_documento, fecha_sugerida, categoria, titulo,"
                " descripcion, nombre_original, ruta, huella, hecho_id FROM anexos"
                " WHERE caso_id = ? ORDER BY orden",
                (caso_id,),
            )
        ]

    def reordenar(self, caso_id: int) -> None:
        """Anexo 1 = el más antiguo; los que no tienen fecha van al final."""
        filas = self._bd.execute(
            "SELECT id FROM anexos WHERE caso_id = ? ORDER BY fecha_documento IS NULL,"
            " fecha_documento, id",
            (caso_id,),
        ).fetchall()
        self._bd.executemany(
            "UPDATE anexos SET orden = ? WHERE id = ?",
            [(n, f["id"]) for n, f in enumerate(filas, 1)],
        )

    def actualizar(
        self,
        anexo_id: int,
        *,
        fecha_documento: str | None = None,
        categoria: str | None = None,
        titulo: str | None = None,
        hecho_id: int | None = None,
    ) -> None:
        anexo = self.obtener(anexo_id)
        cambios: dict[str, Any] = {}
        if fecha_documento:
            cambios["fecha_documento"] = leer_fecha(fecha_documento).isoformat()
            cambios["fecha_sugerida"] = 0
        if categoria:
            if categoria not in CATEGORIAS:
                raise DatoInvalido(f"Categoría: {', '.join(CATEGORIAS)}.")
            cambios["categoria"] = categoria
        if titulo:
            cambios["titulo"] = titulo.strip()[:120]
        if hecho_id is not None:
            hecho = self._bd.execute(
                "SELECT caso_id FROM hechos WHERE id = ?", (hecho_id,)
            ).fetchone()
            if hecho is None or hecho["caso_id"] != anexo["caso_id"]:
                raise DatoInvalido("El hecho no pertenece a este caso.")
            cambios["hecho_id"] = hecho_id
        if not cambios:
            return
        with transaccion(self._bd):
            asignaciones = ", ".join(f"{k} = ?" for k in cambios)
            self._bd.execute(
                f"UPDATE anexos SET {asignaciones} WHERE id = ?", (*cambios.values(), anexo_id)
            )
            self.reordenar(anexo["caso_id"])
            self.ctx.auditar(
                "ANEXO_EDITAR",
                "caso",
                anexo["caso_id"],
                {"anexo": anexo_id, "campos": sorted(cambios)},
            )

    def linea_de_tiempo(self, caso_id: int) -> list[dict[str, Any]]:
        """Todo lo que pasó en el caso, en orden de fecha (lo que no tiene fecha, al final)."""
        caso = self.casos.obtener(caso_id)
        eventos: list[dict[str, Any]] = []
        for h in caso["hechos"]:
            eventos.append(
                {
                    "fecha": h["fecha_hecho"],
                    "tipo": "hecho",
                    "texto": h["texto"],
                    "detalle": f"Hecho {h['orden']}",
                }
            )
        for a in caso["anexos"]:
            eventos.append(
                {
                    "fecha": a["fecha_documento"],
                    "tipo": "anexo",
                    "texto": a["titulo"],
                    "detalle": f"Anexo {a['orden']} · {CATEGORIAS[a['categoria']]}",
                }
            )
        for ab in caso["abonos"]:
            eventos.append(
                {
                    "fecha": ab["fecha"],
                    "tipo": "abono",
                    "texto": ab["referencia"],
                    "detalle": ab["monto"],
                }
            )
        for act in caso["actuaciones"]:
            if act["estado"] != "descartada":
                eventos.append(
                    {
                        "fecha": act["fecha"],
                        "tipo": "actuacion",
                        "texto": act["descripcion"],
                        "detalle": act["estado"],
                    }
                )
        for t in caso["terminos"]:
            if t["estado"] == "abierto":
                eventos.append(
                    {
                        "fecha": t["vencimiento"],
                        "tipo": "vencimiento",
                        "texto": t["descripcion"],
                        "detalle": t["norma"],
                    }
                )
        for liq in caso["liquidaciones"]:
            eventos.append(
                {
                    "fecha": liq["creado_en"][:10],
                    "tipo": "liquidacion",
                    "texto": f"Liquidación ({liq['tipo']})",
                    "detalle": liq["huella"][:12],
                }
            )
        return sorted(eventos, key=lambda e: (e["fecha"] is None, e["fecha"] or "", e["tipo"]))
