"""Migracion de esquema (Sprint 131, bloque J): agrega a obligaciones las columnas de expensas
necesarias (expensas_frutos), mejoras utiles (mejoras_frutos) y criterio de mejoras
(criterio_mejoras_frutos, VALOR_OBRAS por defecto) del fruto civil. Idempotente: verifica con
PRAGMA table_info antes de alterar. Mismo patron que migrate_fruto_civil_obligaciones.py."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "bastium.db"

COLUMNAS = {
    "expensas_frutos": "TEXT",
    "mejoras_frutos": "TEXT",
    "criterio_mejoras_frutos": "VARCHAR(20) NOT NULL DEFAULT 'VALOR_OBRAS'",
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
        print("Columnas de expensas y mejoras agregadas a obligaciones.")
    else:
        print("Las columnas de expensas y mejoras ya existian, no se hizo nada.")
