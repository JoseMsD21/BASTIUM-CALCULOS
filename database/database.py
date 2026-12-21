import os
from pathlib import Path

from sqlalchemy import create_engine


def _resolve_db_path() -> Path:
    """Ruta del archivo bastium.db. Por defecto vive en la raiz del repo;
    la variable de entorno BASTIUM_DB_PATH permite apuntar a otra ubicacion
    (ej. una base de pruebas manual o una ruta compartida) sin editar
    codigo fuente (Sprint 28, hallazgo 3)."""
    ruta_personalizada = os.environ.get("BASTIUM_DB_PATH")
    if ruta_personalizada:
        return Path(ruta_personalizada)
    return Path(__file__).resolve().parent.parent / "bastium.db"


DB_PATH = _resolve_db_path()
engine = create_engine(f"sqlite:///{DB_PATH}")


def init_db() -> None:
    from database.models import Base

    Base.metadata.create_all(engine)


def aplicar_migraciones_pendientes(db_path: Path | None = None) -> None:
    """Aplica, en orden y de forma idempotente, todas las migraciones de
    esquema/indices/datos que el proyecto acumulo sprint a sprint en
    database/migraciones/migrate_*.py (Sprints 8, 12, 15, 16, 18, 19, 20, 25) mas la
    siembra de parametros_legales.

    `Base.metadata.create_all()` (init_db(), arriba) solo crea tablas que
    todavia no existen -- nunca agrega una columna o un indice a una tabla
    que ya existia con un esquema mas viejo. Sin esta funcion, cualquier
    bastium.db creada antes de que un sprint agregara una columna nueva se
    queda desactualizada para siempre a menos que alguien recuerde correr a
    mano el script de ese sprint -- eso fue exactamente lo que le paso a la
    bastium.db real de este proyecto (le faltaban 5 columnas de los Sprints
    18/19/20 y las 39 filas de parametros_legales del sprint de parametros
    versionados, y `DashboardView` -- la primera pantalla que carga TODAS
    las obligaciones de TODOS los expedientes al arrancar -- fue quien
    primero disparo el error).

    Se llama automaticamente en cada arranque de la app (`main.py`, despues
    de `init_db()`) para que ni un checkout existente desactualizado ni un
    clon nuevo del repositorio necesiten un paso manual: cada script
    individual ya verifica con PRAGMA table_info/index_list antes de
    alterar, asi que correrlos de mas es gratis (una consulta PRAGMA, no un
    ALTER TABLE) tanto en una bastium.db ya al dia como en una recien
    creada."""
    from database.migraciones.migrate_add_indices_recalculo_historico import (
        migrar as migrar_indices_recalculo_historico,
    )
    from database.migraciones.migrate_add_indices_rendimiento import migrar as migrar_indices
    from database.migraciones.migrate_anatocismo_comercial import migrar as migrar_anatocismo
    from database.migraciones.migrate_aplica_indexacion_ipc import migrar as migrar_indexacion_ipc
    from database.migraciones.migrate_costas_tipo_proceso import migrar as migrar_costas
    from database.migraciones.migrate_creado_por_sistema import migrar as migrar_creado_por_sistema
    from database.migraciones.migrate_decimal_exacto import migrar as migrar_decimal_exacto
    from database.migraciones.migrate_dismissal_indemnity_sprint92 import (
        migrar as migrar_dismissal_indemnity_sprint92,
    )
    from database.migraciones.migrate_ejecutoria_tributario_sprint131 import (
        migrar as migrar_ejecutoria_tributario_sprint131,
    )
    from database.migraciones.migrate_es_smmlv_laboral import migrar as migrar_es_smmlv
    from database.migraciones.migrate_fecha_providencia_costas import (
        migrar as migrar_fecha_providencia_costas,
    )
    from database.migraciones.migrate_fechas_anuales_fijas import (
        migrar as migrar_fechas_anuales_fijas,
    )
    from database.migraciones.migrate_fruto_civil_expensas import (
        migrar as migrar_fruto_civil_expensas,
    )
    from database.migraciones.migrate_fruto_civil_obligaciones import (
        migrar as migrar_fruto_civil,
    )
    from database.migraciones.migrate_fruto_civil_sprint100 import (
        migrar as migrar_fruto_civil_sprint100,
    )
    from database.migraciones.migrate_ibc_usura_1971_1997 import (
        migrar as migrar_ibc_usura_1971_1997,
    )
    from database.migraciones.migrate_indexacion_ipc_areas_sprint43 import (
        migrar as migrar_indexacion_ipc_areas_sprint43,
    )
    from database.migraciones.migrate_interes_sobre_capital_indexado import (
        migrar as migrar_interes_capital_indexado,
    )
    from database.migraciones.migrate_ipc_variacion_anual import (
        migrar as migrar_ipc_variacion_anual,
    )
    from database.migraciones.migrate_moneda_trm import migrar as migrar_moneda_trm
    from database.migraciones.migrate_pago_anticipado_obligaciones import (
        migrar as migrar_pago_anticipado,
    )
    from database.migraciones.migrate_parametros_area_unidad import (
        migrar as migrar_parametros_area_unidad,
    )
    from database.migraciones.migrate_parametros_legales import migrar as migrar_parametros_legales
    from database.migraciones.migrate_reajuste_anual_familia import (
        migrar as migrar_reajuste_anual_familia,
    )
    from database.migraciones.migrate_salario_domestico_sprint96 import (
        migrar as migrar_salario_domestico_sprint96,
    )
    from database.migraciones.migrate_seguridad_social_laboral import (
        migrar as migrar_seguridad_social,
    )
    from database.migraciones.migrate_sprint47_recalculo_historico import (
        migrar as migrar_recalculo_historico_sprint47,
    )
    from database.migraciones.migrate_tipo_accion_proceso import (
        migrar as migrar_tipo_accion_proceso,
    )
    from database.migraciones.migrate_tipo_proceso_expediente import (
        migrar as migrar_tipo_proceso_expediente,
    )
    from database.migraciones.migrate_titulo_ejecutivo_sprint106 import (
        migrar as migrar_titulo_ejecutivo_sprint106,
    )
    from database.migraciones.migrate_tope_auxilio_base_obligaciones import (
        migrar as migrar_tope_auxilio_base,
    )
    from database.migraciones.migrate_tope_suspensivo_tributario_sprint84 import (
        migrar as migrar_tope_suspensivo_tributario_sprint84,
    )
    from database.migraciones.migrate_tributario import migrar as migrar_tributario

    ruta = db_path if db_path is not None else _resolve_db_path()

    migrar_indexacion_ipc(ruta)
    migrar_moneda_trm(ruta)
    migrar_seguridad_social(ruta)
    migrar_tributario(ruta)
    migrar_anatocismo(ruta)
    migrar_costas(ruta)
    migrar_fecha_providencia_costas(ruta)
    migrar_interes_capital_indexado(ruta)
    migrar_reajuste_anual_familia(ruta)
    # Sprint 131, bloque E: pago_anticipado_modo/mutuo_con_intereses_pactados en obligaciones.
    migrar_pago_anticipado(ruta)
    # Sprint 131, bloque F: tope_auxilio_base en obligaciones.
    migrar_tope_auxilio_base(ruta)
    # Sprint 131, bloque J: parametros del fruto civil (buena fe, equidad, costas) en obligaciones.
    migrar_fruto_civil(ruta)
    migrar_fruto_civil_expensas(ruta)
    # Sprint 73: agrega tipo_recurrencia/fechas_anuales_fijas a obligaciones --
    # sin dependencia de orden con migrar_reajuste_anual_familia (columnas
    # nuevas independientes en la misma tabla, ninguna de las dos siembra
    # datos via ORM).
    migrar_fechas_anuales_fijas(ruta)
    # Sprint 43: agrega pacto_expreso_indexacion/protegida_inflacion_uvr a
    # obligaciones -- columnas nuevas independientes, sin dependencia de orden con
    # las migraciones de arriba.
    migrar_indexacion_ipc_areas_sprint43(ruta)
    # Sprint 92: agrega tipo_contrato_laboral/despido_injustificado/
    # fecha_fin_pactada a obligaciones -- columnas nuevas independientes, sin
    # dependencia de orden con las migraciones de arriba.
    migrar_dismissal_indemnity_sprint92(ruta)
    # Sprint 96: agrega salario_diario/dias_laborados_semana a obligaciones --
    # columnas nuevas independientes. Faltaba esta llamada: el modelo ya las
    # mapeaba y una bastium.db anterior fallaba al arrancar con
    # "no such column: obligaciones.salario_diario".
    migrar_salario_domestico_sprint96(ruta)
    # Sprint 100 (wiring del fruto civil): agrega fecha_referencia_canon/
    # gasto_conservacion_mensual a obligaciones -- columnas nuevas
    # independientes, sin dependencia de orden.
    migrar_fruto_civil_sprint100(ruta)
    # Sprint 84 (seguimiento): agrega fecha_admision_demanda/
    # fecha_notificacion_sentencia a obligaciones (tope suspensivo tributario)
    # -- columnas nuevas independientes, sin dependencia de orden.
    migrar_tope_suspensivo_tributario_sprint84(ruta)
    # Sprint 131, bloque G: agrega fecha_ejecutoria a obligaciones.
    migrar_ejecutoria_tributario_sprint131(ruta)
    # Sprint 106: datos del titulo ejecutivo en expedientes -- columnas nuevas
    # independientes, sin dependencia de orden.
    migrar_titulo_ejecutivo_sprint106(ruta)
    # Sprint 105: agrega tipo_proceso (nullable) a expedientes -- columna
    # nueva independiente, sin dependencia de orden.
    migrar_tipo_proceso_expediente(ruta)
    migrar_indices(ruta)
    migrar_es_smmlv(ruta)
    # Se llama ANTES de migrar_parametros_legales/migrar_ipc_variacion_anual
    # (bug real encontrado en produccion, 2026-08-12): ambos scripts hacen
    # `session.query(ParametroLegal)` via el ORM, y el modelo ParametroLegal
    # (database/models.py) ya declara areas_derecho/unidad como columnas
    # mapeadas desde el Sprint 57 -- SQLAlchemy siempre selecciona TODAS las
    # columnas del modelo actual, sin importar que migracion "logica" este
    # corriendo. En una bastium.db real anterior al Sprint 57 (con las 683
    # filas de parametros_legales ya sembradas pero sin estas 2 columnas
    # fisicas todavia), correr migrar_parametros_legales primero lanzaba
    # sqlite3.OperationalError: no such column: parametros_legales.areas_derecho
    # apenas Python arrancaba, porque el ALTER TABLE que agrega esas columnas
    # no habia corrido todavia. Se mantiene ademas la llamada de mas abajo,
    # despues de migrar_parametros_legales, para completar areas_derecho/
    # unidad en las filas que ese script sí llegue a sembrar de nuevo (bastium.db
    # completamente nueva) -- migrar_parametros_area_unidad es idempotente,
    # llamarla dos veces es gratis (Sprint 57/58).
    # migrar_creado_por_sistema debe correr antes que las dos migraciones de
    # siembra por la misma clase de bug descrita arriba: ambos scripts hacen
    # `session.add(ParametroLegal(..., creado_por_sistema=True))` via el ORM,
    # que igual que session.query() siempre incluye TODAS las columnas
    # mapeadas del modelo actual -- en una bastium.db que todavia no tiene la
    # columna fisica creado_por_sistema, sembrar antes de esta migracion
    # lanzaria sqlite3.OperationalError: no such column: parametros_legales.creado_por_sistema.
    migrar_creado_por_sistema(ruta)
    migrar_parametros_area_unidad(ruta)
    migrar_parametros_legales(ruta)
    # Debe correr DESPUES de migrar_parametros_legales tambien: en una bastium.db
    # nueva, las filas que ese script acaba de sembrar todavia no tienen
    # areas_derecho/unidad -- si esta migracion corriera antes, quedarian sin
    # completar hasta el siguiente arranque (Sprint 57).
    migrar_parametros_area_unidad(ruta)
    # Sprint 81: extiende IBC_CONSUMO_ORDINARIO/USURA_CONSUMO_ORDINARIO con los
    # tramos anteriores a 1997-07-01 (ver docstring del script). Debe correr
    # DESPUES de migrar_creado_por_sistema y migrar_parametros_area_unidad
    # (arriba) por la misma clase de bug documentada en el comentario de
    # migrar_creado_por_sistema: este script tambien hace
    # `session.add(ParametroLegal(..., creado_por_sistema=True, areas_derecho=...))`
    # via el ORM, que exige que esas columnas ya existan fisicamente. Tambien
    # DESPUES de migrar_parametros_legales: en una bastium.db nueva, ese script
    # ya siembra la clave completa (incluidos los tramos pre-1997, porque ya
    # estan en _TRAMOS_IBC_USURA) y este script debe encontrarla ya extendida
    # para no duplicar filas -- ver su chequeo de idempotencia
    # (`_clave_ya_extendida`).
    migrar_ibc_usura_1971_1997(ruta)
    # Orden narrativo (Sprint 58 despues de Sprint 57) -- no hay dependencia
    # real de datos: migrar_ipc_variacion_anual siembra sus propias filas ya
    # con areas_derecho/unidad completos (lee AREA_UNIDAD_POR_CLAVE
    # directamente), asi que correria igual de bien antes o despues de
    # migrar_parametros_area_unidad.
    migrar_ipc_variacion_anual(ruta)
    migrar_tipo_accion_proceso(ruta)
    # Sprint 47: agrega expedientes.estado_procesal y las 3 columnas de
    # recalculo historico en audit_logs -- sin dependencia de orden con las
    # migraciones de arriba (columnas nuevas en tablas ya existentes, no
    # siembra de datos via ORM).
    migrar_recalculo_historico_sprint47(ruta)
    # Sprint 112: indices sobre las columnas que Sprint 47 acaba de agregar
    # arriba -- debe correr DESPUES de migrar_recalculo_historico_sprint47
    # (CREATE INDEX sobre una columna que todavia no existe falla).
    migrar_indices_recalculo_historico(ruta)
    # Issue #38: al final, cuando ya existen todas las columnas que agregaron las
    # migraciones de arriba -- reconstruye las tablas cuyas columnas decimales
    # siguen con afinidad NUMERIC (REAL en SQLite) para guardarlas como texto exacto.
    migrar_decimal_exacto(ruta)
