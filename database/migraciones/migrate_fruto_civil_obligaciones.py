"""Migracion de esquema (Sprint 131, bloque J): agrega a obligaciones las columnas del fruto
civil modo_buena_fe_frutos (MALA_FE por defecto), fecha_contestacion_frutos,
descuento_equidad_frutos, base_costas_frutos (TOTAL_FRUTOS por defecto) y
avaluo_derecho_frutos. Idempotente: verifica con PRAGMA table_info antes de alterar. Mismo
patron que database/migraciones/migrate_pago_anticipado_obligaciones.py."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "bastium.db"

COLUMNAS = {
    "modo_buena_fe_frutos": "VARCHAR(10) NOT NULL DEFAULT 'MALA_FE'",
    "fecha_contestacion_frutos": "DATE",
    "descuento_equidad_frutos": "BOOLEAN NOT NULL DEFAULT 0",
    "base_costas_frutos": "VARCHAR(40) NOT NULL DEFAULT 'TOTAL_FRUTOS'",
    "avaluo_derecho_frutos": "NUMERIC(18, 2)",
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
        print("Columnas del fruto civil agregadas a obligaciones.")
    else:
        print("Las columnas del fruto civil ya existian, no se hizo nada.")
