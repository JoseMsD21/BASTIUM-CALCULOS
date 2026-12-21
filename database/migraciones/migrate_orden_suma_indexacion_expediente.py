"""Migracion de esquema (Sprint 131, bloque M): agrega la columna
orden_suma_indexacion a la tabla expedientes. Idempotente -- verifica con
PRAGMA table_info antes de alterar, mismo patron que
database/migraciones/migrate_tipo_proceso_expediente.py. Columna nullable sin
DEFAULT: un expediente anterior queda sin orden expresa y se comporta igual."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "bastium.db"


def migrar(db_path: Path = DB_PATH) -> bool:
    """Agrega la columna orden_suma_indexacion si no existe.
    Retorna True si aplico el ALTER TABLE, False si la columna ya existia."""
    con = sqlite3.connect(db_path)
    try:
        columnas = {fila[1] for fila in con.execute("PRAGMA table_info(expedientes)")}
        if "orden_suma_indexacion" in columnas:
            return False
        con.execute("ALTER TABLE expedientes ADD COLUMN orden_suma_indexacion TEXT")
        con.commit()
        return True
    finally:
        con.close()


if __name__ == "__main__":
    if migrar():
        print("Columna orden_suma_indexacion agregada a expedientes.")
    else:
        print("La columna orden_suma_indexacion ya existia, no se hizo nada.")
