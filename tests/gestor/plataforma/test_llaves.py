"""Llave de los respaldos: clave de recuperación y almacenes (Sprint 131, bloque P)."""

import sys

import pytest

from app.gestor.nucleo.errores import DatoInvalido, ServicioNoDisponible
from app.gestor.plataforma import llaves
from app.gestor.plataforma.llaves import (
    AlmacenDPAPI,
    AlmacenEnMemoria,
    AlmacenNoDisponible,
    a_clave_recuperacion,
    almacen_del_equipo,
    desde_clave_recuperacion,
    generar_llave,
)


def test_clave_de_recuperacion_ida_y_vuelta_tolera_minusculas_y_espacios():
    llave = generar_llave()
    clave = a_clave_recuperacion(llave)
    grupos = clave.split("-")
    assert len(llave) == 32 and len(grupos) == 14 and all(len(g) == 4 for g in grupos)
    assert desde_clave_recuperacion(clave.lower().replace("-", " ")) == llave


def test_clave_de_recuperacion_tolera_cero_uno_y_ocho_copiados_a_mano():
    llave = bytes(32)  # base32 de ceros: puras «A»
    clave = a_clave_recuperacion(llave)
    assert "A" in clave
    # base32 no usa 0, 1 ni 8: si alguien copia una O como 0, se entiende igual.
    con_ceros = clave.replace("O", "0").replace("I", "1").replace("B", "8")
    assert desde_clave_recuperacion(con_ceros) == llave


@pytest.mark.parametrize("cambio", ["un_grupo", "corta", "basura", "signos"])
def test_clave_de_recuperacion_mal_copiada_se_rechaza(cambio):
    clave = a_clave_recuperacion(generar_llave())
    mala = {
        "un_grupo": ("ZZZZ" if not clave.startswith("ZZZZ") else "YYYY") + clave[4:],
        "corta": clave[:-5],
        "basura": "esto-no-es-una-clave",
        "signos": "9999-" * 14,  # el 9 no existe en base32
    }[cambio]
    with pytest.raises(DatoInvalido, match="clave de recuperación no es válida"):
        desde_clave_recuperacion(mala)


def test_solo_llaves_de_32_bytes():
    with pytest.raises(DatoInvalido):
        a_clave_recuperacion(b"corta")


def test_almacenes_en_memoria_y_no_disponible():
    memoria = AlmacenEnMemoria()
    assert memoria.leer() is None
    memoria.guardar(b"x" * 32)
    assert memoria.leer() == b"x" * 32
    no_disponible = AlmacenNoDisponible()
    assert no_disponible.leer() is None
    with pytest.raises(ServicioNoDisponible, match="solo funcionan en Windows"):
        no_disponible.guardar(b"x" * 32)


def test_almacen_del_equipo_segun_el_sistema(tmp_path, monkeypatch):
    monkeypatch.setattr(llaves.sys, "platform", "win32")
    assert isinstance(almacen_del_equipo(tmp_path), AlmacenDPAPI)
    monkeypatch.setattr(llaves.sys, "platform", "linux")
    assert isinstance(almacen_del_equipo(tmp_path), AlmacenNoDisponible)


@pytest.mark.skipif(not sys.platform.startswith("win"), reason="DPAPI es de Windows")
def test_dpapi_guarda_cifrada_y_solo_esta_cuenta_la_lee(tmp_path):
    almacen = AlmacenDPAPI(tmp_path / "llave.dpapi")
    assert almacen.leer() is None
    llave = generar_llave()
    almacen.guardar(llave)
    guardado = (tmp_path / "llave.dpapi").read_bytes()
    assert llave not in guardado  # en disco no queda la llave en claro
    assert AlmacenDPAPI(tmp_path / "llave.dpapi").leer() == llave


@pytest.mark.skipif(not sys.platform.startswith("win"), reason="DPAPI es de Windows")
def test_dpapi_alterada_no_se_lee(tmp_path):
    ruta = tmp_path / "llave.dpapi"
    AlmacenDPAPI(ruta).guardar(generar_llave())
    datos = bytearray(ruta.read_bytes())
    datos[-1] ^= 0xFF
    ruta.write_bytes(bytes(datos))
    with pytest.raises(ServicioNoDisponible, match="clave de recuperación"):
        AlmacenDPAPI(ruta).leer()
