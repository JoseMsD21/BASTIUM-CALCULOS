"""Instalador de Windows (pedido del despacho, 01/12/2026): pide autorización, instala
Python si falta, descarga solo lo necesario y crea el acceso directo sin consola."""

import py_compile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
INSTALADOR = RAIZ / "instalador" / "instalar-bastium.ps1"


def _paquetes(archivo: str) -> set[str]:
    lineas = (RAIZ / archivo).read_text(encoding="utf-8").splitlines()
    return {
        linea.split("#")[0].strip().lower()
        for linea in lineas
        if linea.split("#")[0].strip()
    }


def test_componentes_de_la_aplicacion_estan_en_los_de_desarrollo():
    app = _paquetes("requirements-app.txt")
    assert app <= _paquetes("requirements.txt")
    # Las herramientas de desarrollo no se descargan en el equipo del despacho.
    assert not app & {"pytest", "pytest-qt", "pytest-cov", "ruff"}


def test_instalador_pide_autorizacion_y_usa_los_archivos_correctos():
    texto = INSTALADOR.read_text(encoding="utf-8-sig")
    assert "¿Autoriza la instalación?" in texto
    assert '"YesNo"' in texto
    assert "requirements-app.txt" in texto
    assert "BASTIUM.pyw" in texto
    assert "--scope user" in texto  # sin permisos de administrador


def test_instalador_tiene_bom_para_windows_powershell():
    # Windows PowerShell 5.1 lee un .ps1 sin BOM como ANSI y daña los acentos.
    assert INSTALADOR.read_bytes().startswith(b"\xef\xbb\xbf")


def test_lanzador_sin_consola_compila():
    py_compile.compile(str(RAIZ / "BASTIUM.pyw"), doraise=True)
