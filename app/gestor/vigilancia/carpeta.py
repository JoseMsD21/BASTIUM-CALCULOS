"""Vigilancia de la carpeta del expediente virtual.

El despacho judicial comparte el expediente por un enlace de OneDrive/SharePoint. La forma
estable y sin tokens de vigilarlo es sincronizarlo en el equipo («Agregar acceso directo a
Mis archivos» o «Sincronizar») y apuntar Bastium a esa carpeta local. Cada archivo nuevo o
modificado se copia íntegro a la carpeta del caso con su huella, y su texto se extrae para el
análisis. No se usan credenciales ni se descarga nada de páginas web.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from app.gestor.nucleo.huella import huella_archivo

IGNORAR = {".tmp", ".crdownload", ".partial", ".lnk", ".ini"}


@dataclass(frozen=True)
class ArchivoNuevo:
    relativo: str
    huella: str
    copia: Path


def instantanea(carpeta: Path) -> dict[str, str]:
    """{ruta relativa: huella} de todos los archivos de la carpeta."""
    salida = {}
    for ruta in sorted(carpeta.rglob("*")):
        if (
            ruta.is_file()
            and ruta.suffix.lower() not in IGNORAR
            and not ruta.name.startswith(("~$", "."))
        ):
            salida[ruta.relative_to(carpeta).as_posix()] = huella_archivo(ruta)
    return salida


def revisar(
    carpeta_vigilada: Path, carpeta_caso: Path, anterior: dict[str, str]
) -> tuple[list[ArchivoNuevo], dict[str, str]]:
    """Compara con la instantánea anterior, copia lo nuevo y devuelve la nueva instantánea."""
    if not carpeta_vigilada.is_dir():
        raise FileNotFoundError(f"No se encuentra la carpeta del expediente: {carpeta_vigilada}")
    actual = instantanea(carpeta_vigilada)
    nuevos = []
    destino_base = carpeta_caso / "expediente"
    for relativo, huella in actual.items():
        if anterior.get(relativo) == huella:
            continue
        origen = carpeta_vigilada / relativo
        destino = destino_base / relativo
        if destino.exists() and huella_archivo(destino) != huella:
            destino = destino.with_name(f"{destino.stem}.{huella[:8]}{destino.suffix}")
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origen, destino)
        nuevos.append(ArchivoNuevo(relativo, huella, destino))
    return nuevos, actual


def a_texto(instantanea_: dict[str, str]) -> str:
    return json.dumps(instantanea_, ensure_ascii=False, sort_keys=True)
