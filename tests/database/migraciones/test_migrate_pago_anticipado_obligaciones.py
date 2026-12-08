import sqlite3

import pytest

from database.migraciones.migrate_pago_anticipado_obligaciones import migrar


@pytest.fixture
def db_sin_columnas(tmp_path):
    db_path = tmp_path / "test.db"
    con = sqlite3.connect(db_path)
    con.execute("CREATE TABLE obligaciones (id INTEGER PRIMARY KEY, concepto TEXT)")
    con.execute("INSERT INTO obligaciones (id, concepto) VALUES (1, 'Cuota de mutuo')")
    con.commit()
    con.close()
    return db_path


def test_migrar_agrega_las_columnas_y_retorna_true(db_sin_columnas):
    assert migrar(db_sin_columnas) is True

    con = sqlite3.connect(db_sin_columnas)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert {"pago_anticipado_modo", "mutuo_con_intereses_pactados"} <= columnas


def test_migrar_conserva_filas_y_pone_los_valores_por_defecto(db_sin_columnas):
    migrar(db_sin_columnas)

    con = sqlite3.connect(db_sin_columnas)
    fila = con.execute(
        "SELECT concepto, pago_anticipado_modo, mutuo_con_intereses_pactados "
        "FROM obligaciones WHERE id = 1"
    ).fetchone()
    con.close()
    assert fila == ("Cuota de mutuo", "IMPUTAR", 0)


def test_migrar_es_idempotente(db_sin_columnas):
    assert migrar(db_sin_columnas) is True
    assert migrar(db_sin_columnas) is False
