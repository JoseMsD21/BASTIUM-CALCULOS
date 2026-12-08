"""Núcleo del gestor: huella de verificación, reloj, texto, fechas y errores."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from app.gestor.nucleo.errores import (
    BastiumError,
    DatoInvalido,
    ModuloNoLicenciado,
    NoEncontrado,
    ReglaIncumplida,
    ServicioNoDisponible,
)
from app.gestor.nucleo.fechas import (
    fecha_en_letras,
    fecha_larga,
    mes_por_nombre,
    numero_con_letras,
)
from app.gestor.nucleo.huella import (
    huella_archivo,
    huella_bytes,
    huella_contenido,
    huella_texto,
    json_canonico,
)
from app.gestor.nucleo.reloj import RelojFijo, RelojSistema
from app.gestor.nucleo.texto import espacios_simples, fechas_en, normalizar, sin_tildes


def test_json_canonico_y_huella_estables():
    a = {"b": Decimal("1.50"), "a": date(2026, 1, 1)}
    assert json_canonico(a) == '{"a":"2026-01-01","b":"1.50"}'
    assert huella_contenido(a) == huella_contenido(dict(reversed(list(a.items()))))
    with pytest.raises(TypeError):
        json_canonico({"x": 1.5})


def test_huellas_de_texto_bytes_y_archivo_coinciden(tmp_path):
    archivo = tmp_path / "escrito.txt"
    archivo.write_bytes("Señor Juez".encode())
    assert huella_bytes("Señor Juez".encode()) == huella_texto("Señor Juez")
    assert huella_archivo(archivo) == huella_texto("Señor Juez")
    assert len(huella_texto("x")) == 64


def test_fecha_en_letras():
    assert fecha_en_letras(date(2026, 11, 30)) == (
        "treinta (30) de noviembre de dos mil veintiséis (2026)"
    )
    assert fecha_en_letras(date(2026, 1, 1)).startswith("primero (1) de enero")


def test_fecha_larga_plazo_y_mes_por_nombre():
    assert fecha_larga(date(2026, 11, 30)) == "30 de noviembre de 2026"
    assert numero_con_letras(10) == "diez (10)"
    assert mes_por_nombre(" Setiembre ") == 9
    with pytest.raises(ValueError):
        mes_por_nombre("brumario")


def test_fechas_en_texto_y_fecha_imposible():
    hallazgos = fechas_en("El 15 de marzo de 2024 y el 31/02/2025 y 2026-11-30.")
    assert [h[0] for h in hallazgos] == [date(2024, 3, 15), None, date(2026, 11, 30)]


def test_normalizacion_de_texto():
    assert sin_tildes("Señor Juez Civil") == "Senor Juez Civil"
    assert espacios_simples("  dos   espacios \n y salto ") == "dos espacios y salto"
    assert normalizar("  ÁREA   Laboral ") == normalizar("area laboral")


def test_relojes():
    fijo = RelojFijo(datetime(2026, 11, 30, 9, 0))
    # Hora de Colombia (UTC-5), sin importar la zona horaria del equipo.
    assert fijo.ahora().replace(tzinfo=None) == datetime(2026, 11, 30, 9, 0)
    assert fijo.ahora().utcoffset().total_seconds() == -5 * 3600
    assert fijo.hoy() == date(2026, 11, 30)
    assert RelojSistema().ahora().utcoffset().total_seconds() == -5 * 3600


def test_errores_del_gestor_comparten_base():
    for error in (DatoInvalido, NoEncontrado, ReglaIncumplida, ServicioNoDisponible,
                  ModuloNoLicenciado):  # fmt: skip
        assert issubclass(error, BastiumError)
