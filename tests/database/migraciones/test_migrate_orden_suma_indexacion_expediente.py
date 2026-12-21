import sqlite3

import pytest

from database.migraciones.migrate_orden_suma_indexacion_expediente import migrar


@pytest.fixture
def db_sin_columna(tmp_path):
    db_path = tmp_path / "test.db"
    con = sqlite3.connect(db_path)
    con.execute("CREATE TABLE expedientes (id INTEGER PRIMARY KEY, radicado TEXT)")
    con.execute("INSERT INTO expedientes (id, radicado) VALUES (1, 'R-1')")
    con.commit()
    con.close()
    return db_path


def test_migrar_agrega_la_columna_y_retorna_true(db_sin_columna):
    assert migrar(db_sin_columna) is True

    con = sqlite3.connect(db_sin_columna)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(expedientes)")}
    con.close()
    assert "orden_suma_indexacion" in columnas


def test_migrar_preserva_las_filas_existentes_con_columna_nula(db_sin_columna):
    migrar(db_sin_columna)

    con = sqlite3.connect(db_sin_columna)
    fila = con.execute("SELECT radicado, orden_suma_indexacion FROM expedientes").fetchone()
    con.close()
    assert fila == ("R-1", None)


def test_migrar_es_idempotente(db_sin_columna):
    assert migrar(db_sin_columna) is True
    assert migrar(db_sin_columna) is False
