"""Migracion de esquema (Sprint 131, bloque E): agrega a obligaciones las columnas
pago_anticipado_modo (IMPUTAR por defecto) y mutuo_con_intereses_pactados. Idempotente:
verifica con PRAGMA table_info antes de alterar. Mismo patron que
database/migraciones/migrate_interes_sobre_capital_indexado.py."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "bastium.db"

COLUMNAS = {
    "pago_anticipado_modo": "VARCHAR(20) NOT NULL DEFAULT 'IMPUTAR'",
    "mutuo_con_intereses_pactados": "BOOLEAN NOT NULL DEFAULT 0",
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
        print("Columnas del pago anticipado agregadas a obligaciones.")
    else:
        print("Las columnas del pago anticipado ya existian, no se hizo nada.")
