"""La IA del gestor trabaja solo en modo local: ningún dato sale hacia un proveedor (ADR-010)."""

import pytest

from app.gestor.agentes.enrutador import Enrutador, SinIA
from app.gestor.agentes.tareas import EXTRAER_DATOS

LLAVES = (
    "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "DASHSCOPE_API_KEY", "OPENAI_API_KEY",
    "TELEGRAM_BOT_TOKEN",
)  # fmt: skip


def test_aunque_haya_llaves_no_se_crea_ningun_proveedor(ctx, monkeypatch):
    for llave in LLAVES:
        monkeypatch.setenv(llave, "llave-de-prueba")
    ctx.config.datos["ia"] = {"bajo": ["anthropic:modelo"], "medio": ["gemini:modelo"]}
    ctx.config.datos["ia.proveedores"] = {"ollama_url": "http://127.0.0.1:11434/v1"}

    enrutador = Enrutador.desde_config(ctx)

    assert enrutador.proveedores == {}
    assert not enrutador.disponible(EXTRAER_DATOS.nivel)
    with pytest.raises(SinIA):
        enrutador.ejecutar(EXTRAER_DATOS, "La señora María Gómez, cédula 52.123.456, demanda.")
    consumo = ctx.conexion.execute("SELECT COUNT(*) FROM consumo_ia").fetchone()[0]
    assert consumo == 0
