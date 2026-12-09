"""Fixtures del gestor: base en memoria y reloj fijo (lunes 30 de noviembre de 2026)."""

from datetime import date, datetime

import pytest

from app.gestor.casos.catalogo import cargar_catalogo
from app.gestor.casos.servicio import ServicioCasos
from app.gestor.clientes.servicio import ServicioClientes
from app.gestor.conocimiento.corpus import Corpus
from app.gestor.motor import ParametrosManuales
from app.gestor.nucleo.reloj import RelojFijo
from app.gestor.plataforma.bd import conectar, migrar
from app.gestor.plataforma.config import cargar_config
from app.gestor.plataforma.contexto import Contexto
from tests.gestor.ayudas import APODERADO, CODIGO_CIVIL


@pytest.fixture
def ctx(tmp_path):
    conexion = conectar(":memory:")
    migrar(conexion)
    config = cargar_config(tmp_path / "datos")
    config.datos["despacho"].update(APODERADO)
    contexto = Contexto(
        conexion=conexion, config=config, reloj=RelojFijo(datetime(2026, 11, 30, 9, 0))
    )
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
    cliente = clientes.crear(
        "María Fernanda Gómez Ruiz",
        "52.123.456",
        genero="F",
        telefono="3001234567",
        ciudad="Neiva",
        autoriza_datos=True,
    )
    caso_id = casos.abrir_caso(
        cliente, "FAM_EJECUTIVO_ALIMENTOS", "Alimentos para Sofía", "demandante"
    )
    return caso_id


@pytest.fixture
def corpus(ctx, tmp_path):
    c = Corpus(ctx)
    ruta = tmp_path / "codigo_civil.txt"
    ruta.write_text(CODIGO_CIVIL, encoding="utf-8")
    c.ingerir(
        ruta,
        "CIVIL",
        "Código Civil (extracto)",
        "norma",
        "Código Civil",
        "http://www.secretariasenado.gov.co",
        verificado=True,
    )
    return c


@pytest.fixture
def caso_completo(casos, caso_alimentos):
    casos.agregar_parte(
        caso_alimentos,
        "demandado",
        "Carlos Andrés Pérez",
        genero="M",
        documento_numero="1075222333",
        direccion="Calle 5 # 10-20, Neiva",
        correo="carlos@ejemplo.co",
    )
    casos.agregar_parte(
        caso_alimentos,
        "alimentario",
        "Sofía Pérez Gómez",
        genero="F",
        fecha_nacimiento="2015-03-12",
    )
    casos.aplicar_datos(
        caso_alimentos,
        {
            "ciudad_juzgado": "Neiva",
            "titulo_ejecutivo": "Acta de conciliación",
            "fecha_titulo": "2024-05-10",
            "autoridad_titulo": "Comisaría Segunda de Familia de Neiva",
            "cuota_mensual": "300000",
            "dia_pago": "5",
            "tipo_reajuste": "Ninguno",
            "cuotas_adeudadas_desde": "2026-06-05",
        },
    )
    casos.agregar_hecho(
        caso_alimentos,
        "El 10 de mayo de 2024 las partes conciliaron una cuota de alimentos.",
        date(2024, 5, 10),
    )
    casos.agregar_hecho(
        caso_alimentos, "Desde junio de 2026 Carlos Andrés Pérez no paga la cuota."
    )
    casos.liquidar(caso_alimentos, date(2026, 11, 30), parametros=ParametrosManuales())
    return caso_alimentos


@pytest.fixture
def web(tmp_path):
    """Interfaz web sobre un sistema en memoria: (cliente ASGI, sistema)."""
    pytest.importorskip("starlette")
    pytest.importorskip("multipart")
    from app.gestor.sistema import crear_sistema
    from app.gestor.web.app import crear_app
    from app.gestor.web.seguridad import Llave
    from tests.gestor.ayudas import ClienteASGI

    sistema = crear_sistema(tmp_path / "datos", RelojFijo(datetime(2026, 11, 30, 9)), ":memory:")
    sistema.config.datos["despacho"].update(APODERADO)
    llave = Llave("llave-de-prueba")
    yield ClienteASGI(crear_app(sistema, llave), llave), sistema
    sistema.cerrar()
