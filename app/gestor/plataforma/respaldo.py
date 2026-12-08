"""Respaldo en caliente de la base y de las carpetas de casos, con manifiesto de huellas.

Usa la API de respaldo de SQLite (copia consistente aunque la aplicación esté abierta). Hoy el
respaldo NO va cifrado: depende del cifrado de disco del equipo o del disco externo (BitLocker,
FileVault, LUKS). El ADR-009 exige respaldos diarios cifrados: queda pendiente del Sprint 131,
bloque P, antes de que el gestor guarde datos reales.
"""

from __future__ import annotations

import json
import sqlite3
import zipfile
from pathlib import Path

from app.gestor.nucleo.huella import huella_archivo
from app.gestor.nucleo.reloj import Reloj


def respaldar(
    conexion: sqlite3.Connection, carpeta_datos: Path, destino: Path, reloj: Reloj
) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    sello = reloj.ahora().strftime("%Y%m%d-%H%M%S")
    copia_bd = destino / f"bastium_gestor-{sello}.db"
    with sqlite3.connect(copia_bd) as copia:
        conexion.backup(copia)
    copia.close()
    archivo = destino / f"bastium-respaldo-{sello}.zip"
    manifiesto: dict[str, str] = {}
    with zipfile.ZipFile(archivo, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(copia_bd, "bastium_gestor.db")
        manifiesto["bastium_gestor.db"] = huella_archivo(copia_bd)
        for sub in ("casos", "corpus", "plantillas"):
            base = carpeta_datos / sub
            if not base.exists():
                continue
            for ruta in sorted(p for p in base.rglob("*") if p.is_file()):
                nombre = f"{sub}/{ruta.relative_to(base).as_posix()}"
                zf.write(ruta, nombre)
                manifiesto[nombre] = huella_archivo(ruta)
        zf.writestr("MANIFIESTO.json", json.dumps(manifiesto, indent=2, ensure_ascii=False))
    copia_bd.unlink()
    return archivo


def verificar_respaldo(archivo: Path) -> list[str]:
    """Lista de archivos cuya huella no coincide con el manifiesto (vacía = íntegro)."""
    import hashlib

    errores = []
    with zipfile.ZipFile(archivo) as zf:
        manifiesto = json.loads(zf.read("MANIFIESTO.json"))
        for nombre, esperada in manifiesto.items():
            if hashlib.sha256(zf.read(nombre)).hexdigest() != esperada:
                errores.append(nombre)
    return errores
