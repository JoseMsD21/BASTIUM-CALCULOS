import sqlite3
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import database.database as database_module
import database.session as session_module
from database.models import (
    AreaDerecho,
    Base,
    Expediente,
    Obligacion,
    ParametroLegal,
    TipoObligacion,
)


def _crear_bd_con_esquema_desactualizado(db_path: Path) -> None:
    """Crea el esquema completo actual y luego elimina las 5 columnas que los
    Sprints 18/19/20 agregaron al modelo `Obligacion` pero que nunca se
    migraron en una bastium.db real del usuario -- reproduce exactamente el
    bug reportado: sqlite3.OperationalError: no such column:
    obligaciones.costas_tipo_proceso."""
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    for columna in (
        "costas_tipo_proceso",
        "costas_instancia",
        "interes_sobre_capital_indexado",
        "anatocismo_demanda_judicial",
        "anatocismo_fecha_acuerdo",
        "tipo_reajuste_anual",
        "obligacion_padre_id",
    ):
        con.execute(f"ALTER TABLE obligaciones DROP COLUMN {columna}")
    con.commit()
    con.close()


def _apuntar_session_module_a(engine, monkeypatch) -> None:
    monkeypatch.setattr(database_module, "engine", engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )


@contextmanager
def _sesion_para(db_path: Path):
    """Sesion SQLAlchemy ad hoc apuntando directamente a db_path -- a
    diferencia de _apuntar_session_module_a(), no toca el engine global de
    database.database ni el SessionLocal de database.session. Sirve para
    verificar, tras el fix del Sprint 52, que migrate_parametros_legales.migrar()
    ya siembra en db_path por si solo (via su propio engine ad hoc) sin que el
    test necesite redirigir el engine global para poder leer el resultado.

    Context manager (en vez de devolver solo la sesion) para garantizar que
    tanto la Session como el Engine SQLite ad hoc se cierren siempre --
    dejarlos a merced del GC produce ResourceWarning: unclosed database y, en
    Windows, PermissionError intermitente al limpiar tmp_path."""
    engine = create_engine(f"sqlite:///{db_path}")
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_aplicar_migraciones_pendientes_agrega_las_columnas_faltantes_de_obligaciones(tmp_path):
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "vieja.db"
    _crear_bd_con_esquema_desactualizado(db_path)

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    for columna in (
        "costas_tipo_proceso",
        "costas_instancia",
        "interes_sobre_capital_indexado",
        "anatocismo_demanda_judicial",
        "anatocismo_fecha_acuerdo",
        "tipo_reajuste_anual",
        "obligacion_padre_id",
    ):
        assert columna in columnas


def test_aplicar_migraciones_pendientes_agrega_fecha_providencia_costas(tmp_path):
    """Sprint 18 (ultraactividad CPC->CGP): una bastium.db creada antes de este
    sprint no tiene la columna fecha_providencia_costas -- mismo criterio que
    las columnas de costas_tipo_proceso/costas_instancia arriba."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "sin_fecha_providencia_costas.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN fecha_providencia_costas")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert "fecha_providencia_costas" in columnas


def test_aplicar_migraciones_pendientes_agrega_es_smmlv(tmp_path):
    """Sprint 44, punto 1: una bastium.db creada antes de este sprint no tiene
    la columna es_smmlv -- aplicar_migraciones_pendientes() debe agregarla,
    mismo criterio que las 5 columnas de Sprints 18/19/20 arriba."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "sin_es_smmlv.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN es_smmlv")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert "es_smmlv" in columnas


