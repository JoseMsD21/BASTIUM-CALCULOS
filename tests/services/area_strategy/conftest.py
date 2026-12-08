"""Fixtures compartidas por las pruebas de esta carpeta.

Partido de `tests/services/test_area_strategy.py` (reorganización de tests, 2026-12-08)."""

from datetime import date as _date
from datetime import datetime as _dt
from decimal import Decimal
from decimal import Decimal as _Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import database.session as session_module
from app.engine.indexation.historical_index import (
    _AUXILIO_TRANSPORTE_POR_ANIO,
    _IPC_INDICE_ACUMULADO,
    _SMLMV_POR_ANIO,
    _TRAMOS_IBC_USURA,
    _UVT_POR_ANIO,
)
from database.models import (
    Base,
    ParametroLegal,
)


@pytest.fixture(autouse=True)
def _parametros_legales_en_memoria(monkeypatch):
    # Fixture autouse global para todo el archivo: TestComercialStrategy ya
    # depende de calcular_tope_usura (Tarea 7, corregido Sprint 2), que ahora lee
    # USURA_MULTIPLICADOR via parametro_service en cada liquidar() -- si esta fixture solo sembrara
    # las claves de Honorarios, todos los tests de Comercial de este archivo
    # fallarian con ParametroNoDisponibleError. Se siembran aqui las claves
    # que cualquier test de este archivo puede necesitar. Valores/fechas de
    # USURA_MULTIPLICADOR calcados de tests/engine/interest/test_usury_validator.py
    # (la fixture equivalente de la Tarea 7) para no divergir del valor real
    # sembrado en bastium.db por database/migraciones/migrate_parametros_legales.py.
    #
    # SMLMV/IPC_INDICE_ACUMULADO (Tarea 12): SancionatorioStrategy (via
    # resolver_base_sancion -> get_smlmv_for_year) y CivilFamiliaStrategy (via
    # get_ipc_interpolado_for_date) ahora leen ambas claves de
    # parametro_service en cada liquidar(). Se siembran desde los mismos
    # diccionarios congelados que consume database/migraciones/migrate_parametros_legales.py
    # (no se re-transcriben a mano) para no divergir del dato real y para no
    # tener que enumerar a mano que anios especificos necesita cada test.
    #
    # IBC_CONSUMO_ORDINARIO/USURA_CONSUMO_ORDINARIO (Tarea 13): LaboralStrategy
    # (via MoratoryIndemnityCalculator.calcular -> get_ibc_usura_for_date) ahora
    # lee ambas claves de parametro_service por dia de mora. Se siembran desde
    # la misma tabla congelada _TRAMOS_IBC_USURA que consume
    # database/migraciones/migrate_parametros_legales.py, mismo criterio que SMLMV/IPC arriba.
    #
    # UVT (Tarea 14): SancionatorioStrategy (via resolver_base_sancion ->
    # get_uvt_for_year) ahora resuelve hechos posteriores a 2020-01-01 contra
    # la tabla historica de UVT en vez de lanzar UVTNoDisponibleError siempre.
    # Se siembra igual que SMLMV/IPC/IBC arriba, desde el mismo diccionario
    # congelado _UVT_POR_ANIO que consume database/migraciones/migrate_parametros_legales.py.
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(
        session_module, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False)
    )
    session = session_module.get_session()
    session.add(
        ParametroLegal(
            clave="USURA_MULTIPLICADOR",
            valor=_Decimal("1.5"),
            vigente_desde=_date(1997, 7, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=_dt.now(),
        )
    )
    session.add(
        ParametroLegal(
            clave="HONORARIOS_TOTAL_PCT",
            valor=_Decimal("50"),
            vigente_desde=_date(1900, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=_dt.now(),
        )
    )
    for anio, valor in _SMLMV_POR_ANIO.items():
        session.add(
            ParametroLegal(
                clave="SMLMV",
                valor=valor,
                vigente_desde=_date(anio, 1, 1),
                vigente_hasta=None,
                usuario="test",
                motivo=None,
                creado_en=_dt.now(),
            )
        )
    # AUXILIO_TRANSPORTE (Sprint 96, seguimiento): LaboralStrategy lo lee para
    # trabajo domestico por dias (salario_diario). Mismo criterio que SMLMV/UVT:
    # desde el diccionario congelado que consume migrate_parametros_legales.py.
    for anio, valor in _AUXILIO_TRANSPORTE_POR_ANIO.items():
        session.add(
            ParametroLegal(
                clave="AUXILIO_TRANSPORTE",
                valor=valor,
                vigente_desde=_date(anio, 1, 1),
                vigente_hasta=None,
                usuario="test",
                motivo=None,
                creado_en=_dt.now(),
            )
        )
    for anio, valor in _UVT_POR_ANIO.items():
        session.add(
            ParametroLegal(
                clave="UVT",
                valor=valor,
                vigente_desde=_date(anio, 1, 1),
                vigente_hasta=None,
                usuario="test",
                motivo=None,
                creado_en=_dt.now(),
            )
        )
    for clave, valor in {
        "EXTEMPORANEIDAD_PCT_MENSUAL": Decimal("5"),
        "INEXACTITUD_PCT": Decimal("160"),
        "INEXACTITUD_AGRAVADA_PCT": Decimal("200"),
        "ERROR_ARITMETICO_PCT": Decimal("30"),
        # ET635_PUNTOS_DESCUENTO (Sprint 15): faltaba en esta fixture porque ningun test de
        # TributarioStrategy anterior a la correccion del Art. 867-1 tenia mora real (todos
        # usaban fecha_corte == fecha_origen) -- construir_rate_provider_moratorio_tributario
        # nunca llegaba a leer esta clave. Los tests nuevos de mora > 3 anios si la necesitan.
        "ET635_PUNTOS_DESCUENTO": Decimal("2"),
        # CIVIL_ANNUAL_RATE (Sprint 43): HonorariosStrategy (segundo termino de su
        # formula IPC) y ComercialStrategy (modo b, capital indexado + interes civil
        # puro) ahora leen esta clave via AreaStrategy._tasa_civil_anual_pct. Valor
        # identico al que siembra database/migraciones/migrate_parametros_legales.py
        # (LegalRates.CIVIL_ANNUAL_RATE, fraccion 0.06 = 6% anual).
        "CIVIL_ANNUAL_RATE": Decimal("0.06"),
    }.items():
        session.add(
            ParametroLegal(
                clave=clave,
                valor=valor,
                vigente_desde=_date(1900, 1, 1),
                vigente_hasta=None,
                usuario="test",
                motivo=None,
                creado_en=_dt.now(),
            )
        )
    for anio, valor in _IPC_INDICE_ACUMULADO.items():
        session.add(
            ParametroLegal(
                clave="IPC_INDICE_ACUMULADO",
                valor=valor,
                vigente_desde=_date(anio, 1, 1),
                vigente_hasta=None,
                usuario="test",
                motivo=None,
                creado_en=_dt.now(),
            )
        )
    for tramo in _TRAMOS_IBC_USURA:
        session.add(
            ParametroLegal(
                clave="IBC_CONSUMO_ORDINARIO",
                valor=tramo.ibc_anual,
                vigente_desde=tramo.inicio,
                vigente_hasta=tramo.fin,
                usuario="test",
                motivo=None,
                creado_en=_dt.now(),
            )
        )
        session.add(
            ParametroLegal(
                clave="USURA_CONSUMO_ORDINARIO",
                valor=tramo.usura_anual,
                vigente_desde=tramo.inicio,
                vigente_hasta=tramo.fin,
                usuario="test",
                motivo=None,
                creado_en=_dt.now(),
            )
        )
    session.add(
        ParametroLegal(
            clave="SS_PENSION_PCT",
            valor=_Decimal("0.16"),
            vigente_desde=_date(1900, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=_dt.now(),
        )
    )
    session.add(
        ParametroLegal(
            clave="SS_SALUD_PCT",
            valor=_Decimal("0.125"),
            vigente_desde=_date(1900, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=_dt.now(),
        )
    )
    for nivel, valor in {
        "I": _Decimal("0.00522"),
        "II": _Decimal("0.01044"),
        "III": _Decimal("0.02436"),
        "IV": _Decimal("0.04350"),
        "V": _Decimal("0.06960"),
    }.items():
        session.add(
            ParametroLegal(
                clave=f"SS_ARL_NIVEL_{nivel}_PCT",
                valor=valor,
                vigente_desde=_date(1900, 1, 1),
                vigente_hasta=None,
                usuario="test",
                motivo=None,
                creado_en=_dt.now(),
            )
        )
    for i, valor in enumerate(
        [
            _Decimal("0.01"),
            _Decimal("0.012"),
            _Decimal("0.014"),
            _Decimal("0.016"),
            _Decimal("0.018"),
            _Decimal("0.02"),
        ],
        start=1,
    ):
        session.add(
            ParametroLegal(
                clave=f"SS_FSP_TRAMO_{i}_PCT",
                valor=valor,
                vigente_desde=_date(1900, 1, 1),
                vigente_hasta=None,
                usuario="test",
                motivo=None,
                creado_en=_dt.now(),
            )
        )
    session.commit()
    session.close()
