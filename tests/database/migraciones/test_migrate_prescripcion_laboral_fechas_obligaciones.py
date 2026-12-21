import sqlite3

import pytest

from database.migraciones.migrate_prescripcion_laboral_fechas_obligaciones import migrar

NUEVAS = {
    "fecha_radicacion_demanda",
    "fecha_reclamo_escrito",
    "fecha_reconocimiento",
    "dias_suspension_prescripcion",
}


@pytest.fixture
def db_sin_columnas(tmp_path):
    db_path = tmp_path / "test.db"
    con = sqlite3.connect(db_path)
    con.execute("CREATE TABLE obligaciones (id INTEGER PRIMARY KEY, concepto TEXT)")
    con.execute("INSERT INTO obligaciones (id, concepto) VALUES (1, 'Salarios adeudados')")
    con.commit()
    con.close()
    return db_path


def test_migrar_agrega_las_columnas_y_retorna_true(db_sin_columnas):
    assert migrar(db_sin_columnas) is True

    con = sqlite3.connect(db_sin_columnas)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert NUEVAS <= columnas


def test_migrar_conserva_filas_con_fechas_nulas_y_cero_dias(db_sin_columnas):
    migrar(db_sin_columnas)

    con = sqlite3.connect(db_sin_columnas)
    fila = con.execute(
        "SELECT concepto, fecha_radicacion_demanda, fecha_reclamo_escrito, "
        "fecha_reconocimiento, dias_suspension_prescripcion FROM obligaciones WHERE id = 1"
    ).fetchone()
    con.close()
    assert fila == ("Salarios adeudados", None, None, None, 0)


def test_migrar_es_idempotente(db_sin_columnas):
    assert migrar(db_sin_columnas) is True
    assert migrar(db_sin_columnas) is False
