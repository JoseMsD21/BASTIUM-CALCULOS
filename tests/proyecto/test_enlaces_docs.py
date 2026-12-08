"""Los enlaces entre documentos (archivos y anclas) no pueden quedar rotos.

Revisa todos los .md versionados, salvo los planes históricos de `docs/historico/superpowers/`,
que se conservan tal como se escribieron. Se ignora el código en línea (`...`), porque ahí los
corchetes y paréntesis no son enlaces.
"""

import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

RAIZ = Path(__file__).resolve().parents[2]
EXCLUIDOS = ("docs/historico/superpowers/",)


def _slug(titulo: str) -> str:
    titulo = re.sub(r"[^\w\- ]", "", titulo.strip().lower(), flags=re.UNICODE)
    return titulo.replace(" ", "-")


def _anclas(archivo: Path, cache: dict) -> set[str]:
    if archivo not in cache:
        texto = archivo.read_text(encoding="utf-8")
        cache[archivo] = {_slug(t) for t in re.findall(r"^#+\s+(.*)$", texto, re.MULTILINE)}
    return cache[archivo]


def _documentos() -> list[str]:
    if shutil.which("git") is None or not (RAIZ / ".git").exists():
        pytest.skip("sin git: no se puede saber qué documentos están versionados")
    salida = subprocess.run(
        ["git", "ls-files", "*.md"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout
    return [
        f for f in salida.splitlines() if f and (RAIZ / f).exists() and not f.startswith(EXCLUIDOS)
    ]


def enlaces_rotos(documentos: list[str]) -> list[str]:
    rotos, memo = [], {}
    for doc in documentos:
        origen = RAIZ / doc
        texto = re.sub(r"`[^`\n]*`", "", origen.read_text(encoding="utf-8"))
        for m in re.finditer(r"\]\(([^)\s]+)\)", texto):
            url = m.group(1)
            if re.match(r"^[a-z]+:", url):
                continue  # http:, https:, mailto:
            ruta, _, ancla = url.partition("#")
            destino = (origen.parent / unquote(ruta)).resolve() if ruta else origen
            if ruta and not destino.exists():
                rotos.append(f"{doc}: {url} (no existe)")
            elif ancla and destino.suffix == ".md" and ancla.lower() not in _anclas(destino, memo):
                rotos.append(f"{doc}: {url} (no existe el título)")
    return rotos


def test_no_hay_enlaces_rotos_en_la_documentacion():
    rotos = enlaces_rotos(_documentos())
    assert not rotos, "Enlaces rotos:\n" + "\n".join(rotos)
