"""Base del gestor: migraciones, transacciones y bitácora encadenada e inmodificable."""

import sqlite3

import pytest

from app.gestor.plataforma import bitacora
from app.gestor.plataforma.bd import MIGRACIONES, conectar, migrar, transaccion


def test_migrar_es_idempotente_y_siembra_el_despacho(ctx):
    assert migrar(ctx.conexion) == len(MIGRACIONES)
    assert migrar(ctx.conexion) == len(MIGRACIONES)
    usuario = ctx.conexion.execute("SELECT * FROM usuarios WHERE id = 1").fetchone()
    assert (usuario["rol"], usuario["despacho_id"]) == ("administrador", 1)


def test_base_en_archivo_usa_wal(tmp_path):
    conexion = conectar(tmp_path / "gestor.db")
    try:
        migrar(conexion)
        assert conexion.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert conexion.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        conexion.close()


def test_transaccion_es_todo_o_nada_y_anidable(ctx):
    bd = ctx.conexion
    with pytest.raises(RuntimeError):
        with transaccion(bd):
            bd.execute("INSERT INTO despachos (id, nombre) VALUES (2, 'Otro')")
            raise RuntimeError("falla a mitad")
    assert bd.execute("SELECT COUNT(*) FROM despachos").fetchone()[0] == 1

    with transaccion(bd):
        bd.execute("INSERT INTO despachos (id, nombre) VALUES (2, 'Otro')")
        with pytest.raises(RuntimeError):
            with transaccion(bd):
                bd.execute("INSERT INTO despachos (id, nombre) VALUES (3, 'Tercero')")
                raise RuntimeError("falla en el bloque interno")
    ids = [f[0] for f in bd.execute("SELECT id FROM despachos ORDER BY id")]
    assert ids == [1, 2]


def test_bitacora_encadena_y_detecta_alteraciones(ctx):
    bd = ctx.conexion
    primera = bitacora.registrar(bd, ctx.reloj, "CREAR", "cliente", 7, {"nombre": "Ana"})
    segunda = bitacora.registrar(bd, ctx.reloj, "EDITAR", "cliente", 7, {"campo": "correo"})
    assert primera != segunda
    assert bitacora.verificar_cadena(bd) is None
    assert [r["accion"] for r in bitacora.ultimos(bd)] == ["EDITAR", "CREAR"]

    # Por SQL normal no se puede cambiar ni borrar un registro.
    with pytest.raises(sqlite3.DatabaseError):
        bd.execute("UPDATE bitacora SET accion = 'OTRA' WHERE id = 1")
    with pytest.raises(sqlite3.DatabaseError):
        bd.execute("DELETE FROM bitacora WHERE id = 1")

    # Si alguien lo altera saltándose los disparadores, la cadena lo señala.
    bd.execute("DROP TRIGGER bitacora_sin_cambios")
    bd.execute("UPDATE bitacora SET datos_json = '{}' WHERE id = 1")
    assert bitacora.verificar_cadena(bd) == 1
