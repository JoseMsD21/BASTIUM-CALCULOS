"""Cada sprint de docs/plan/Pendientes.md termina con uno de los 6 estados del flujo
(docs/equipo/FLUJO_DE_TRABAJO.md), con los mismos nombres que las columnas del tablero."""

from pathlib import Path

PENDIENTES = Path(__file__).resolve().parents[2] / "docs" / "plan" / "Pendientes.md"
ESTADOS = (
    "📥 Backlog",
    "📋 Listo",
    "🟡 En progreso",
    "🔍 En revisión",
    "🔵 Bloqueado",
    "✅ Hecho",
)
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


def _titulos() -> list[str]:
    texto = PENDIENTES.read_text(encoding="utf-8")
    return [linea for linea in texto.splitlines() if linea.startswith("## Sprint ")]


def test_cada_sprint_tiene_exactamente_un_estado_valido():
    malos = [t[:110] for t in _titulos() if sum(e in t for e in ESTADOS) != 1]
    assert malos == []


def test_no_quedan_estados_viejos_en_los_titulos():
    malos = [t[:110] for t in _titulos() if any(v in t for v in VIEJOS)]
    assert malos == []


def test_el_indice_repite_el_mismo_estado_que_cada_titulo():
    texto = PENDIENTES.read_text(encoding="utf-8")
    indice = {linea for linea in texto.splitlines() if linea.startswith("- [Sprint ")}
    for titulo in _titulos():
        nombre = titulo[3:]
        assert any(linea.startswith(f"- [{nombre}]") for linea in indice), nombre[:110]
