"""Migracion de esquema (Sprint 131, bloque O): agrega a obligaciones la columna
forma_tasa (EFECTIVA_ANUAL por defecto; tambien NOMINAL_PERIODO o SIMPLE_MENSUAL). Idempotente:
verifica con PRAGMA table_info antes de alterar. Mismo patron que
migrate_pago_anticipado_obligaciones.py."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "bastium.db"

COLUMNAS = {
    "forma_tasa": "VARCHAR(20) NOT NULL DEFAULT 'EFECTIVA_ANUAL'",
}


def migrar(db_path: Path = DB_PATH) -> bool:
    """Agrega las columnas que falten. Retorna True si altero la tabla, False si ya
    existian todas."""
    con = sqlite3.connect(db_path)
    try:
        existentes = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
        faltantes = {n: d for n, d in COLUMNAS.items() if n not in existentes}
        for nombre, definicion in faltantes.items():
            con.execute(f"ALTER TABLE obligaciones ADD COLUMN {nombre} {definicion}")
        con.commit()
        return bool(faltantes)
    finally:
        con.close()


if __name__ == "__main__":
    if migrar():
        print("Columna forma_tasa agregada a obligaciones.")
    else:
        print("La columna forma_tasa ya existia, no se hizo nada.")
