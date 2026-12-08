"""Estados de los sprints (docs/equipo/FLUJO_DE_TRABAJO.md).

docs/plan/Pendientes.md tiene solo sprints activos, cada uno con uno de los 5 estados del
tablero. Al terminar, el sprint se mueve completo a docs/plan/Sprints-Terminados.md, donde
todos llevan "✅ Hecho". En los dos archivos el índice repite el título de cada sprint."""

from pathlib import Path

import pytest

PLAN = Path(__file__).resolve().parents[2] / "docs" / "plan"
PENDIENTES = PLAN / "Pendientes.md"
TERMINADOS = PLAN / "Sprints-Terminados.md"
ESTADOS_ACTIVOS = (
    "📥 Backlog",
    "📋 Listo",
    "🟡 En progreso",
    "🔍 En revisión",
    "🔵 Bloqueado",
)
HECHO = "✅ Hecho"
VIEJOS = (
    "⚠️",
    "🔴",
    "🟠",
    "Completado",
    "Parcial",
    "Pendiente de confirmación",
    "Planificado",
    "En proceso",
    "📋 Pendiente",
)


def _titulos(archivo: Path) -> list[str]:
    texto = archivo.read_text(encoding="utf-8")
    return [linea for linea in texto.splitlines() if linea.startswith("## Sprint ")]


def test_pendientes_solo_tiene_sprints_activos_con_un_estado_valido():
    malos = [
        t[:110]
        for t in _titulos(PENDIENTES)
        if sum(e in t for e in ESTADOS_ACTIVOS) != 1 or HECHO in t
    ]
    assert malos == []


def test_sprints_terminados_solo_tiene_sprints_hechos():
    titulos = _titulos(TERMINADOS)
    assert titulos
    malos = [t[:110] for t in titulos if HECHO not in t or any(e in t for e in ESTADOS_ACTIVOS)]
    assert malos == []


def test_un_sprint_no_esta_en_los_dos_archivos():
    def numeros(archivo: Path) -> set[str]:
        return {t.split(" — ")[0] for t in _titulos(archivo)}

    assert numeros(PENDIENTES) & numeros(TERMINADOS) == set()


@pytest.mark.parametrize("archivo", [PENDIENTES, TERMINADOS], ids=lambda a: a.name)
def test_no_quedan_estados_viejos_en_los_titulos(archivo):
    malos = [t[:110] for t in _titulos(archivo) if any(v in t for v in VIEJOS)]
    assert malos == []


@pytest.mark.parametrize("archivo", [PENDIENTES, TERMINADOS], ids=lambda a: a.name)
def test_el_indice_repite_el_mismo_titulo_de_cada_sprint(archivo):
    texto = archivo.read_text(encoding="utf-8")
    indice = {linea for linea in texto.splitlines() if linea.startswith("- [Sprint ")}
    for titulo in _titulos(archivo):
        nombre = titulo[3:]
        assert any(linea.startswith(f"- [{nombre}]") for linea in indice), nombre[:110]
