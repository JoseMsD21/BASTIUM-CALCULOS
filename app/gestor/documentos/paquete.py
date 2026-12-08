"""Paquete de evidencia de cada escrito: el .docx editable, su PDF (si hay LibreOffice), la
liquidación en JSON y CSV, el informe de verificación y un manifiesto con las huellas.

Sirve para que un perito, un juez o un auditor reproduzca y compruebe todo sin Bastium. El
PDF se produce con LibreOffice en modo sin pantalla porque es el único conversor gratuito
que respeta el formato del .docx; si no está instalado, el paquete lo dice y sigue.
"""

from __future__ import annotations

import csv
import io
import json
import os
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any

from app.gestor.nucleo.huella import huella_bytes

FECHA_ZIP = (2026, 1, 1, 0, 0, 0)
RUTAS_WINDOWS = (
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
)


def libreoffice() -> str | None:
    if ruta := shutil.which("soffice") or shutil.which("libreoffice"):
        return ruta
    return next((r for r in RUTAS_WINDOWS if os.path.exists(r)), None)


def a_pdf(docx: Path, segundos: int = 120) -> Path | None:
    """Convierte con LibreOffice sin pantalla. Devuelve None si no está disponible."""
    soffice = libreoffice()
    if soffice is None:
        return None
    try:
        subprocess.run(
            [
                soffice,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(docx.parent),
                str(docx),
            ],
            check=True,
            timeout=segundos,
            capture_output=True,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    pdf = docx.with_suffix(".pdf")
    return pdf if pdf.exists() else None


def _csv_liquidacion(resultado: dict[str, Any]) -> bytes:
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=";")
    escritor.writerow(
        [
            "fecha",
            "concepto",
            "capital_base",
            "tasa_anual_pct",
            "interes_tramo",
            "abono",
            "saldo_capital",
            "saldo_intereses",
            "saldo_costas",
            "saldo_total",
        ]
    )
    for f in resultado.get("filas", []):
        escritor.writerow(
            [
                f["fecha"],
                f["concepto"],
                f["capital_base"],
                f["tasa_anual_pct"],
                f["interes_periodo"],
                f["abono"],
                f["saldo_capital"],
                f["saldo_intereses"],
                f["saldo_costas"],
                f["saldo_total"],
            ]
        )
    return salida.getvalue().encode("utf-8-sig")


def armar(
    docx: Path,
    informe: dict[str, Any],
    liquidacion: dict[str, Any] | None,
    adversarial: list[dict[str, Any]] | None = None,
    convertir_pdf: bool = True,
) -> Path:
    """Crea `<documento>-paquete.zip` junto al .docx y devuelve su ruta."""
    archivos: dict[str, bytes] = {docx.name: docx.read_bytes()}
    notas = []
    if convertir_pdf:
        pdf = a_pdf(docx)
        if pdf:
            archivos[pdf.name] = pdf.read_bytes()
        else:
            notas.append("PDF no generado: instale LibreOffice para obtenerlo automáticamente.")
    archivos["verificacion.json"] = json.dumps(informe, ensure_ascii=False, indent=2).encode(
        "utf-8"
    )
    if adversarial:
        archivos["blindaje.json"] = json.dumps(adversarial, ensure_ascii=False, indent=2).encode(
            "utf-8"
        )
    if liquidacion:
        archivos["liquidacion.json"] = json.dumps(
            liquidacion["resultado"], ensure_ascii=False, indent=2
        ).encode("utf-8")
        archivos["tramos.csv"] = _csv_liquidacion(liquidacion["resultado"])
    lineas = [
        "MANIFIESTO DE EVIDENCIA · BASTIUM",
        "",
        "Cada huella SHA-256 prueba que el archivo no cambió desde que se generó.",
        "No prueba autoría ni fecha cierta (para eso, sello de tiempo RFC 3161).",
        "",
    ]
    lineas += [f"{huella_bytes(contenido)}  {nombre}" for nombre, contenido in archivos.items()]
    if liquidacion:
        lineas += ["", f"Huella de la liquidación (contenido canónico): {liquidacion['huella']}"]
    lineas += ["", *notas]
    archivos["MANIFIESTO.txt"] = "\n".join(lineas).encode("utf-8")
    destino = docx.with_name(f"{docx.stem}-paquete.zip")
    with zipfile.ZipFile(destino, "w") as zf:
        for nombre, contenido in archivos.items():
            info = zipfile.ZipInfo(nombre, date_time=FECHA_ZIP)
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, contenido)
    return destino
