import sqlite3

import pytest

from database.migraciones.migrate_fruto_civil_obligaciones import COLUMNAS, migrar


@pytest.fixture
def db_sin_columnas(tmp_path):
    db_path = tmp_path / "test.db"
    con = sqlite3.connect(db_path)
    con.execute("CREATE TABLE obligaciones (id INTEGER PRIMARY KEY, concepto TEXT)")
    con.execute("INSERT INTO obligaciones (id, concepto) VALUES (1, 'Fruto del predio')")
    con.commit()
    con.close()
    return db_path


def test_migrar_agrega_las_columnas_y_retorna_true(db_sin_columnas):
    assert migrar(db_sin_columnas) is True

    con = sqlite3.connect(db_sin_columnas)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert set(COLUMNAS) <= columnas


def test_migrar_conserva_filas_y_pone_los_valores_por_defecto(db_sin_columnas):
    migrar(db_sin_columnas)

    con = sqlite3.connect(db_sin_columnas)
    fila = con.execute(
        "SELECT concepto, modo_buena_fe_frutos, fecha_contestacion_frutos, "
        "descuento_equidad_frutos, base_costas_frutos, avaluo_derecho_frutos "
        "FROM obligaciones WHERE id = 1"
    ).fetchone()
    con.close()
    assert fila == ("Fruto del predio", "MALA_FE", None, 0, "TOTAL_FRUTOS", None)


def test_migrar_es_idempotente(db_sin_columnas):
    assert migrar(db_sin_columnas) is True
    assert migrar(db_sin_columnas) is False