def test_aplicar_migraciones_pendientes_agrega_columnas_del_sprint_47(tmp_path):
    """Sprint 47 (recalculo historico post-Sprint-30): una bastium.db creada
    antes de este sprint no tiene expedientes.estado_procesal ni las 3
    columnas nuevas de audit_logs -- aplicar_migraciones_pendientes() debe
    agregarlas, mismo criterio que es_smmlv arriba."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "sin_sprint47.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE expedientes DROP COLUMN estado_procesal")
    con.execute("ALTER TABLE audit_logs DROP COLUMN obsoleto_requiere_recalculo")
    con.execute("ALTER TABLE audit_logs DROP COLUMN liquidacion_anterior_id")
    con.execute("ALTER TABLE audit_logs DROP COLUMN motivo_recalculo")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas_expedientes = {fila[1] for fila in con.execute("PRAGMA table_info(expedientes)")}
    columnas_audit_logs = {fila[1] for fila in con.execute("PRAGMA table_info(audit_logs)")}
    con.close()
    assert "estado_procesal" in columnas_expedientes
    assert "obsoleto_requiere_recalculo" in columnas_audit_logs
    assert "liquidacion_anterior_id" in columnas_audit_logs
    assert "motivo_recalculo" in columnas_audit_logs


def test_migracion_reajuste_anual_agrega_columnas_con_default_ninguno_y_null(tmp_path):
    """Task 1 del Sprint 41: una fila de obligaciones ya existente (creada bajo el
    esquema viejo, sin tipo_reajuste_anual/obligacion_padre_id) debe quedar con
    tipo_reajuste_anual='NINGUNO' (mismo default que el modelo SQLAlchemy,
    TipoReajusteAnual.NINGUNO) y obligacion_padre_id=NULL despues de migrar --
    nunca None/obligatorio en filas legadas."""
    from database.migraciones.migrate_reajuste_anual_familia import migrar

    db_path = tmp_path / "reajuste_anual.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN tipo_reajuste_anual")
    con.execute("ALTER TABLE obligaciones DROP COLUMN obligacion_padre_id")
    con.execute(
        "INSERT INTO expedientes (radicado, demandante, demandado, area_derecho, "
        "fecha_corte_default) VALUES ('X-1', 'A', 'B', 'CIVIL_FAMILIA', '2026-01-01')"
    )
    con.execute(
        "INSERT INTO obligaciones (expediente_id, tipo, concepto, categoria, "
        "fecha_origen, valor, tasa_efectiva_anual, pagada, aplica_indexacion_ipc, "
        "interes_sobre_capital_indexado, moneda, anatocismo_demanda_judicial, "
        "sancion_agravada, incluir_seguridad_social, es_smmlv) VALUES "
        "(1, 'PUNTUAL', 'Cuota alimentaria', 'CHILD_SUPPORT', '2026-01-01', "
        "'100000.00', '6.00', 0, 0, 0, 'COP', 0, 0, 0, 0)"
    )
    con.commit()
    con.close()

    aplico = migrar(db_path)
    assert aplico is True

    con = sqlite3.connect(db_path)
    fila = con.execute(
        "SELECT tipo_reajuste_anual, obligacion_padre_id FROM obligaciones"
    ).fetchone()
    con.close()
    assert fila == ("NINGUNO", None)

    # Idempotencia: correrla de nuevo no vuelve a alterar nada ni rompe.
    assert migrar(db_path) is False


def test_migracion_fechas_anuales_fijas_agrega_columnas_con_default_mensual_y_null(tmp_path):
    """Sprint 73: una fila de obligaciones ya existente (creada bajo el esquema
    viejo, sin tipo_recurrencia/fechas_anuales_fijas) debe quedar con
    tipo_recurrencia='MENSUAL' (mismo default que el modelo SQLAlchemy,
    TipoRecurrencia.MENSUAL) y fechas_anuales_fijas=NULL despues de migrar --
    mismo criterio que test_migracion_reajuste_anual_agrega_columnas_con_default_ninguno_y_null
    (Sprint 41) para tipo_reajuste_anual/obligacion_padre_id."""
    from database.migraciones.migrate_fechas_anuales_fijas import migrar

    db_path = tmp_path / "fechas_anuales_fijas.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN tipo_recurrencia")
    con.execute("ALTER TABLE obligaciones DROP COLUMN fechas_anuales_fijas")
    con.execute(
        "INSERT INTO expedientes (radicado, demandante, demandado, area_derecho, "
        "fecha_corte_default) VALUES ('X-1', 'A', 'B', 'CIVIL_FAMILIA', '2026-01-01')"
    )
    con.execute(
        "INSERT INTO obligaciones (expediente_id, tipo, concepto, categoria, "
        "fecha_origen, valor, tasa_efectiva_anual, pagada, aplica_indexacion_ipc, "
        "interes_sobre_capital_indexado, moneda, anatocismo_demanda_judicial, "
        "sancion_agravada, incluir_seguridad_social, es_smmlv, tipo_reajuste_anual) VALUES "
        "(1, 'PUNTUAL', 'Cuota alimentaria', 'CHILD_SUPPORT', '2026-01-01', "
        "'100000.00', '6.00', 0, 0, 0, 'COP', 0, 0, 0, 0, 'NINGUNO')"
    )
    con.commit()
    con.close()

    aplico = migrar(db_path)
    assert aplico is True

    con = sqlite3.connect(db_path)
    fila = con.execute(
        "SELECT tipo_recurrencia, fechas_anuales_fijas FROM obligaciones"
    ).fetchone()
    con.close()
    assert fila == ("MENSUAL", None)

    # Idempotencia: correrla de nuevo no vuelve a alterar nada ni rompe.
    assert migrar(db_path) is False


def test_aplicar_migraciones_pendientes_agrega_columnas_del_sprint_73(tmp_path):
    """Complemento del test anterior: aplicar_migraciones_pendientes() (el
    punto de entrada real llamado en cada arranque de la app) tambien debe
    agregar tipo_recurrencia/fechas_anuales_fijas, no solo el script suelto."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "sin_sprint73.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN tipo_recurrencia")
    con.execute("ALTER TABLE obligaciones DROP COLUMN fechas_anuales_fijas")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert "tipo_recurrencia" in columnas
    assert "fechas_anuales_fijas" in columnas


