import sqlite3

import pytest

from database.migraciones.migrate_variante_indemnizacion import migrar


@pytest.fixture
def db_sin_columna(tmp_path):
    db_path = tmp_path / "test.db"
    con = sqlite3.connect(db_path)
    con.execute("CREATE TABLE obligaciones (id INTEGER PRIMARY KEY, concepto TEXT)")
    con.execute("INSERT INTO obligaciones (id, concepto) VALUES (1, 'Daño emergente')")
    con.commit()
    con.close()
    return db_path


def test_migrar_agrega_la_columna_y_retorna_true(db_sin_columna):
    assert migrar(db_sin_columna) is True

    con = sqlite3.connect(db_sin_columna)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert "variante_indemnizacion" in columnas


def test_migrar_conserva_filas_y_deja_la_variante_nula(db_sin_columna):
    migrar(db_sin_columna)

    con = sqlite3.connect(db_sin_columna)
    fila = con.execute(
        "SELECT concepto, variante_indemnizacion FROM obligaciones WHERE id = 1"
    ).fetchone()
    con.close()
    assert fila == ("Daño emergente", None)


def test_migrar_es_idempotente(db_sin_columna):
    assert migrar(db_sin_columna) is True
    assert migrar(db_sin_columna) is False
