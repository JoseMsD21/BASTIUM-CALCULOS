"""Fixtures del gestor: base en memoria y reloj fijo (lunes 30 de noviembre de 2026)."""

from datetime import datetime

import pytest

from app.gestor.nucleo.reloj import RelojFijo
from app.gestor.plataforma.bd import conectar, migrar
from app.gestor.plataforma.config import cargar_config
from app.gestor.plataforma.contexto import Contexto


@pytest.fixture
def ctx(tmp_path):
    conexion = conectar(":memory:")
    migrar(conexion)
    config = cargar_config(tmp_path / "datos")
    contexto = Contexto(
        conexion=conexion, config=config, reloj=RelojFijo(datetime(2026, 11, 30, 9, 0))
    )
    yield contexto
    conexion.close()
