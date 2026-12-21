import sqlite3
from decimal import Decimal

import pytest

from database.migraciones.migrate_decimal_exacto import migrar
from database.models import Base


def _tipo(db_path, tabla, columna):
    con = sqlite3.connect(db_path)
    try:
        return {f[1]: f[2] for f in con.execute(f"PRAGMA table_info({tabla})")}[columna]
    finally:
        con.close()


@pytest.fixture
def db_legada(tmp_path):
    """Base con la tabla parametros_legales como la dejaba el tipo Numeric (REAL)."""
    ruta = tmp_path / "legada.db"
    con = sqlite3.connect(ruta)
    con.execute(
        "CREATE TABLE parametros_legales (id INTEGER PRIMARY KEY, clave VARCHAR(100) "
        "NOT NULL, valor NUMERIC NOT NULL, vigente_desde DATE NOT NULL, vigente_hasta DATE, "
        "usuario VARCHAR(200) NOT NULL, motivo VARCHAR(500), creado_en DATETIME NOT NULL, "
        "areas_derecho VARCHAR(200), unidad VARCHAR(30), creado_por_sistema BOOLEAN "
        "NOT NULL DEFAULT 0)"
    )
    con.execute("CREATE INDEX ix_parametros_legales_clave ON parametros_legales (clave)")
    con.execute("CREATE INDEX ix_extra_usuario ON parametros_legales (usuario)")
    con.execute(
        "INSERT INTO parametros_legales (id, clave, valor, vigente_desde, usuario, creado_en) "
        "VALUES (1, 'IPC', 0.06, '2024-01-01', 'u', '2024-01-01 00:00:00'), "
        "(2, 'SMMLV', 1300000, '2024-01-01', 'u', '2024-01-01 00:00:00')"
    )
    con.commit()
    con.close()
    return ruta


def test_migrar_convierte_la_columna_a_texto_y_conserva_los_valores(db_legada):
    assert migrar(db_legada) == ["parametros_legales"]
    assert "NUMERIC" not in _tipo(db_legada, "parametros_legales", "valor").upper()

    con = sqlite3.connect(db_legada)
    filas = dict(con.execute("SELECT id, valor FROM parametros_legales"))
    tipos = [f[0] for f in con.execute("SELECT typeof(valor) FROM parametros_legales")]
    con.close()
    assert tipos == ["text", "text"]
    assert Decimal(filas[1]) == Decimal("0.06")
    assert Decimal(filas[2]) == Decimal("1300000")


def test_migrar_guarda_ahora_decimales_sin_pasar_por_float(db_legada):
    migrar(db_legada)
    exacto = "0.1234567890123456789012345"
    con = sqlite3.connect(db_legada)
    con.execute(
        "INSERT INTO parametros_legales (clave, valor, vigente_desde, usuario, creado_en, "
        "creado_por_sistema) VALUES ('X', ?, '2024-01-01', 'u', '2024-01-01 00:00:00', 0)",
        (exacto,),
    )
    guardado = con.execute("SELECT valor FROM parametros_legales WHERE clave = 'X'").fetchone()
    con.close()
    assert guardado[0] == exacto


def test_migrar_conserva_los_indices_del_modelo_y_los_ajenos(db_legada):
    migrar(db_legada)
    con = sqlite3.connect(db_legada)
    nombres = {f[0] for f in con.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    con.close()
    assert "ix_parametros_legales_clave" in nombres
    assert "ix_extra_usuario" in nombres


def test_migrar_deja_un_respaldo_antes_de_reconstruir(db_legada):
    migrar(db_legada)
    respaldos = list(db_legada.parent.glob("legada.db.bak-decimal-*"))
    assert len(respaldos) == 1
    con = sqlite3.connect(respaldos[0])
    tipo = con.execute("SELECT typeof(valor) FROM parametros_legales WHERE id = 1").fetchone()
    con.close()
    assert tipo[0] == "real"


def test_migrar_es_idempotente(db_legada):
    migrar(db_legada)
    assert migrar(db_legada) == []
    assert len(list(db_legada.parent.glob("legada.db.bak-decimal-*"))) == 1


def test_migrar_no_toca_una_base_creada_con_los_modelos_actuales(tmp_path):
    from sqlalchemy import create_engine

    ruta = tmp_path / "nueva.db"
    motor = create_engine(f"sqlite:///{ruta}")
    Base.metadata.create_all(motor)
    motor.dispose()
    assert migrar(ruta) == []
    assert not list(tmp_path.glob("*.bak-decimal-*"))


def test_migrar_no_deja_la_base_a_medias_si_falla(db_legada, monkeypatch):
    import database.migraciones.migrate_decimal_exacto as mod

    def falla(valor):
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(mod, "_a_texto", falla)
    with pytest.raises(RuntimeError):
        migrar(db_legada)
    con = sqlite3.connect(db_legada)
    tablas = {f[0] for f in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    n = con.execute("SELECT COUNT(*) FROM parametros_legales").fetchone()[0]
    con.close()
    assert tablas == {"parametros_legales"}
    assert n == 2