def test_aplicar_migraciones_pendientes_agrega_columnas_del_sprint_43(tmp_path):
    """Complemento del patron del Sprint 73: aplicar_migraciones_pendientes()
    tambien debe agregar pacto_expreso_indexacion/protegida_inflacion_uvr
    (Sprint 43 -- indexacion IPC en Comercial/Tributario) a una base sin ellas."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "sin_sprint43.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN pacto_expreso_indexacion")
    con.execute("ALTER TABLE obligaciones DROP COLUMN protegida_inflacion_uvr")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert "pacto_expreso_indexacion" in columnas
    assert "protegida_inflacion_uvr" in columnas


def test_aplicar_migraciones_pendientes_agrega_columnas_sprint92(tmp_path):
    """Sprint 92 (indemnizacion por despido injustificado, Art. 64 CST): una
    bastium.db creada antes de este sprint no tiene tipo_contrato_laboral/
    despido_injustificado/fecha_fin_pactada en obligaciones --
    aplicar_migraciones_pendientes() debe agregarlas, mismo criterio que
    pacto_expreso_indexacion/protegida_inflacion_uvr (Sprint 43) arriba."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "sin_sprint92.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN tipo_contrato_laboral")
    con.execute("ALTER TABLE obligaciones DROP COLUMN despido_injustificado")
    con.execute("ALTER TABLE obligaciones DROP COLUMN fecha_fin_pactada")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert "tipo_contrato_laboral" in columnas
    assert "despido_injustificado" in columnas
    assert "fecha_fin_pactada" in columnas


