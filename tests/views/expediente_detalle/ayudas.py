"""Ayudantes compartidos por las pruebas de esta carpeta.

Partido de `tests/views/test_expediente_detalle.py` (reorganización de tests, 2026-12-08)."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database.database as database_module
import database.session as session_module
from app.engine.indexation.historical_index import _IPC_INDICE_ACUMULADO
from app.services.reajuste_anual import generar_cuotas_mensuales
from app.views.expediente_detalle import ExpedienteDetallePage
from database.models import (
    AreaDerecho,
    Base,
    Beneficiario,
    Expediente,
    Obligacion,
    ParametroLegal,
    TipoBeneficiario,
    TipoObligacion,
)


def _expediente_con_obligacion(monkeypatch) -> int:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    expediente = Expediente(
        radicado="2026-030",
        demandante="Ana",
        demandado="Luis",
        area_derecho=AreaDerecho.CIVIL_FAMILIA,
        fecha_corte_default=date(2026, 6, 1),
    )
    session.add(expediente)
    session.flush()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Gastos medicos",
            categoria="DANO_EMERGENTE",
            fecha_origen=date(2025, 11, 20),
            valor=Decimal("427900.00"),
            tasa_efectiva_anual=Decimal("6.00"),
        )
    )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _expediente_comercial_con_obligacion_usuraria(monkeypatch) -> int:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    session.add(
        ParametroLegal(
            clave="USURA_MULTIPLICADOR",
            valor=Decimal("1.5"),
            vigente_desde=date(1997, 7, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=datetime.now(),
        )
    )
    expediente = Expediente(
        radicado="2026-040",
        demandante="Comercial SAS",
        demandado="Deudor SAS",
        area_derecho=AreaDerecho.COMERCIAL,
        fecha_corte_default=date(2025, 3, 1),
    )
    session.add(expediente)
    session.flush()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Capital de pagare",
            categoria="CAPITAL_PAGARE",
            fecha_origen=date(2025, 1, 1),
            valor=Decimal("1000000.00"),
            tasa_efectiva_anual=Decimal("6.00"),
            tasa_moratoria_anual=Decimal("35.00"),
            fecha_vencimiento=date(2025, 2, 1),
            ibc_vigente_anual=Decimal("20.00"),
        )
    )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _expediente_civil_con_obligacion_indexada(monkeypatch) -> int:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    # Tarea 12: CivilFamiliaStrategy ahora resuelve el indice IPC via
    # get_ipc_interpolado_for_date -> parametro_service, en vez del diccionario
    # en memoria de historical_index.py -- se siembra IPC_INDICE_ACUMULADO
    # completo desde el mismo diccionario congelado que usa
    # database/migraciones/migrate_parametros_legales.py, para no re-transcribir a mano.
    for anio, valor in _IPC_INDICE_ACUMULADO.items():
        session.add(
            ParametroLegal(
                clave="IPC_INDICE_ACUMULADO",
                valor=valor,
                vigente_desde=date(anio, 1, 1),
                vigente_hasta=None,
                usuario="test",
                motivo=None,
                creado_en=datetime.now(),
            )
        )
    expediente = Expediente(
        radicado="2026-070",
        demandante="Ana",
        demandado="Luis",
        area_derecho=AreaDerecho.CIVIL_FAMILIA,
        fecha_corte_default=date(2025, 12, 31),
    )
    session.add(expediente)
    session.flush()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Dano emergente",
            categoria="DANO_EMERGENTE",
            fecha_origen=date(2024, 7, 1),
            valor=Decimal("1000000.00"),
            tasa_efectiva_anual=Decimal("6.00"),
            aplica_indexacion_ipc=True,
        )
    )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _expediente_honorarios_con_cuota_litis_excesiva(monkeypatch) -> int:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    session.add(
        ParametroLegal(
            clave="HONORARIOS_TOTAL_PCT",
            valor=Decimal("50"),
            vigente_desde=date(1900, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=datetime.now(),
        )
    )
    expediente = Expediente(
        radicado="2026-050",
        demandante="Abogado",
        demandado="Cliente",
        area_derecho=AreaDerecho.HONORARIOS,
        fecha_corte_default=date(2026, 1, 1),
    )
    session.add(expediente)
    session.flush()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Honorarios proceso ejecutivo",
            categoria="HONORARIOS_PROFESIONALES",
            fecha_origen=date(2026, 1, 1),
            valor=Decimal("0.00"),
            tasa_efectiva_anual=Decimal("0.00"),
            honorarios_fijos_pactados=Decimal("1000000.00"),
            cuota_litis_pactada_pct=Decimal(
                "45.00"
            ),  # total (1M + 4.5M = 5.5M) excede el 50% (5M)
            beneficio_obtenido=Decimal("10000000.00"),
            costas_pct_manual=Decimal("5.00"),
        )
    )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _expediente_sancionatorio_con_hecho_posterior_a_2026(monkeypatch) -> int:
    """
    Siembra la tabla historica UVT real (via
    database.migraciones.migrate_parametros_legales.migrar(),
    mismo patron que tests/engine/indexation/test_historical_index.py) para que el hecho de 2027
    genuinamente quede fuera de rango (la serie historica cubre 2006-2026), en vez de
    que la resolucion falle solo porque la BD en memoria esta vacia.
    """
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(database_module, "engine", engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )
    from database.migraciones.migrate_parametros_legales import migrar

    migrar()

    session = session_module.get_session()
    expediente = Expediente(
        radicado="2026-051",
        demandante="Estado",
        demandado="Empresa XYZ",
        area_derecho=AreaDerecho.SANCIONATORIO,
        fecha_corte_default=date(2027, 6, 1),
    )
    session.add(expediente)
    session.flush()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Multa SIC",
            categoria="MULTA_SANCIONATORIA",
            # posterior a 2026: fuera del rango de la tabla historica UVT (2006-2026),
            # aun no publicada por la DIAN
            fecha_origen=date(2027, 1, 1),
            valor=Decimal("0.00"),
            tasa_efectiva_anual=Decimal("0.00"),
            cantidad_smlmv_uvt=Decimal("2"),
        )
    )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _expediente_tributario_sin_parametros_de_sancion(monkeypatch) -> int:
    """
    DB en memoria SIN sembrar ningun ParametroLegal -- reproduce el escenario real de un
    bastium.db donde EXTEMPORANEIDAD_PCT_MENSUAL (u otro parametro ABIERTO cualquiera)
    todavia no fue sembrado. get_parametro() debe lanzar ParametroNoDisponibleError, y
    _liquidar() debe mostrarlo como advertencia amigable, no como traceback sin control.
    """
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    expediente = Expediente(
        radicado="2026-060",
        demandante="DIAN",
        demandado="Contribuyente XYZ",
        area_derecho=AreaDerecho.TRIBUTARIO,
        fecha_corte_default=date(2024, 3, 1),
    )
    session.add(expediente)
    session.flush()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Sancion extemporaneidad renta 2024",
            categoria="SANCION_EXTEMPORANEIDAD",
            fecha_origen=date(2024, 3, 1),
            valor=Decimal("0.00"),
            tasa_efectiva_anual=Decimal("0.00"),
            base_sancion_tributaria=Decimal("10000000.00"),
            meses_extemporaneidad=2,
        )
    )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


class _DialogStub:
    def exec(self):
        return False


def _expediente_laboral_con_mora_fase1(monkeypatch) -> int:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    expediente = Expediente(
        radicado="2026-060",
        demandante="Trabajador",
        demandado="Empleador SAS",
        area_derecho=AreaDerecho.LABORAL,
        # ~152 dias despues de fecha_fin (2020-12-31): mora solo fase 1
        # (muy por debajo del tope de 720 dias de la fase 1).
        fecha_corte_default=date(2021, 6, 1),
    )
    session.add(expediente)
    session.flush()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Liquidacion de contrato",
            categoria="LIQUIDACION_CONTRATO_LABORAL",
            fecha_origen=date(2020, 1, 1),
            valor=Decimal("3000000.00"),
            tasa_efectiva_anual=Decimal("0.00"),
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
            pagada=False,
        )
    )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _expediente_laboral_pagado_a_tiempo(monkeypatch) -> int:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    expediente = Expediente(
        radicado="2026-061",
        demandante="Trabajador",
        demandado="Empleador SAS",
        area_derecho=AreaDerecho.LABORAL,
        fecha_corte_default=date(2021, 6, 1),
    )
    session.add(expediente)
    session.flush()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Liquidacion de contrato",
            categoria="LIQUIDACION_CONTRATO_LABORAL",
            fecha_origen=date(2020, 1, 1),
            valor=Decimal("3000000.00"),
            tasa_efectiva_anual=Decimal("0.00"),
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
            pagada=True,
            # Pagado el mismo dia de terminacion del contrato: sin mora.
            fecha_pago_total=date(2020, 12, 31),
        )
    )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _expediente_laboral_con_seguridad_social(monkeypatch) -> int:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    expediente = Expediente(
        radicado="2026-062",
        demandante="Trabajador",
        demandado="Empleador SAS",
        area_derecho=AreaDerecho.LABORAL,
        fecha_corte_default=date(2021, 6, 1),
    )
    session.add(expediente)
    session.flush()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Liquidacion de contrato",
            categoria="LIQUIDACION_CONTRATO_LABORAL",
            fecha_origen=date(2020, 1, 1),
            valor=Decimal("3000000.00"),
            tasa_efectiva_anual=Decimal("0.00"),
            fecha_inicio=date(2020, 1, 1),
            fecha_fin=date(2020, 12, 31),
            pagada=True,
            fecha_pago_total=date(2020, 12, 31),
            incluir_seguridad_social=True,
            nivel_riesgo_arl="I",
        )
    )
    session.add(
        ParametroLegal(
            clave="SMLMV",
            valor=Decimal("877803.00"),
            vigente_desde=date(2020, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=datetime.now(),
        )
    )
    for clave, valor in {
        "SS_PENSION_PCT": Decimal("0.16"),
        "SS_SALUD_PCT": Decimal("0.125"),
        "SS_ARL_NIVEL_I_PCT": Decimal("0.00522"),
    }.items():
        session.add(
            ParametroLegal(
                clave=clave,
                valor=valor,
                vigente_desde=date(1900, 1, 1),
                vigente_hasta=None,
                usuario="test",
                motivo=None,
                creado_en=datetime.now(),
            )
        )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _expediente_civil_familia_con_beneficiario(monkeypatch) -> int:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    expediente = Expediente(
        radicado="2026-074",
        demandante="Ana",
        demandado="Luis",
        area_derecho=AreaDerecho.CIVIL_FAMILIA,
        fecha_corte_default=date(2026, 6, 1),
    )
    session.add(expediente)
    session.flush()
    obligacion = Obligacion(
        expediente_id=expediente.id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 5),
        fecha_inicio=date(2026, 1, 5),
        dia_pago=5,
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
    )
    session.add(obligacion)
    session.flush()
    session.add(
        Beneficiario(
            obligacion_id=obligacion.id,
            nombre="Juan Perez",
            fecha_nacimiento=date(2015, 3, 10),
            tipo=TipoBeneficiario.NINO,
            estudia=False,
        )
    )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _expediente_laboral_sin_mora(monkeypatch) -> int:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    expediente = Expediente(
        radicado="2026-070",
        demandante="Trabajador",
        demandado="Empleador SAS",
        area_derecho=AreaDerecho.LABORAL,
        fecha_corte_default=date(2026, 6, 1),
    )
    session.add(expediente)
    session.flush()
    obligacion = Obligacion(
        expediente_id=expediente.id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Liquidacion de contrato",
        categoria="LIQUIDACION_CONTRATO_LABORAL",
        fecha_origen=date(2020, 1, 1),
        valor=Decimal("3000000.00"),
        tasa_efectiva_anual=Decimal("0.00"),
        fecha_inicio=date(2020, 1, 1),
        fecha_fin=date(2020, 12, 31),
    )
    session.add(obligacion)
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _expediente_civil_con_obligacion_recurrente_con_reajuste(monkeypatch) -> tuple[int, int]:
    """Sprint 41: expediente Civil/Familia con una obligacion RECURRENTE con
    tipo_reajuste_anual=SMMLV, lista para 'Generar cuotas' en la UI. Retorna
    (expediente_id, obligacion_id)."""
    from database.models import TipoReajusteAnual

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    session.add(
        ParametroLegal(
            clave="SMLMV",
            valor=Decimal("1000000.00"),
            vigente_desde=date(2024, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=datetime.now(),
        )
    )
    session.add(
        ParametroLegal(
            clave="SMLMV",
            valor=Decimal("1100000.00"),
            vigente_desde=date(2025, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=datetime.now(),
        )
    )
    expediente = Expediente(
        radicado="2026-080",
        demandante="Ana",
        demandado="Luis",
        area_derecho=AreaDerecho.CIVIL_FAMILIA,
        fecha_corte_default=date(2025, 3, 5),
    )
    session.add(expediente)
    session.flush()
    obligacion = Obligacion(
        expediente_id=expediente.id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="CUOTA ALIMENTARIA",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2024, 11, 5),
        fecha_inicio=date(2024, 11, 5),
        dia_pago=5,
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        tipo_reajuste_anual=TipoReajusteAnual.SMMLV,
    )
    session.add(obligacion)
    session.commit()
    expediente_id = expediente.id
    obligacion_id = obligacion.id
    session.close()
    return expediente_id, obligacion_id


def _expediente_civil_con_obligacion_recurrente_fechas_fijas(monkeypatch) -> tuple[int, int]:
    """Sprint 73: expediente Civil/Familia con una obligacion RECURRENTE con
    tipo_recurrencia=FECHAS_ANUALES_FIJAS (gastos de vestuario), lista para
    'Generar cuotas' en la UI -- espejo de
    _expediente_civil_con_obligacion_recurrente_con_reajuste (Sprint 41) pero
    para la nueva cadencia. Retorna (expediente_id, obligacion_id)."""
    from app.services.recurrencia_fechas_fijas import serializar_fechas_anuales
    from database.models import TipoRecurrencia

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    expediente = Expediente(
        radicado="2026-081",
        demandante="Ana",
        demandado="Luis",
        area_derecho=AreaDerecho.CIVIL_FAMILIA,
        fecha_corte_default=date(2026, 12, 31),
    )
    session.add(expediente)
    session.flush()
    obligacion = Obligacion(
        expediente_id=expediente.id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="GASTOS DE VESTUARIO",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        fecha_inicio=date(2026, 1, 1),
        valor=Decimal("150000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        tipo_recurrencia=TipoRecurrencia.FECHAS_ANUALES_FIJAS,
        fechas_anuales_fijas=serializar_fechas_anuales(["06-15", "12-15", "03-22"]),
    )
    session.add(obligacion)
    session.commit()
    expediente_id = expediente.id
    obligacion_id = obligacion.id
    session.close()
    return expediente_id, obligacion_id


def _expediente_civil_con_cuotas_generadas(monkeypatch) -> tuple[int, int]:
    """Expediente Civil/Familia con una obligacion RECURRENTE (tipo_reajuste_anual =
    NINGUNO, deterministico, sin necesitar parametros SMLMV/IPC en memoria) que ya
    genero 3 cuotas hijas reales (Feb/Mar/Abr 2024) via generar_cuotas_mensuales.
    Retorna (expediente_id, obligacion_padre_id). Segun _refrescar_obligaciones(), la
    fila 0 de tabla_obligaciones es la obligacion RECURRENTE padre y las filas 1-3 son
    sus 3 cuotas hijas, en el mismo orden que list(expediente.obligaciones) -- mismo
    patron ya verificado por
    test_flujo_completo_crear_obligacion_recurrente_generar_cuotas_y_abonar_una_cuota
    (lineas 1471-1474 de este archivo)."""
    from database.models import TipoReajusteAnual

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )

    session = session_module.get_session()
    expediente = Expediente(
        radicado="2026-095",
        demandante="Ana",
        demandado="Luis",
        area_derecho=AreaDerecho.CIVIL_FAMILIA,
        fecha_corte_default=date(2024, 4, 1),
    )
    session.add(expediente)
    session.flush()
    obligacion = Obligacion(
        expediente_id=expediente.id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="CUOTA ALIMENTARIA",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2024, 2, 1),
        fecha_inicio=date(2024, 2, 1),
        dia_pago=1,
        valor=Decimal("150000.00"),
        tasa_efectiva_anual=Decimal("0.00"),
        tipo_reajuste_anual=TipoReajusteAnual.NINGUNO,
    )
    session.add(obligacion)
    session.commit()
    expediente_id = expediente.id
    obligacion_id = obligacion.id
    session.close()

    session = session_module.get_session()
    obligacion_recargada = session.get(Obligacion, obligacion_id)
    generar_cuotas_mensuales(obligacion_recargada, fecha_corte=date(2024, 4, 1))
    session.close()

    return expediente_id, obligacion_id


def _seleccionar_filas(page: ExpedienteDetallePage, fila_desde: int, fila_hasta: int) -> None:
    from PySide6.QtWidgets import QTableWidgetSelectionRange

    page.tabla_obligaciones.clearSelection()
    page.tabla_obligaciones.setRangeSelected(
        QTableWidgetSelectionRange(
            fila_desde, 0, fila_hasta, page.tabla_obligaciones.columnCount() - 1
        ),
        True,
    )


def _agregar_hora_extra_hed(expediente_id: int) -> int:
    from database.models import HoraExtraLaboral

    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    hora_extra = HoraExtraLaboral(
        obligacion_id=obligacion.id,
        concepto="HED",
        fecha_causacion=date(2020, 3, 15),
        numero_horas=Decimal("10"),
        valor_hora=Decimal("10000"),
        porcentaje_manual=None,
    )
    session.add(hora_extra)
    session.commit()
    hora_extra_id = hora_extra.id
    session.close()
    return hora_extra_id
