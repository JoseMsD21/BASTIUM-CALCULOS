"""Migracion de esquema (Sprint 131, bloque G): agrega la columna
fecha_ejecutoria (opcional) a la tabla obligaciones -- suspension de intereses
tributarios por el art. 634 par. 2 E.T. (ver app/engine/tax/tope_suspensivo.py).
Idempotente -- verifica con PRAGMA table_info antes de alterar cada
columna, mismo patron que database/migraciones/migrate_dismissal_indemnity_sprint92.py."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "bastium.db"

_COLUMNAS = {
    "fecha_ejecutoria": "DATE",
}


def migrar(db_path: Path = DB_PATH) -> bool:
    """Agrega las columnas si no existen. Retorna True si aplico al menos un
    ALTER TABLE, False si la columna ya existia."""
    con = sqlite3.connect(db_path)
    try:
        columnas_existentes = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
        aplico_alguna = False
        for nombre, definicion in _COLUMNAS.items():
            if nombre in columnas_existentes:
                continue
            con.execute(f"ALTER TABLE obligaciones ADD COLUMN {nombre} {definicion}")
            aplico_alguna = True
        con.commit()
        return aplico_alguna
    finally:
        con.close()


if __name__ == "__main__":
    if migrar():
        print("Columna fecha_ejecutoria agregada.")
    else:
        print("La columna fecha_ejecutoria ya existia.")