def test_aplicar_migraciones_pendientes_agrega_columnas_sprint96(tmp_path):
    """Sprint 117 (regresion): `database/migraciones/migrate_salario_domestico_sprint96.py`
    existia pero `aplicar_migraciones_pendientes()` nunca lo llamaba -- una
    bastium.db anterior al Sprint 96 fallaba al abrir la app con
    `no such column: obligaciones.salario_diario` (el Dashboard fue el primero
    en tocarla). Debe agregar salario_diario y dias_laborados_semana."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "sin_sprint96.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN salario_diario")
    con.execute("ALTER TABLE obligaciones DROP COLUMN dias_laborados_semana")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert "salario_diario" in columnas
    assert "dias_laborados_semana" in columnas


def test_migracion_dismissal_indemnity_sprint92_es_idempotente(tmp_path):
    from database.migraciones.migrate_dismissal_indemnity_sprint92 import migrar

    db_path = tmp_path / "dismissal_indemnity_sprint92.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    assert migrar(db_path) is False  # las columnas ya existen via el modelo actual

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN tipo_contrato_laboral")
    con.execute("ALTER TABLE obligaciones DROP COLUMN despido_injustificado")
    con.execute("ALTER TABLE obligaciones DROP COLUMN fecha_fin_pactada")
    con.commit()
    con.close()

    assert migrar(db_path) is True
    assert migrar(db_path) is False  # segunda corrida: ya no hay nada que alterar


def test_migracion_indexacion_ipc_areas_sprint43_es_idempotente(tmp_path):
    from database.migraciones.migrate_indexacion_ipc_areas_sprint43 import migrar

    db_path = tmp_path / "indexacion_ipc_sprint43.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    assert migrar(db_path) is False  # las columnas ya existen via el modelo actual

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN pacto_expreso_indexacion")
    con.execute("ALTER TABLE obligaciones DROP COLUMN protegida_inflacion_uvr")
    con.commit()
    con.close()

    assert migrar(db_path) is True
    assert migrar(db_path) is False  # segunda corrida: ya no hay nada que alterar


def test_aplicar_migraciones_pendientes_siembra_parametros_legales(tmp_path):
    """Sprint 52: ya no hace falta _apuntar_session_module_a -- desde el fix,
    migrate_parametros_legales.migrar(db_path) siembra directamente en
    db_path via su propio engine ad hoc, asi que basta con leer ese mismo
    archivo con una sesion aparte para verificar el resultado."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "nueva.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    aplicar_migraciones_pendientes(db_path)

    with _sesion_para(db_path) as session:
        claves = {fila.clave for fila in session.query(ParametroLegal).all()}
    # 39 claves de migrar_parametros_legales + IPC_VARIACION_ANUAL (Sprint 58,
    # sembrada por separado via migrar_ipc_variacion_anual) + AUXILIO_TRANSPORTE
    # (Sprint 96, seguimiento, sembrada por migrar_parametros_legales).
    assert len(claves) == 41


def test_aplicar_migraciones_pendientes_es_idempotente(tmp_path):
    """Sprint 52: idem -- ya no hace falta _apuntar_session_module_a."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "idempotente.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    aplicar_migraciones_pendientes(db_path)
    with _sesion_para(db_path) as session:
        total_filas_primera_vez = session.query(ParametroLegal).count()

    aplicar_migraciones_pendientes(db_path)
    with _sesion_para(db_path) as session:
        total_filas_segunda_vez = session.query(ParametroLegal).count()

    assert total_filas_segunda_vez == total_filas_primera_vez


def test_aplicar_migraciones_pendientes_siembra_parametros_legales_en_db_path(tmp_path):
    """Regresion Sprint 52 (hallazgo 3): antes del fix, migrar_parametros_legales()
    ignoraba por completo el db_path que aplicar_migraciones_pendientes() le
    pasa a las otras 10 migraciones, y sembraba siempre contra el engine
    global de database.database. Este test NO parchea ese engine global de
    ninguna forma (a diferencia de _apuntar_session_module_a, usado en otros
    tests de este archivo) y verifica el resultado con sqlite3 crudo sobre
    db_path, para que sea imposible que pase "por accidente" contra otra
    base: si el bug reaparece, parametros_legales en db_path queda vacia."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "aislada.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    (total_claves,) = con.execute(
        "SELECT COUNT(DISTINCT clave) FROM parametros_legales"
    ).fetchone()
    con.close()
    # 39 claves de migrar_parametros_legales + IPC_VARIACION_ANUAL (Sprint 58)
    # + AUXILIO_TRANSPORTE (Sprint 96, seguimiento).
    assert total_claves == 41


def test_aplicar_migraciones_pendientes_agrega_los_indices_de_rendimiento(tmp_path):
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "indices.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("DROP INDEX IF EXISTS ix_obligaciones_expediente_id")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    indices = {fila[1] for fila in con.execute("PRAGMA index_list(obligaciones)")}
    con.close()
    assert "ix_obligaciones_expediente_id" in indices


