import pytest

# Capas opcionales: el motor puro (app/engine, app/domain, bastium_api) se prueba tambien en
# entornos headless sin Qt ni SQLAlchemy. Con las dependencias presentes (CI completo y
# desarrollo local) el comportamiento de los fixtures es identico al original.
try:
    from PySide6.QtCore import QSettings
except ImportError:  # pragma: no cover - solo en entornos sin Qt
    QSettings = None

try:
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import close_all_sessions, sessionmaker
    from sqlalchemy.pool import Pool

    import database.database as database_module
    import database.session as session_module
    from database.models import Base
except ImportError:  # pragma: no cover - solo en entornos sin SQLAlchemy
    create_engine = None

# Conexiones SQLite que abre SQLAlchemy durante la prueba en curso (cualquier engine: el de la
# fixture de abajo, los de los ayudantes o los que una prueba crea por su cuenta). Al terminar
# la prueba se cierran las que sigan abiertas: sin esto, Python las cierra mas tarde en el
# recolector de basura y avisa "ResourceWarning: unclosed database" en otra prueba (#68).
_CONEXIONES_ABIERTAS: list = []

if create_engine is not None:

    @event.listens_for(Pool, "connect")
    def _registrar_conexion(conexion_dbapi, _registro):
        _CONEXIONES_ABIERTAS.append(conexion_dbapi)


@pytest.fixture(autouse=True)
def _qsettings_aislado(tmp_path):
    """
    Aisla cada test de la configuracion QSettings real del sistema (Sprint 37:
    persistencia de geometria de ventana en MainWindow). Sin esto, cualquier test
    que construya MainWindow (docenas, en tests/views/test_main_window.py y otros)
    leeria y escribiria el archivo .ini real del usuario (ej. %APPDATA%/BASTIUM/
    BASTIUM.ini en Windows) cada vez que se corre la suite.

    QSettings.setPath() es un override global por (formato, alcance) -- redirige
    CUALQUIER QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, ...)
    a `tmp_path`, sin importar que organizacion/aplicacion se le pase, asi que no
    hace falta parchear QCoreApplication.organizationName()/applicationName() por
    separado. `tmp_path` es unico por test, asi que tampoco hay fuga entre tests.
    """
    if QSettings is None:
        return
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))


@pytest.fixture(autouse=True)
def _db_en_memoria_por_defecto(monkeypatch):
    """
    Aisla cada test de bastium.db (el archivo real en disco, gitignored y de
    estado no garantizado en un checkout limpio o en CI): crea un engine
    SQLite en memoria nuevo por test, crea el esquema completo, y parchea
    tanto database.database.engine como database.session.SessionLocal para
    que todo el codigo de produccion (incluidos scripts como
    migrate_parametros_legales.migrar(), que llama a init_db() y por lo
    tanto lee database.database.engine directamente) opere sobre esa base
    aislada.

    Sprint 28 (hallazgo 7): antes de esto, este mismo bloque
    (create_engine(...) + monkeypatch.setattr(session_module,
    "SessionLocal", ...)) estaba duplicado literalmente en 13+ archivos de
    test fuera de tests/views/. Movida aqui desde tests/views/conftest.py
    (donde vivia con este mismo nombre, sin el parche de
    database.database.engine -- innecesario para las vistas, que solo pasan
    por session_module) para que aplique a todo el arbol de tests.
    """
    if create_engine is None:
        yield
        return
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(database_module, "engine", engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )
    yield
    # Sprint 126 (#68): cerrar las conexiones del pool del engine en memoria al
    # terminar cada test. Sin esto, la conexion SQLite quedaba abierta hasta el
    # garbage collector y generaba miles de "ResourceWarning: unclosed database".
    #
    # 2026-12-08 (seguimiento de #68): con eso solo quedaban ~680 avisos en la corrida
    # con cobertura, por dos huecos: (1) una sesion que la prueba o el codigo deja
    # abierta retiene su conexion y `dispose()` no la cierra; (2) los ayudantes que
    # crean su propio engine (`crear_sesion_en_memoria` en tests/views/conftest.py y
    # los de tests/views/expediente_detalle/ayudas.py) lo dejan en
    # `session_module.SessionLocal` y nadie lo cerraba. Esta fixture corre su cierre
    # antes de que `monkeypatch` deshaga los parches, asi que todavia ve ese engine.
    close_all_sessions()
    actual = getattr(session_module.SessionLocal, "kw", {}).get("bind")
    for motor in {engine, actual} - {None}:
        motor.dispose()
    while _CONEXIONES_ABIERTAS:
        try:
            _CONEXIONES_ABIERTAS.pop().close()
        except Exception:  # noqa: BLE001 -- ya cerrada o de otro hilo: no hay nada que liberar
            pass
