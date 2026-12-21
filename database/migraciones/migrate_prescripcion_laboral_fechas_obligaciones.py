"""Migracion de esquema (Sprint 131, bloque F): agrega a obligaciones las fechas reales de la
prescripcion laboral (radicacion de la demanda, reclamo escrito, reconocimiento) y los dias de
suspension. Idempotente: verifica con PRAGMA table_info antes de alterar. Mismo patron que
database/migraciones/migrate_tope_auxilio_base_obligaciones.py."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "bastium.db"

COLUMNAS = {
    "fecha_radicacion_demanda": "DATE",
    "fecha_reclamo_escrito": "DATE",
    "fecha_reconocimiento": "DATE",
    "dias_suspension_prescripcion": "INTEGER NOT NULL DEFAULT 0",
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
        print("Columnas de la prescripcion laboral agregadas a obligaciones.")
    else:
        print("Las columnas ya existian, no se hizo nada.")