def test_migrar_parametros_area_unidad_agrega_columnas_y_completa_filas_legadas(tmp_path):
    """Sprint 57: una bastium.db creada antes de este sprint no tiene las
    columnas areas_derecho/unidad -- el script debe agregarlas (nullable, sin
    DEFAULT unico posible porque el valor varia por clave) y completarlas para
    cualquier fila ya sembrada, segun AREA_UNIDAD_POR_CLAVE."""
    from app.services.areas_parametro import deserializar_areas
    from database.migraciones.migrate_parametros_area_unidad import migrar
    from database.models import AreaDerecho

    db_path = tmp_path / "sin_area_unidad.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE parametros_legales DROP COLUMN areas_derecho")
    con.execute("ALTER TABLE parametros_legales DROP COLUMN unidad")
    con.execute(
        "INSERT INTO parametros_legales "
        "(clave, valor, vigente_desde, usuario, creado_en, creado_por_sistema) "
        "VALUES ('SMLMV', '1750905.00', '2026-01-01', 'test', '2026-01-01 00:00:00', 0)"
    )
    con.execute(
        "INSERT INTO parametros_legales "
        "(clave, valor, vigente_desde, usuario, creado_en, creado_por_sistema) "
        "VALUES ('USURA_MULTIPLICADOR', '1.5', '1990-01-01', 'test', '2026-01-01 00:00:00', 0)"
    )
    con.commit()
    con.close()

    aplico = migrar(db_path)
    assert aplico is True

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(parametros_legales)")}
    assert "areas_derecho" in columnas
    assert "unidad" in columnas

    fila_smlmv = con.execute(
        "SELECT areas_derecho, unidad FROM parametros_legales WHERE clave = 'SMLMV'"
    ).fetchone()
    fila_usura = con.execute(
        "SELECT areas_derecho, unidad FROM parametros_legales WHERE clave = 'USURA_MULTIPLICADOR'"
    ).fetchone()
    con.close()

    assert deserializar_areas(fila_smlmv[0]) == [
        AreaDerecho.CIVIL_FAMILIA,
        AreaDerecho.LABORAL,
        AreaDerecho.SANCIONATORIO,
        AreaDerecho.COMERCIAL,
        AreaDerecho.HONORARIOS,
    ]
    assert fila_smlmv[1] == "COP"
    assert deserializar_areas(fila_usura[0]) == [AreaDerecho.COMERCIAL]
    assert fila_usura[1] == "veces"

    # Idempotencia: correrla de nuevo no rompe ni vuelve a reportar cambios.
    assert migrar(db_path) is False


def test_migrar_parametros_area_unidad_no_toca_filas_ya_migradas(tmp_path):
    """No debe sobrescribir una fila que ya tiene areas_derecho/unidad
    asignados (aunque el valor guardado sea distinto del que la tabla
    propondria hoy) -- solo completa filas todavia sin migrar."""
    from database.migraciones.migrate_parametros_area_unidad import migrar

    db_path = tmp_path / "parcial.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute(
        "INSERT INTO parametros_legales "
        "(clave, valor, vigente_desde, usuario, creado_en, areas_derecho, unidad, "
        "creado_por_sistema) "
        "VALUES ('SMLMV', '1750905.00', '2026-01-01', 'test', '2026-01-01 00:00:00', "
        "'[\"TRIBUTARIO\"]', 'personalizado', 0)"
    )
    con.commit()
    con.close()

    migrar(db_path)

    con = sqlite3.connect(db_path)
    fila = con.execute(
        "SELECT areas_derecho, unidad FROM parametros_legales WHERE clave = 'SMLMV'"
    ).fetchone()
    con.close()
    assert fila == ('["TRIBUTARIO"]', "personalizado")


