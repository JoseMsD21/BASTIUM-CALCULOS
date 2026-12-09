"""Reglas de arquitectura del gestor (`app/gestor/`) que ninguna contribución puede romper."""

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PAQUETE = RAIZ / "app" / "gestor"

PROHIBIDOS = {
    "PySide6", "sqlalchemy", "holidays", "requests", "pandas", "numpy", "docxtpl",
    "matplotlib", "langchain", "torch", "transformers",
}  # fmt: skip
# Sin ninguna salida hacia afuera hasta el Sprint 131, bloque P (cifrado y roles): ni red, ni
# correo, ni IA externa. Cuando se integren esos módulos, esta lista cambia en su propio PR.
RED = {"socket", "ssl", "http", "urllib", "smtplib", "imaplib", "poplib", "ftplib", "telnetlib"}
# Única excepción: la consulta pública por expediente que autorizó el despacho (Sprint 123, P6),
# en estos archivos y nada más (sus pruebas comprueban qué envían).
# Solo arma o separa texto de direcciones, sin abrir conexiones (la web local arma sus enlaces).
RED_INOFENSIVA = {"urllib.parse"}
RED_PERMITIDA = {
    "vigilancia/http.py",
    "vigilancia/rama_judicial.py",
    "vigilancia/enlace_web.py",
}
# Capas: quién puede importar a quién (el núcleo no depende de nada del gestor).
NO_PUEDE_IMPORTAR = {
    "nucleo": (
        "app.gestor.plataforma", "app.gestor.casos", "app.gestor.agentes",
        "app.gestor.conocimiento", "app.gestor.extraccion", "app.gestor.clientes",
    ),
    "plataforma": ("app.gestor.casos", "app.gestor.clientes", "app.gestor.agentes"),
    "agentes": ("app.gestor.casos", "app.gestor.clientes"),
}  # fmt: skip
# Lo único de la aplicación que el gestor usa directamente (una sola pieza por función).
IMPORTS_APP_PERMITIDOS = {"app.core.formato", "app.core.letras", "app.domain.radicado"}
# Puertas únicas: el cálculo entra solo por `motor.py` (ADR-008/009) y los plazos solo por el
# adaptador del calendario único (`nucleo/calendario.py`).
PUERTAS = {
    "motor.py": ("app._version", "app.engine."),
    "calendario.py": ("app.engine.temporal.calendar",),
}


def _modulos(archivo: Path) -> set[str]:
    nombres = set()
    for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Import):
            nombres.update(a.name for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            nombres.add(nodo.module)
    return nombres


def _archivos() -> list[Path]:
    return sorted(p for p in PAQUETE.rglob("*.py") if "__pycache__" not in p.parts)


def test_sin_dependencias_pesadas_ni_prohibidas():
    violaciones = [
        f"{a.relative_to(RAIZ)}: {m}"
        for a in _archivos()
        for m in _modulos(a)
        if m.split(".")[0] in PROHIBIDOS
    ]
    assert violaciones == []


def test_sin_salidas_hacia_afuera():
    violaciones = [
        f"{a.relative_to(RAIZ)}: {m}"
        for a in _archivos()
        for m in _modulos(a)
        if m.split(".")[0] in RED
        and m not in RED_INOFENSIVA
        and a.relative_to(PAQUETE).as_posix() not in RED_PERMITIDA
    ]
    assert violaciones == []


def test_capas_respetadas():
    violaciones = []
    for capa, prohibidos in NO_PUEDE_IMPORTAR.items():
        for archivo in (PAQUETE / capa).rglob("*.py"):
            violaciones += [
                f"{archivo.relative_to(RAIZ)} importa {m}"
                for m in _modulos(archivo)
                if m.startswith(prohibidos)
            ]
    assert violaciones == []


def test_solo_usa_piezas_permitidas_de_la_aplicacion():
    violaciones = [
        f"{a.relative_to(RAIZ)} importa {m}"
        for a in _archivos()
        for m in _modulos(a)
        if m.startswith("app.")
        and not m.startswith("app.gestor")
        and m not in IMPORTS_APP_PERMITIDOS
        and not m.startswith(PUERTAS.get(a.name, ()))
    ]
    assert violaciones == []
