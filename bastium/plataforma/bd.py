"""Base de datos local SQLite (ADR-009): `sqlite3` de la biblioteca estándar, sin ORM.

- Dinero como TEXTO decimal (SQLite convertiría NUMERIC a binario) y fechas como texto ISO.
- `despacho_id` en las tablas de negocio desde el día 1 (varios despachos en un servidor).
- Migraciones numeradas por `PRAGMA user_version`, cada una en su transacción. Nunca se edita
  una migración publicada: se agrega la siguiente.
- La bitácora es inmodificable: disparadores que impiden UPDATE y DELETE.
- Pasar a PostgreSQL (solo si hay escritura concurrente de varios usuarios) = reescribir los
  repositorios; el dominio no cambia.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

MIGRACIONES: tuple[str, ...] = (
    # 001 · esquema inicial de la suite
    """
    CREATE TABLE despachos (
        id INTEGER PRIMARY KEY,
        nombre TEXT NOT NULL,
        creado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now'))
    );
    INSERT INTO despachos (id, nombre) VALUES (1, 'Despacho principal');

    CREATE TABLE usuarios (
        id INTEGER PRIMARY KEY,
        despacho_id INTEGER NOT NULL REFERENCES despachos(id),
        nombre TEXT NOT NULL,
        correo TEXT,
        rol TEXT NOT NULL CHECK (rol IN ('administrador','abogado','auxiliar','consulta')),
        activo INTEGER NOT NULL DEFAULT 1
    );
    INSERT INTO usuarios (id, despacho_id, nombre, rol) VALUES (1, 1, 'Abogado titular',
        'administrador');

    CREATE TABLE clientes (
        id INTEGER PRIMARY KEY,
        despacho_id INTEGER NOT NULL REFERENCES despachos(id),
        tipo_persona TEXT NOT NULL DEFAULT 'natural'
            CHECK (tipo_persona IN ('natural','juridica')),
        nombre TEXT NOT NULL,
        documento_tipo TEXT NOT NULL DEFAULT 'CC',
        documento_numero TEXT,
        genero TEXT NOT NULL DEFAULT 'X' CHECK (genero IN ('F','M','X')),
        telefono TEXT, correo TEXT, direccion TEXT, ciudad TEXT,
        condicion_especial TEXT,
        autorizacion_datos_fecha TEXT,
        canal_preferido TEXT NOT NULL DEFAULT 'telefono',
        frecuencia_contacto_dias INTEGER NOT NULL DEFAULT 7,
        notas TEXT,
        creado_en TEXT NOT NULL,
        UNIQUE (despacho_id, documento_tipo, documento_numero)
    );

    CREATE TABLE casos (
        id INTEGER PRIMARY KEY,
        despacho_id INTEGER NOT NULL REFERENCES despachos(id),
        codigo TEXT NOT NULL UNIQUE,
        cliente_id INTEGER NOT NULL REFERENCES clientes(id),
        area TEXT NOT NULL,
        tipo_proceso TEXT NOT NULL,
        rol_cliente TEXT NOT NULL DEFAULT 'demandante',
        titulo TEXT NOT NULL,
        descripcion TEXT NOT NULL DEFAULT '',
        estado TEXT NOT NULL DEFAULT 'abierto',
        etapa TEXT NOT NULL,
        radicado TEXT,
        despacho_judicial TEXT,
        enlace_expediente TEXT,
        carpeta_expediente TEXT,
        responsable_id INTEGER REFERENCES usuarios(id),
        perfil_calendario TEXT NOT NULL DEFAULT 'JUDICIAL_ORDINARIO',
        datos_json TEXT NOT NULL DEFAULT '{}',
        creado_en TEXT NOT NULL,
        actualizado_en TEXT NOT NULL
    );
    CREATE INDEX ix_casos_cliente ON casos(cliente_id);
    CREATE INDEX ix_casos_radicado ON casos(radicado);

    CREATE TABLE partes (
        id INTEGER PRIMARY KEY,
        caso_id INTEGER NOT NULL REFERENCES casos(id) ON DELETE CASCADE,
        rol TEXT NOT NULL,
        tipo_persona TEXT NOT NULL DEFAULT 'natural',
        nombre TEXT NOT NULL,
        documento_tipo TEXT, documento_numero TEXT,
        genero TEXT NOT NULL DEFAULT 'X',
        direccion TEXT, correo TEXT, telefono TEXT,
        fecha_nacimiento TEXT
    );
    CREATE INDEX ix_partes_caso ON partes(caso_id);
    CREATE INDEX ix_partes_documento ON partes(documento_numero);

    CREATE TABLE relatos (
        id INTEGER PRIMARY KEY,
        caso_id INTEGER NOT NULL REFERENCES casos(id) ON DELETE CASCADE,
        texto TEXT NOT NULL,
        extraccion_json TEXT,
        creado_en TEXT NOT NULL
    );

    CREATE TABLE hechos (
        id INTEGER PRIMARY KEY,
        caso_id INTEGER NOT NULL REFERENCES casos(id) ON DELETE CASCADE,
        orden INTEGER NOT NULL,
        texto TEXT NOT NULL,
        fecha_hecho TEXT,
        fuente TEXT NOT NULL DEFAULT 'relato',
        evidencia TEXT,
        creado_en TEXT NOT NULL
    );
    CREATE INDEX ix_hechos_caso ON hechos(caso_id, orden);

    CREATE TABLE actuaciones (
        id INTEGER PRIMARY KEY,
        caso_id INTEGER NOT NULL REFERENCES casos(id) ON DELETE CASCADE,
        fecha TEXT NOT NULL,
        tipo TEXT NOT NULL,
        descripcion TEXT NOT NULL,
        anotacion TEXT NOT NULL DEFAULT '',
        origen TEXT NOT NULL CHECK (origen IN ('manual','rama_judicial','carpeta','correo')),
        id_externo TEXT,
        huella TEXT NOT NULL,
        estado TEXT NOT NULL DEFAULT 'propuesta'
            CHECK (estado IN ('propuesta','confirmada','descartada')),
        fecha_notificacion TEXT,
        clasificacion_json TEXT,
        confirmada_por INTEGER REFERENCES usuarios(id),
        creado_en TEXT NOT NULL,
        UNIQUE (caso_id, huella)
    );
    CREATE INDEX ix_actuaciones_caso ON actuaciones(caso_id, fecha);

    CREATE TABLE terminos (
        id INTEGER PRIMARY KEY,
        caso_id INTEGER NOT NULL REFERENCES casos(id) ON DELETE CASCADE,
        actuacion_id INTEGER REFERENCES actuaciones(id),
        descripcion TEXT NOT NULL,
        fecha_inicio TEXT NOT NULL,
        cantidad INTEGER NOT NULL,
        unidad TEXT NOT NULL CHECK (unidad IN ('dias','meses','anios')),
        perfil TEXT NOT NULL,
        vencimiento TEXT NOT NULL,
        norma TEXT NOT NULL DEFAULT '',
        provisional INTEGER NOT NULL DEFAULT 0,
        estado TEXT NOT NULL DEFAULT 'abierto' CHECK (estado IN ('abierto','cumplido','anulado')),
        traza_json TEXT NOT NULL DEFAULT '[]',
        alertas_json TEXT NOT NULL DEFAULT '[]',
        creado_en TEXT NOT NULL
    );
    CREATE INDEX ix_terminos_vence ON terminos(estado, vencimiento);

    CREATE TABLE liquidaciones (
        id INTEGER PRIMARY KEY,
        caso_id INTEGER NOT NULL REFERENCES casos(id) ON DELETE CASCADE,
        tipo TEXT NOT NULL,
        entrada_json TEXT NOT NULL,
        resultado_json TEXT NOT NULL,
        huella TEXT NOT NULL,
        motor_version TEXT NOT NULL,
        creado_en TEXT NOT NULL
    );

    CREATE TABLE contactos (
        id INTEGER PRIMARY KEY,
        cliente_id INTEGER NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
        caso_id INTEGER REFERENCES casos(id),
        fecha_hora TEXT NOT NULL,
        canal TEXT NOT NULL,
        sentido TEXT NOT NULL CHECK (sentido IN ('entrante','saliente')),
        resumen TEXT NOT NULL,
        lo_informado TEXT NOT NULL DEFAULT '',
        usuario_id INTEGER REFERENCES usuarios(id),
        creado_en TEXT NOT NULL
    );
    CREATE INDEX ix_contactos_cliente ON contactos(cliente_id, fecha_hora);

    CREATE TABLE compromisos (
        id INTEGER PRIMARY KEY,
        cliente_id INTEGER NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
        caso_id INTEGER REFERENCES casos(id),
        contacto_id INTEGER REFERENCES contactos(id),
        descripcion TEXT NOT NULL,
        responsable TEXT NOT NULL CHECK (responsable IN ('despacho','cliente')),
        vence TEXT,
        estado TEXT NOT NULL DEFAULT 'pendiente'
            CHECK (estado IN ('pendiente','cumplido','cancelado')),
        cumplido_en TEXT,
        creado_en TEXT NOT NULL
    );

    CREATE TABLE documentos (
        id INTEGER PRIMARY KEY,
        caso_id INTEGER NOT NULL REFERENCES casos(id) ON DELETE CASCADE,
        plantilla TEXT NOT NULL,
        titulo TEXT NOT NULL,
        version INTEGER NOT NULL,
        ruta TEXT NOT NULL,
        huella TEXT NOT NULL,
        estado TEXT NOT NULL DEFAULT 'borrador'
            CHECK (estado IN ('borrador','verificado','con_observaciones','bloqueado','radicado')),
        informe_json TEXT,
        creado_en TEXT NOT NULL,
        UNIQUE (caso_id, plantilla, version)
    );

    CREATE TABLE corpus_documentos (
        id INTEGER PRIMARY KEY,
        coleccion TEXT NOT NULL,
        titulo TEXT NOT NULL,
        tipo TEXT NOT NULL CHECK (tipo IN ('norma','sentencia','doctrina','concepto','otro')),
        referencia TEXT NOT NULL,
        fuente_url TEXT,
        ruta TEXT NOT NULL,
        huella TEXT NOT NULL UNIQUE,
        verificado INTEGER NOT NULL DEFAULT 0,
        creado_en TEXT NOT NULL
    );
    CREATE INDEX ix_corpus_ref ON corpus_documentos(referencia);

    CREATE TABLE fragmentos (
        id INTEGER PRIMARY KEY,
        documento_id INTEGER NOT NULL REFERENCES corpus_documentos(id) ON DELETE CASCADE,
        ubicacion TEXT NOT NULL,
        texto TEXT NOT NULL
    );
    CREATE INDEX ix_fragmentos_doc ON fragmentos(documento_id, ubicacion);
    CREATE VIRTUAL TABLE fragmentos_fts USING fts5(
        texto, content='fragmentos', content_rowid='id', tokenize='unicode61 remove_diacritics 2'
    );
    CREATE TRIGGER fragmentos_ai AFTER INSERT ON fragmentos BEGIN
        INSERT INTO fragmentos_fts(rowid, texto) VALUES (new.id, new.texto);
    END;
    CREATE TRIGGER fragmentos_ad AFTER DELETE ON fragmentos BEGIN
        INSERT INTO fragmentos_fts(fragmentos_fts, rowid, texto)
            VALUES ('delete', old.id, old.texto);
    END;

    CREATE TABLE notas_cuaderno (
        id INTEGER PRIMARY KEY,
        coleccion TEXT NOT NULL,
        caso_id INTEGER REFERENCES casos(id),
        pregunta TEXT NOT NULL,
        respuesta TEXT NOT NULL,
        origen TEXT NOT NULL DEFAULT 'notebooklm',
        citas_json TEXT NOT NULL DEFAULT '[]',
        creado_en TEXT NOT NULL
    );

    CREATE TABLE vigilancias (
        id INTEGER PRIMARY KEY,
        caso_id INTEGER NOT NULL REFERENCES casos(id) ON DELETE CASCADE,
        fuente TEXT NOT NULL CHECK (fuente IN ('rama_judicial','carpeta')),
        parametro TEXT NOT NULL,
        id_externo TEXT,
        ultima_consulta TEXT,
        ultima_huella TEXT,
        ultima_fecha_actuacion TEXT,
        errores_consecutivos INTEGER NOT NULL DEFAULT 0,
        activa INTEGER NOT NULL DEFAULT 1,
        UNIQUE (caso_id, fuente, parametro)
    );

    CREATE TABLE notificaciones (
        id INTEGER PRIMARY KEY,
        usuario_id INTEGER REFERENCES usuarios(id),
        caso_id INTEGER REFERENCES casos(id),
        nivel TEXT NOT NULL CHECK (nivel IN ('informativa','advertencia','urgente')),
        titulo TEXT NOT NULL,
        cuerpo TEXT NOT NULL,
        enlace TEXT,
        leida INTEGER NOT NULL DEFAULT 0,
        canales_json TEXT NOT NULL DEFAULT '[]',
        creado_en TEXT NOT NULL
    );
    CREATE INDEX ix_notificaciones_pendientes ON notificaciones(leida, creado_en);

    CREATE TABLE consumo_ia (
        id INTEGER PRIMARY KEY,
        fecha TEXT NOT NULL,
        tarea TEXT NOT NULL,
        proveedor TEXT NOT NULL,
        modelo TEXT NOT NULL,
        tokens_entrada INTEGER NOT NULL DEFAULT 0,
        tokens_salida INTEGER NOT NULL DEFAULT 0,
        desde_cache INTEGER NOT NULL DEFAULT 0,
        caso_id INTEGER
    );
    CREATE INDEX ix_consumo_fecha ON consumo_ia(fecha);

    CREATE TABLE cache_ia (
        clave TEXT PRIMARY KEY,
        respuesta TEXT NOT NULL,
        creado_en TEXT NOT NULL
    );

    CREATE TABLE bandeja_salida (
        id INTEGER PRIMARY KEY,
        tipo TEXT NOT NULL,
        datos_json TEXT NOT NULL,
        creado_en TEXT NOT NULL,
        procesado_en TEXT,
        intentos INTEGER NOT NULL DEFAULT 0,
        error TEXT
    );

    CREATE TABLE bitacora (
        id INTEGER PRIMARY KEY,
        fecha TEXT NOT NULL,
        usuario_id INTEGER,
        accion TEXT NOT NULL,
        entidad TEXT NOT NULL,
        entidad_id TEXT,
        datos_json TEXT NOT NULL,
        huella_anterior TEXT NOT NULL,
        huella TEXT NOT NULL
    );
    CREATE TRIGGER bitacora_sin_cambios BEFORE UPDATE ON bitacora BEGIN
        SELECT RAISE(ABORT, 'La bitácora es inmodificable');
    END;
    CREATE TRIGGER bitacora_sin_borrado BEFORE DELETE ON bitacora BEGIN
        SELECT RAISE(ABORT, 'La bitácora es inmodificable');
    END;
    """,
)


def conectar(ruta: Path | str) -> sqlite3.Connection:
    """Conexión con llaves foráneas, WAL y espera ante bloqueo. `:memory:` para pruebas."""
    conexion = sqlite3.connect(str(ruta), timeout=10, isolation_level=None,
                               check_same_thread=False)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.execute("PRAGMA busy_timeout = 10000")
    if str(ruta) != ":memory:":
        conexion.execute("PRAGMA journal_mode = WAL")
        conexion.execute("PRAGMA synchronous = NORMAL")
    return conexion


def migrar(conexion: sqlite3.Connection) -> int:
    """Aplica las migraciones pendientes; devuelve la versión final."""
    version = conexion.execute("PRAGMA user_version").fetchone()[0]
    for numero, script in enumerate(MIGRACIONES[version:], start=version + 1):
        conexion.execute("BEGIN IMMEDIATE")
        try:
            for sentencia in _sentencias(script):
                conexion.execute(sentencia)
            conexion.execute(f"PRAGMA user_version = {numero}")
            conexion.execute("COMMIT")
        except Exception:
            conexion.execute("ROLLBACK")
            raise
    return conexion.execute("PRAGMA user_version").fetchone()[0]


def _sentencias(script: str) -> list[str]:
    """Divide un script respetando los bloques BEGIN ... END de los disparadores."""
    sentencias, actual = [], ""
    for linea in script.splitlines(keepends=True):
        actual += linea
        if sqlite3.complete_statement(actual):
            if actual.strip():
                sentencias.append(actual.strip())
            actual = ""
    if actual.strip():
        raise ValueError(f"Sentencia SQL incompleta en la migración: {actual[:80]}")
    return sentencias


@contextmanager
def transaccion(conexion: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Unidad de trabajo: todo o nada. Anidable (usa SAVEPOINT si ya hay transacción)."""
    if conexion.in_transaction:
        nombre = f"sp_{id(conexion)}_{conexion.total_changes}"
        conexion.execute(f"SAVEPOINT {nombre}")
        try:
            yield conexion
            conexion.execute(f"RELEASE {nombre}")
        except Exception:
            conexion.execute(f"ROLLBACK TO {nombre}")
            conexion.execute(f"RELEASE {nombre}")
            raise
        return
    conexion.execute("BEGIN IMMEDIATE")
    try:
        yield conexion
        conexion.execute("COMMIT")
    except Exception:
        conexion.execute("ROLLBACK")
        raise