def test_aplicar_migraciones_pendientes_completa_area_unidad_de_las_683_filas(tmp_path):
    """Test de integracion (Task 4, Step 6): sobre una bastium.db nueva
    completa, aplicar_migraciones_pendientes() debe sembrar las 683 filas
    (migrar_parametros_legales) Y completar areas_derecho/unidad de todas
    ellas en la misma pasada -- exige que la migracion nueva corra despues de
    la siembra, no antes.

    742 = 683 + 59 (Sprint 58: migrar_ipc_variacion_anual siembra
    IPC_VARIACION_ANUAL, una fila por año 1967-2025, ver
    database/migraciones/migrate_ipc_variacion_anual.py).

    842 = 742 + 100 (Sprint 81: _TRAMOS_IBC_USURA gano ~50 tramos nuevos
    anteriores a 1997-07-01; en una bastium.db nueva, migrar_parametros_legales
    ya siembra la clave IBC_CONSUMO_ORDINARIO/USURA_CONSUMO_ORDINARIO completa
    -- incluidos esos tramos nuevos, porque ya estan en _TRAMOS_IBC_USURA --
    asi que migrar_ibc_usura_1971_1997 los encuentra ya sembrados y no agrega
    nada mas; los 100 vienen de la siembra "desde cero" de esas dos claves con
    50 filas nuevas cada una, no de esa migracion nueva. Ver
    database/migraciones/migrate_ibc_usura_1971_1997.py).

    859 = 842 + 17 (Sprint 96, seguimiento: AUXILIO_TRANSPORTE, una fila por
    año 2010-2026, ver _AUXILIO_TRANSPORTE_POR_ANIO en historical_index.py)."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "nueva_area_unidad.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    total_filas = con.execute("SELECT COUNT(*) FROM parametros_legales").fetchone()[0]
    total_sin_migrar = con.execute(
        "SELECT COUNT(*) FROM parametros_legales WHERE areas_derecho IS NULL "
        "OR areas_derecho = '' OR unidad IS NULL OR unidad = ''"
    ).fetchone()[0]
    con.close()

    assert total_filas == 859
    assert total_sin_migrar == 0


def test_aplicar_migraciones_pendientes_no_falla_sobre_bd_real_anterior_al_sprint_57(tmp_path):
    """Regresion directa de un bug reportado en produccion (2026-08-12):
    `python main.py` crasheaba con `sqlite3.OperationalError: no such
    column: parametros_legales.areas_derecho` en una `bastium.db` real que
    ya tenia `parametros_legales` sembrada (Sprint 51) pero que nunca habia
    corrido la migracion del Sprint 57 (le faltan fisicamente las columnas
    areas_derecho/unidad).

    Causa raiz: `database/migraciones/migrate_parametros_legales.py`/
    `database/migraciones/migrate_ipc_variacion_anual.py` verifican si una clave ya esta
    sembrada via `session.query(ParametroLegal)...` (ORM) -- y el modelo
    `ParametroLegal` (database/models.py) ya declara areas_derecho/unidad
    como columnas mapeadas desde el Sprint 57, asi que SQLAlchemy siempre
    intenta seleccionar esas 2 columnas sin importar cual migracion "logica"
    este corriendo. Si `migrar_parametros_legales(ruta)` corre ANTES de que
    `migrar_parametros_area_unidad(ruta)` haya agregado esas columnas via
    `ALTER TABLE`, la consulta ORM revienta apenas la app arranca.

    Reproduce el escenario real: esquema completo, columnas nuevas quitadas
    (como una bastium.db anterior al Sprint 57), Y una fila de
    parametros_legales ya insertada a mano via sqlite3 crudo (simulando que
    la siembra del Sprint 51 ya habia corrido antes, sin pasar nunca por el
    ORM con las columnas nuevas)."""
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "bd_real_pre_sprint_57.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE parametros_legales DROP COLUMN areas_derecho")
    con.execute("ALTER TABLE parametros_legales DROP COLUMN unidad")
    con.execute(
        "INSERT INTO parametros_legales "
        "(clave, valor, vigente_desde, usuario, creado_en, creado_por_sistema) "
        "VALUES ('USURA_MULTIPLICADOR', '1.5', '1900-01-01', 'sistema', "
        "'2026-01-01 00:00:00', 1)"
    )
    con.commit()
    con.close()

    # No debe lanzar ninguna excepcion -- antes del fix, esto reproducia el
    # sqlite3.OperationalError exacto reportado por el usuario.
    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    fila = con.execute(
        "SELECT areas_derecho, unidad FROM parametros_legales WHERE clave = 'USURA_MULTIPLICADOR'"
    ).fetchone()
    total_sin_migrar = con.execute(
        "SELECT COUNT(*) FROM parametros_legales WHERE areas_derecho IS NULL "
        "OR areas_derecho = '' OR unidad IS NULL OR unidad = ''"
    ).fetchone()[0]
    con.close()

    # La fila preexistente (insertada antes de que existieran las columnas)
    # queda completada, no solo sin crashear.
    assert fila == ('["COMERCIAL"]', "veces")
    assert total_sin_migrar == 0


def test_dashboard_no_falla_con_esquema_desactualizado_de_obligaciones(
    tmp_path, monkeypatch, qtbot
):
    """Regresion directa del bug reportado: DashboardView.refrescar() sobre una
    bastium.db con el esquema viejo (sin las 5 columnas) lanzaba
    sqlite3.OperationalError al acceder a expediente.obligaciones."""
    from app.views.dashboard import DashboardView
    from database.database import aplicar_migraciones_pendientes

    db_path = tmp_path / "dashboard_vieja.db"
    _crear_bd_con_esquema_desactualizado(db_path)
    aplicar_migraciones_pendientes(db_path)

    engine = create_engine(f"sqlite:///{db_path}")
    _apuntar_session_module_a(engine, monkeypatch)

    session = session_module.get_session()
    expediente = Expediente(
        radicado="X-1",
        demandante="A",
        demandado="B",
        area_derecho=AreaDerecho.CIVIL_FAMILIA,
        fecha_corte_default=date(2026, 1, 1),
    )
    session.add(expediente)
    session.commit()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Test",
            categoria="CAPITAL_PAGARE",
            fecha_origen=date(2021, 1, 1),
            valor=Decimal("100.00"),
            tasa_efectiva_anual=Decimal("6.00"),
        )
    )
    session.commit()
    session.close()

    view = DashboardView()
    qtbot.addWidget(view)


def test_aplicar_migraciones_pendientes_agrega_columnas_tope_suspensivo_sprint84(tmp_path):
    """Sprint 84 (seguimiento): una bastium.db anterior no tiene
    fecha_admision_demanda/fecha_notificacion_sentencia -- deben agregarse al
    arrancar y la migracion debe ser idempotente."""
    from database.database import aplicar_migraciones_pendientes
    from database.migraciones.migrate_tope_suspensivo_tributario_sprint84 import migrar

    db_path = tmp_path / "sin_tope_suspensivo.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN fecha_admision_demanda")
    con.execute("ALTER TABLE obligaciones DROP COLUMN fecha_notificacion_sentencia")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert "fecha_admision_demanda" in columnas
    assert "fecha_notificacion_sentencia" in columnas
    assert migrar(db_path) is False


def test_aplicar_migraciones_pendientes_agrega_tipo_proceso_sprint105(tmp_path):
    """Sprint 105: una bastium.db anterior no tiene expedientes.tipo_proceso --
    debe agregarse al arrancar (nullable: los expedientes viejos quedan sin
    tipo de proceso) y la migracion debe ser idempotente."""
    from database.database import aplicar_migraciones_pendientes
    from database.migraciones.migrate_tipo_proceso_expediente import migrar

    db_path = tmp_path / "sin_tipo_proceso.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE expedientes DROP COLUMN tipo_proceso")
    con.execute(
        "INSERT INTO expedientes (radicado, demandante, demandado, area_derecho, "
        "fecha_corte_default) VALUES ('viejo', 'A', 'B', 'LABORAL', '2026-01-01')"
    )
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(expedientes)")}
    valor = con.execute("SELECT tipo_proceso FROM expedientes WHERE radicado='viejo'").fetchone()
    con.close()
    assert "tipo_proceso" in columnas
    assert valor == (None,)
    assert migrar(db_path) is False


def test_aplicar_migraciones_pendientes_agrega_columnas_titulo_ejecutivo_sprint106(tmp_path):
    """Sprint 106: una bastium.db anterior no tiene los datos del titulo
    ejecutivo en expedientes -- deben agregarse al arrancar (todas NULL en los
    expedientes existentes) y la migracion debe ser idempotente."""
    from database.database import aplicar_migraciones_pendientes
    from database.migraciones.migrate_titulo_ejecutivo_sprint106 import _COLUMNAS, migrar

    db_path = tmp_path / "sin_titulo_ejecutivo.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    for nombre in _COLUMNAS:
        con.execute(f"ALTER TABLE expedientes DROP COLUMN {nombre}")
    con.execute(
        "INSERT INTO expedientes (radicado, demandante, demandado, area_derecho, "
        "fecha_corte_default) VALUES ('2020-001', 'A', 'B', 'CIVIL_FAMILIA', '2026-01-01')"
    )
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(expedientes)")}
    fila = con.execute(f"SELECT {', '.join(_COLUMNAS)} FROM expedientes").fetchone()
    con.close()
    assert set(_COLUMNAS) == {
        "tipo_titulo",
        "numero_identificador_titulo",
        "fecha_expedicion_otorgamiento",
        "fecha_exigibilidad",
        "es_primera_copia_ejecutiva",
        "fecha_ejecutoria",
        "termino_prescripcion_anos",
    }
    assert set(_COLUMNAS) <= columnas
    assert "fecha_limite_prescripcion" not in columnas  # se calcula, no se guarda
    assert all(valor is None for valor in fila)
    assert migrar(db_path) is False


def test_aplicar_migraciones_pendientes_agrega_columnas_fruto_civil_sprint100(tmp_path):
    """Sprint 100 (wiring del fruto civil): una bastium.db anterior no tiene
    fecha_referencia_canon/gasto_conservacion_mensual en obligaciones -- deben
    agregarse al arrancar (NULL en las obligaciones existentes) y la migracion
    debe ser idempotente."""
    from database.database import aplicar_migraciones_pendientes
    from database.migraciones.migrate_fruto_civil_sprint100 import _COLUMNAS, migrar

    db_path = tmp_path / "sin_fruto_civil.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    for nombre in _COLUMNAS:
        con.execute(f"ALTER TABLE obligaciones DROP COLUMN {nombre}")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert set(_COLUMNAS) == {"fecha_referencia_canon", "gasto_conservacion_mensual"}
    assert set(_COLUMNAS) <= columnas
    assert migrar(db_path) is False


def test_init_db_crea_la_tabla_horas_extra_laborales_en_una_bd_existente(tmp_path, monkeypatch):
    """Sprint 95 (conexion a la UI): `horas_extra_laborales` es una tabla
    NUEVA, no una columna -- `init_db()` (Base.metadata.create_all, llamado en
    cada arranque antes de aplicar_migraciones_pendientes, ver main.py) la crea
    en una bastium.db anterior sin ALTER TABLE, igual que descuentos_laborales
    (ver database/migraciones/migrate_es_smmlv_laboral.py)."""
    from database.database import aplicar_migraciones_pendientes, init_db

    db_path = tmp_path / "sin_horas_extra.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    con = sqlite3.connect(db_path)
    con.execute("DROP TABLE horas_extra_laborales")
    con.commit()
    con.close()

    monkeypatch.setattr(database_module, "engine", engine)
    init_db()
    aplicar_migraciones_pendientes(db_path)
    engine.dispose()

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(horas_extra_laborales)")}
    con.close()
    assert columnas == {
        "id",
        "obligacion_id",
        "concepto",
        "fecha_causacion",
        "numero_horas",
        "valor_hora",
        "porcentaje_manual",
    }


def test_aplicar_migraciones_pendientes_agrega_fecha_ejecutoria_sprint131(tmp_path):
    """Sprint 131, bloque G: una bastium.db anterior no tiene
    obligaciones.fecha_ejecutoria -- debe agregarse al arrancar (opcional) y la
    migracion debe ser idempotente."""
    from database.database import aplicar_migraciones_pendientes
    from database.migraciones.migrate_ejecutoria_tributario_sprint131 import migrar

    db_path = tmp_path / "sin_ejecutoria.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    engine.dispose()

    con = sqlite3.connect(db_path)
    con.execute("ALTER TABLE obligaciones DROP COLUMN fecha_ejecutoria")
    con.commit()
    con.close()

    aplicar_migraciones_pendientes(db_path)

    con = sqlite3.connect(db_path)
    columnas = {fila[1] for fila in con.execute("PRAGMA table_info(obligaciones)")}
    con.close()
    assert "fecha_ejecutoria" in columnas
    assert migrar(db_path) is False
