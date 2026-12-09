"""Lanzador `python -m app.gestor`: hasta el bloque P solo corre en modo demostración."""

import re
import sys

import pytest

from app.gestor.__main__ import AVISO_SOLO_DEMO, MARCA_DEMO, es_carpeta_demo, main


@pytest.mark.parametrize(
    "argv", [[], ["iniciar"], ["app", "casos"], ["vigilar"], ["respaldar"], ["estado"]]
)
def test_sin_carpeta_de_demostracion_no_corre_ninguna_orden(argv, capsys):
    assert main(argv) == 2
    assert AVISO_SOLO_DEMO in capsys.readouterr().out


def test_una_carpeta_real_tampoco_sirve(tmp_path, capsys):
    real = tmp_path / "Bastium"
    real.mkdir()
    assert main(["estado", "--datos", str(real)]) == 2
    assert "bloque P" in capsys.readouterr().out
    assert not any(real.iterdir())  # no tocó la carpeta


def test_la_carpeta_marcada_por_la_demo_si_corre(tmp_path, capsys):
    demo = tmp_path / "Bastium-demo"
    demo.mkdir()
    (demo / MARCA_DEMO).write_text("demo", encoding="utf-8")
    assert es_carpeta_demo(demo) and not es_carpeta_demo(None)
    assert main(["estado", "--datos", str(demo)]) == 0
    assert "Carpeta de datos" in capsys.readouterr().out


def test_crear_demo_marca_la_carpeta(tmp_path):
    from app.gestor.__main__ import crear_demo

    carpeta = crear_demo(tmp_path / "Bastium-demo")
    assert es_carpeta_demo(carpeta)


@pytest.fixture(scope="module")
def carpeta_demo(tmp_path_factory):
    from app.gestor.__main__ import crear_demo

    return crear_demo(tmp_path_factory.mktemp("lanzador") / "Bastium-demo")


@pytest.mark.parametrize(
    "orden",
    [
        ["estado"],
        ["plantillas"],
        ["guia-formatos"],
        ["formatos"],
        ["calidad", "30"],
        ["diagnostico", "1"],
        ["vigilar"],
    ],
)
def test_ordenes_sobre_la_demostracion(carpeta_demo, orden, capsys):
    codigo = main([*orden, "--datos", str(carpeta_demo)])
    salida = capsys.readouterr().out
    assert codigo in (0, 1) and salida.strip()


def test_importar_un_archivo_que_no_existe_lo_dice(carpeta_demo, capsys):
    assert main(["importar-actuaciones", "1", "no-existe.json", "--datos", str(carpeta_demo)]) == 1
    assert "No existe el archivo" in capsys.readouterr().out


solo_windows = pytest.mark.skipif(
    not sys.platform.startswith("win"), reason="la llave de los respaldos usa DPAPI de Windows"
)


@solo_windows
def test_respaldos_cifrados_de_punta_a_punta(tmp_path, capsys, monkeypatch):
    from app.gestor.__main__ import crear_demo

    demo = crear_demo(tmp_path / "Bastium-demo")
    datos = ["--datos", str(demo)]
    assert main(["respaldar", *datos]) == 1
    assert "Configure primero" in capsys.readouterr().out

    assert main(["respaldos-configurar", *datos]) == 0
    salida = capsys.readouterr().out
    clave = re.search(r"((?:[A-Z2-7]{4}-){13}[A-Z2-7]{4})", salida).group(1)
    assert "no se volverá a mostrar" in salida and "Respaldo:" in salida
    assert main(["respaldos-configurar", *datos]) == 1  # la clave no se vuelve a mostrar
    assert clave not in capsys.readouterr().out

    assert main(["respaldar", *datos]) == 0
    assert "Huella SHA-256" in capsys.readouterr().out
    assert main(["probar-restauracion", *datos]) == 0
    assert "Prueba de restauración correcta" in capsys.readouterr().out
    assert main(["estado", *datos]) == 0
    assert "próxima prueba de restauración" in capsys.readouterr().out

    # Otro equipo (otra carpeta, sin la llave): restaura con la clave impresa.
    respaldo = sorted((demo / "respaldos").glob("*.cifrado"))[-1]
    otro = crear_demo(tmp_path / "otro-equipo")
    monkeypatch.setattr("getpass.getpass", lambda _texto: clave.lower())
    destino = tmp_path / "restaurado"
    assert main(["restaurar", str(respaldo), str(destino), "--datos", str(otro)]) == 0
    assert "Los datos en uso no se tocaron" in capsys.readouterr().out
    assert (destino / "bastium_gestor.db").exists()
    assert main(["restaurar", str(tmp_path / "no.cifrado"), str(destino), *datos]) == 1


def test_estado_sin_respaldos_configurados(carpeta_demo, capsys, monkeypatch):
    from app.gestor.plataforma import llaves

    monkeypatch.setattr(llaves.sys, "platform", "linux")  # equipo sin almacén de llaves
    assert main(["estado", "--datos", str(carpeta_demo)]) == 0
    assert "Respaldos: sin configurar" in capsys.readouterr().out


def test_clave_temporal_recupera_el_acceso_desde_el_equipo(tmp_path, capsys):
    from app.gestor.sistema import crear_sistema

    demo = tmp_path / "Bastium-demo"
    demo.mkdir()
    (demo / MARCA_DEMO).write_text("demo", encoding="utf-8")
    assert main(["clave-temporal", "--datos", str(demo)]) == 1
    assert "Primero el administrador" in capsys.readouterr().out
    sistema = crear_sistema(demo)
    sistema.usuarios.establecer_clave(1, "clave-olvidada-del-admin")
    sistema.cerrar()

    assert main(["estado", "--datos", str(demo)]) == 0
    assert "Acceso con contraseña: activo" in capsys.readouterr().out
    assert main(["clave-temporal", "--datos", str(demo)]) == 0
    temporal = re.search(r"\n  (\S{4}-\S{4}-\S{4})\n", capsys.readouterr().out)[1]
    sistema = crear_sistema(demo)
    try:
        assert sistema.usuarios.autenticar(1, temporal)["clave_temporal"] == 1
    finally:
        sistema.cerrar()
