"""Guardianes del orden de carpetas del repositorio.

Si una de estas pruebas falla, no la "arregles" agregando excepciones sin pensar: revisa
`CONTRIBUTING.md` (secciones "Dónde va cada prueba" y "Dónde va cada archivo"). Cambiar las
listas de abajo es válido cuando el cambio de estructura es intencional y queda documentado en
el mismo PR.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
TESTS = RAIZ / "tests"

# Carpetas de tests/ que no reflejan una carpeta del código.
CARPETAS_SIN_ESPEJO = {"casos", "proyecto"}
# Paquetes de código fuera de app/ que también tienen pruebas espejo.
PAQUETES_FUERA_DE_APP = {"config", "database", "scripts"}
# Archivos permitidos en tests/ además de test_*.py.
ARCHIVOS_DE_APOYO = {"conftest.py", "ayudas.py"}

RAIZ_PERMITIDA = {
    # carpetas
    ".github", ".vscode", "app", "config", "database", "docs", "exports", "instalador", "logs",
    "resources", "scripts", "tests",
    # archivos
    ".gitignore", "BASTIUM.pyw", "CHANGELOG.md", "CONTRIBUTING.md", "Iniciar BASTIUM.bat",
    "Instalar BASTIUM.bat", "LICENSE", "README.md", "main.py", "pyproject.toml", "pytest.ini",
    "requirements-app.txt", "requirements.txt",
}  # fmt: skip

DOCS_PERMITIDO = {
    "README.md", "SECURITY.md", "arquitectura", "datos", "despacho", "equipo", "historico",
    "identidad", "plan", "producto", "usuario",
}  # fmt: skip


def _carpetas_de_pruebas() -> list[Path]:
    return sorted(
        p
        for p in TESTS.rglob("*")
        if p.is_dir() and "__pycache__" not in p.parts and any(p.glob("*.py"))
    )


def _archivos_versionados() -> list[str]:
    if shutil.which("git") is None or not (RAIZ / ".git").exists():
        pytest.skip("sin git: no se puede saber qué archivos están versionados")
    salida = subprocess.run(
        ["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout
    return [linea for linea in salida.splitlines() if linea]


def _tiene_espejo(relativa: Path) -> bool:
    if relativa.parts[0] in PAQUETES_FUERA_DE_APP:
        base = RAIZ / relativa
    else:
        base = RAIZ / "app" / relativa
    # Una carpeta de pruebas refleja una carpeta del código, o un módulo grande partido en varios
    # archivos de prueba (tests/views/obligaciones/ ↔ app/views/obligaciones.py).
    return base.is_dir() or base.with_suffix(".py").is_file()


def test_cada_carpeta_de_pruebas_refleja_una_del_codigo():
    huerfanas = []
    for carpeta in _carpetas_de_pruebas():
        relativa = carpeta.relative_to(TESTS)
        if not relativa.parts or relativa.parts[0] in CARPETAS_SIN_ESPEJO:
            continue
        if not _tiene_espejo(relativa):
            huerfanas.append(relativa.as_posix())
    assert not huerfanas, (
        "Carpetas de tests/ sin su par en el código (app/, config/, database/ o scripts/). "
        f"Mueve las pruebas junto al espejo de lo que prueban: {huerfanas}"
    )


def test_tests_solo_tiene_pruebas_y_archivos_de_apoyo():
    sobrantes = [
        p.relative_to(RAIZ).as_posix()
        for p in TESTS.rglob("*.py")
        if "__pycache__" not in p.parts
        and not p.name.startswith("test_")
        and p.name not in ARCHIVOS_DE_APOYO
    ]
    assert not sobrantes, (
        "En tests/ solo van test_*.py, conftest.py y ayudas.py (sin __init__.py: pytest usa "
        f"--import-mode=importlib): {sobrantes}"
    )


def test_no_hay_pruebas_sueltas_en_la_raiz_de_tests():
    sueltas = [p.name for p in TESTS.glob("test_*.py")]
    assert not sueltas, f"Cada prueba va en la carpeta espejo de lo que prueba: {sueltas}"


def test_la_raiz_del_repositorio_solo_tiene_lo_permitido():
    nuevos = sorted({f.split("/")[0] for f in _archivos_versionados()} - RAIZ_PERMITIDA)
    assert not nuevos, (
        "Archivos o carpetas nuevos en la raíz del repositorio. Si de verdad van ahí, agrégalos a "
        f"RAIZ_PERMITIDA y a 'Dónde va cada archivo' en CONTRIBUTING.md: {nuevos}"
    )


def test_docs_solo_tiene_sus_carpetas_tematicas():
    nuevos = sorted(
        {f.split("/")[1] for f in _archivos_versionados() if f.startswith("docs/")}
        - DOCS_PERMITIDO
    )
    assert not nuevos, (
        "Todo documento va en una de las carpetas de docs/ (ver docs/README.md). Si hace falta "
        f"una carpeta nueva, agrégala a DOCS_PERMITIDO y al índice de docs/README.md: {nuevos}"
    )
