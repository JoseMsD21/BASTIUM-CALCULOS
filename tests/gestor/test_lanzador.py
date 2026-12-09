"""Lanzador `python -m app.gestor`: hasta el bloque P solo corre en modo demostración."""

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


def test_respaldar_la_demostracion(carpeta_demo, tmp_path):
    assert main(["respaldar", str(tmp_path), "--datos", str(carpeta_demo)]) == 0
    assert any(tmp_path.iterdir())
