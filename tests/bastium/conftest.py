"""Fixtures del gestor: base en memoria, reloj fijo (lunes 30 de noviembre de 2026)."""

from datetime import datetime

import pytest

from bastium.casos.catalogo import cargar_catalogo
from bastium.casos.servicio import ServicioCasos
from bastium.clientes.servicio import ServicioClientes
from bastium.nucleo.reloj import RelojFijo
from bastium.plataforma.bd import conectar, migrar
from bastium.plataforma.config import cargar_config
from bastium.plataforma.contexto import Contexto


APODERADO = {"abogado": "Sebastián Prueba", "abogado_documento": "1.075.000.111",
             "tarjeta_profesional": "123.456", "correo": "litigio@bastium.co",
             "abogado_genero": "M"}


@pytest.fixture
def ctx(tmp_path):
    conexion = conectar(":memory:")
    migrar(conexion)
    config = cargar_config(tmp_path / "datos")
    config.datos["despacho"].update(APODERADO)
    contexto = Contexto(conexion=conexion, config=config,
                        reloj=RelojFijo(datetime(2026, 11, 30, 9, 0)))
    yield contexto
    conexion.close()


@pytest.fixture
def catalogo():
    return cargar_catalogo()


@pytest.fixture
def casos(ctx, catalogo):
    return ServicioCasos(ctx, catalogo)


@pytest.fixture
def clientes(ctx, catalogo):
    return ServicioClientes(ctx, catalogo)


@pytest.fixture
def caso_alimentos(casos, clientes):
    """Caso de ejecutivo de alimentos con la madre como cliente demandante."""
    cliente = clientes.crear("María Fernanda Gómez Ruiz", "52.123.456", genero="F",
                             telefono="3001234567", ciudad="Neiva", autoriza_datos=True)
    caso_id = casos.abrir_caso(cliente, "FAM_EJECUTIVO_ALIMENTOS",
                               "Alimentos para Sofía", "demandante")
    return caso_id
