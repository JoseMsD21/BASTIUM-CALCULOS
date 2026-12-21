"""Migracion de esquema (deuda tecnica, issue #38): las columnas de dinero y tasas
pasan de NUMERIC a texto exacto (`DecimalExacto`).

SQLite le da afinidad NUMERIC a una columna declarada Numeric/DECIMAL y guarda el
valor como REAL (float64): un Decimal pasaba por float al persistirse. Los modelos ya
declaran `DecimalExacto` (texto), pero una bastium.db creada antes conserva la
afinidad vieja, porque `create_all()` no altera tablas existentes. Esta migracion
reconstruye cada tabla afectada: renombra la vieja, crea la nueva desde los modelos,
copia las filas convirtiendo cada valor numerico a su texto decimal, recrea los
indices y borra la vieja, todo en una sola transaccion.

Es idempotente (una tabla ya en texto no se toca) y, antes de reconstruir la primera
tabla, deja un respaldo `<bastium>.db.bak-decimal-<fecha>` junto al archivo. Debe
correr DESPUES de las migraciones que agregan columnas: las columnas que la tabla
vieja no tenga quedan en NULL en la nueva."""

import shutil
import sqlite3
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy.dialects import sqlite as dialecto_sqlite
from sqlalchemy.schema import CreateIndex, CreateTable

from database.models import Base, DecimalExacto

DB_PATH = Path(__file__).resolve().parents[2] / "bastium.db"

_TIPOS_NUMERICOS = ("NUMERIC", "DECIMAL", "REAL", "FLOAT", "DOUBLE")


def _columnas_decimales(tabla) -> list[str]:
    return [c.name for c in tabla.columns if isinstance(c.type, DecimalExacto)]


def _tablas_por_reconstruir(con: sqlite3.Connection) -> list:
    """Tablas del modelo que existen en la base con alguna columna decimal declarada
    con afinidad numerica."""
    pendientes = []
    for tabla in Base.metadata.sorted_tables:
        decimales = set(_columnas_decimales(tabla))
        if not decimales:
            continue
        declarados = {
            fila[1]: (fila[2] or "").upper()
            for fila in con.execute(f'PRAGMA table_info("{tabla.name}")')
        }
        if any(declarados.get(n, "").startswith(_TIPOS_NUMERICOS) for n in decimales):
            pendientes.append(tabla)
    return pendientes


def _a_texto(valor):
    """Valor guardado -> texto decimal exacto. Un REAL se pasa por su repr mas corto
    (lo mismo que hacia el tipo Numeric original al leerlo), nunca por la expansion
    binaria del float."""
    if valor is None or isinstance(valor, str):
        return valor
    if isinstance(valor, bytes):
        return valor.decode()
    return str(Decimal(repr(valor)))


def _reconstruir(con: sqlite3.Connection, tabla) -> None:
    nombre = tabla.name
    viejo = f"{nombre}__viejo"
    indices = [
        fila[0]
        for fila in con.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'index' AND tbl_name = ? "
            "AND sql IS NOT NULL",
            (nombre,),
        )
    ]
    for fila in con.execute(
        "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = ? AND sql IS NOT NULL",
        (nombre,),
    ).fetchall():
        con.execute(f'DROP INDEX "{fila[0]}"')
    con.execute(f'ALTER TABLE "{nombre}" RENAME TO "{viejo}"')

    dialecto = dialecto_sqlite.dialect()
    con.execute(str(CreateTable(tabla).compile(dialect=dialecto)))
    for indice in tabla.indexes:
        con.execute(str(CreateIndex(indice).compile(dialect=dialecto)))

    columnas_viejas = {fila[1] for fila in con.execute(f'PRAGMA table_info("{viejo}")')}
    comunes = [c.name for c in tabla.columns if c.name in columnas_viejas]
    decimales = set(_columnas_decimales(tabla))
    lista = ", ".join(f'"{c}"' for c in comunes)
    marcas = ", ".join("?" for _ in comunes)
    for fila in con.execute(f'SELECT {lista} FROM "{viejo}"').fetchall():
        valores = [
            _a_texto(v) if c in decimales else v for c, v in zip(comunes, fila, strict=True)
        ]
        con.execute(f'INSERT INTO "{nombre}" ({lista}) VALUES ({marcas})', valores)

    con.execute(f'DROP TABLE "{viejo}"')
    for sql in indices:
        # Indices que agregaron otras migraciones y que el modelo no declara.
        con.execute(
            sql.replace("CREATE UNIQUE INDEX", "CREATE UNIQUE INDEX IF NOT EXISTS", 1)
            if sql.startswith("CREATE UNIQUE INDEX")
            else sql.replace("CREATE INDEX", "CREATE INDEX IF NOT EXISTS", 1)
        )


def migrar(db_path: Path = DB_PATH) -> list[str]:
    """Reconstruye las tablas con columnas decimales aun numericas. Retorna los
    nombres de las tablas reconstruidas (lista vacia si ya estaba todo al dia)."""
    con = sqlite3.connect(db_path, isolation_level=None)
    try:
        pendientes = _tablas_por_reconstruir(con)
        if not pendientes:
            return []
        marca = datetime.now().strftime("%Y%m%d%H%M%S")
        shutil.copy2(db_path, db_path.with_name(f"{db_path.name}.bak-decimal-{marca}"))
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute("PRAGMA legacy_alter_table = ON")
        con.execute("BEGIN")
        try:
            for tabla in pendientes:
                _reconstruir(con, tabla)
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
        return [t.name for t in pendientes]
    finally:
        con.close()


if __name__ == "__main__":
    hechas = migrar()
    if hechas:
        print("Tablas reconstruidas con decimales exactos: " + ", ".join(hechas))
    else:
        print("Ya estaba todo al dia, no se hizo nada.")
