"""Configuración del gestor (sin salidas hacia afuera) y módulos por licencia."""

import pytest

from app.gestor.nucleo.errores import ModuloNoLicenciado
from app.gestor.plataforma import licencias
from app.gestor.plataforma.config import cargar_config, carpeta_datos_por_defecto


def test_crea_su_carpeta_de_datos_y_plantilla(tmp_path):
    config = cargar_config(tmp_path / "datos")
    for sub in ("casos", "corpus", "plantillas", "respaldos", "registros"):
        assert (tmp_path / "datos" / sub).is_dir()
    assert (tmp_path / "datos" / "bastium.toml").exists()
    assert config.ruta_bd == tmp_path / "datos" / "bastium_gestor.db"
    assert config.valor("servidor", "puerto") == 8765
    assert "casos" in config.modulos


def test_la_configuracion_no_trae_ninguna_salida_hacia_afuera(tmp_path):
    texto = (cargar_config(tmp_path / "datos").carpeta / "bastium.toml").read_text(
        encoding="utf-8"
    )
    for seccion in ("[ia", "[notificaciones]", "[buzon]", "[envio]", "api_key", "smtp", "http"):
        assert seccion not in texto


def test_carpeta_de_datos_fuera_del_repositorio(monkeypatch, tmp_path):
    monkeypatch.setenv("BASTIUM_DATOS", str(tmp_path / "otra"))
    assert carpeta_datos_por_defecto() == tmp_path / "otra"
    monkeypatch.delenv("BASTIUM_DATOS")
    assert carpeta_datos_por_defecto().name == "Bastium"


def test_licencias_validan_dependencias():
    assert licencias.validar(frozenset({"calculos", "casos"})) == []
    errores = licencias.validar(frozenset({"documentos", "inventado"}))
    assert "Módulo desconocido: inventado" in errores
    assert any("requiere" in e for e in errores)


def test_aplicativo_con_sus_dependencias():
    todos = frozenset(licencias.MODULOS)
    assert licencias.con_dependencias("clientes", todos) == {
        "clientes", "casos", "calculos", "agentes",
    }  # fmt: skip
    with pytest.raises(ModuloNoLicenciado):
        licencias.con_dependencias("clientes", frozenset({"clientes"}))
    with pytest.raises(ModuloNoLicenciado):
        licencias.con_dependencias("inventado", todos)
