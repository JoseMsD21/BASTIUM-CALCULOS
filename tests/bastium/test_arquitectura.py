"""Reglas de arquitectura de la suite `bastium/` que ninguna contribución puede romper."""

import ast
import importlib.util
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PAQUETE = RAIZ / "bastium"

_spec = importlib.util.spec_from_file_location(
    "detector_float", RAIZ / "tests" / "architecture" / "test_sin_float_en_el_motor.py")
_detector = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_detector)

PROHIBIDOS = {"PySide6", "sqlalchemy", "holidays", "requests", "pandas", "numpy", "docxtpl",
              "matplotlib", "langchain", "torch", "transformers"}
# Capas: quién puede importar a quién (núcleo no depende de nada de la suite).
NO_PUEDE_IMPORTAR = {
    "nucleo": ("bastium.plataforma", "bastium.casos", "bastium.web", "bastium.agentes",
               "bastium.vigilancia", "bastium.documentos", "bastium.conocimiento"),
    "plataforma": ("bastium.casos", "bastium.web", "bastium.vigilancia", "bastium.documentos"),
    "agentes": ("bastium.casos", "bastium.web", "bastium.vigilancia", "bastium.documentos"),
    "casos": ("bastium.web", "bastium.vigilancia", "bastium.documentos"),
}
# Única puerta al motor de cálculo (ADR-008/009); radicado y formato son dominio puro.
IMPORTS_APP_PERMITIDOS = {"app.core.formato", "app.domain.radicado"}


def _modulos(archivo: Path) -> set[str]:
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    nombres = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            nombres.update(a.name for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            nombres.add(nodo.module)
    return nombres


def _archivos() -> list[Path]:
    return sorted(PAQUETE.rglob("*.py"))


def test_sin_dependencias_pesadas_ni_prohibidas():
    violaciones = [f"{a.relative_to(RAIZ)}: {m}" for a in _archivos() for m in _modulos(a)
                   if m.split(".")[0] in PROHIBIDOS]
    assert violaciones == []


def test_capas_respetadas():
    violaciones = []
    for capa, prohibidos in NO_PUEDE_IMPORTAR.items():
        for archivo in (PAQUETE / capa).rglob("*.py"):
            for m in _modulos(archivo):
                if m.startswith(prohibidos):
                    violaciones.append(f"{archivo.relative_to(RAIZ)} importa {m}")
    assert violaciones == []


def test_el_calculo_solo_entra_por_motor():
    violaciones = []
    for archivo in _archivos():
        if archivo.name == "motor.py" and archivo.parent == PAQUETE:
            continue
        for m in _modulos(archivo):
            if m.startswith("app.") and m not in IMPORTS_APP_PERMITIDOS:
                violaciones.append(f"{archivo.relative_to(RAIZ)} importa {m}")
    assert violaciones == []


def test_cero_float_fuera_del_orquestador_de_ia():
    """La temperatura de los modelos es lo único decimal binario admitido (no es dinero)."""
    violaciones = []
    for archivo in _archivos():
        if "agentes" in archivo.parts:
            continue
        violaciones += _detector.hallazgos_de_float(archivo.read_text(encoding="utf-8"),
                                                     str(archivo.relative_to(RAIZ)))
    assert violaciones == []


def test_plantillas_web_sin_recursos_externos_ni_estilos_en_linea():
    for plantilla in (PAQUETE / "web" / "plantillas").glob("*.html"):
        texto = plantilla.read_text(encoding="utf-8")
        assert not re.search(r"(src|href)=\"https?://", texto), plantilla.name
        assert "style=" not in texto and "<style" not in texto, plantilla.name
        assert "<script>" not in texto and "onclick=" not in texto, plantilla.name


def test_lineas_de_maximo_99_caracteres():
    largas = [f"{a.relative_to(RAIZ)}:{n}" for a in _archivos()
              for n, linea in enumerate(a.read_text(encoding="utf-8").splitlines(), 1)
              if len(linea) > 99]
    assert largas == []
