"""Pruebas: civil familia.

Partido de `tests/services/test_area_strategy.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from datetime import date as _date
from decimal import Decimal
from decimal import Decimal as _Decimal

import pytest

from app.core.formato import formatear_porcentaje
from app.engine.indexation.historical_index import (
    get_ipc_interpolado_for_date,
    get_ipc_interpolado_mensual_for_date,
)
from app.engine.indexation.ipc import IPCIndexation
from app.engine.liquidation.engine import LiquidationCore
from app.engine.liquidation.registry import AreaRegistry
from app.services.area_strategy import (
    CivilFamiliaStrategy,
)
from app.services.reajuste_anual import generar_cuotas_mensuales
from app.services.recurrencia_fechas_fijas import serializar_fechas_anuales
from database.models import (
    Abono,
    Beneficiario,
    Obligacion,
    TipoBeneficiario,
    TipoObligacion,
    TipoReajusteAnual,
    TipoRecurrencia,
)
from tests.services.area_strategy.ayudas import (
    _abonos_x9,
    _obligacion_civil_familia_recurrente_persistida,
    _obligacion_puntual,
    _obligacion_x9,
    _sembrar_prescripcion_ejecutiva,
)


def test_civil_familia_es_la_unica_area_operable():
    strategy = AreaRegistry.get_strategy("CIVIL_FAMILIA")
    assert isinstance(strategy, CivilFamiliaStrategy)


def test_civil_familia_respeta_tasa_propia_cuando_no_es_cero():
    # Con tasa propia > 0 (12%, el doble del 6% de CIVIL_ANNUAL_RATE sembrado
    # por la fixture autouse), el fallback no deberia activarse -- se compara
    # contra una obligacion identica con tasa explicita de 6% para confirmar
    # que el interes de la de 12% es realmente distinto (mayor), no que el
    # fallback silenciosamente sustituyo la tasa propia por la legal.
    obligacion_doce_pct = _obligacion_puntual()
    obligacion_doce_pct.tasa_efectiva_anual = Decimal("12.00")
    obligacion_seis_pct = _obligacion_puntual()
    obligacion_seis_pct.tasa_efectiva_anual = Decimal("6.00")

    resultado_doce = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_doce_pct], abonos=[], fecha_corte=date(2026, 1, 1)
    )
    resultado_seis = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_seis_pct], abonos=[], fecha_corte=date(2026, 1, 1)
    )

    assert resultado_doce.final_balance().interest > Decimal("0.00")
    assert resultado_doce.final_balance().interest > resultado_seis.final_balance().interest


def test_civil_familia_liquida_una_obligacion_puntual_sin_abonos():
    strategy = CivilFamiliaStrategy()
    obligacion = _obligacion_puntual()

    resultado = strategy.liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
    )

    # NOTA: `LiquidationResult.total_interest_accrued()` solo suma los items cuyo
    # `event_type` es explicitamente "INTEREST" (ver app/engine/liquidation/engine.py
    # LiquidationCore._process_event). El interes que se acumula dia a dia via
    # `_accrue_time_passage` NO pasa por ahi -- solo se refleja en `final_balance().interest`.
    # Verificado manualmente: para este mismo caso (427900.00 al 6% EA desde 2025-11-20
    # hasta 2026-01-01) el motor da total_interest_accrued() == 0.00 y
    # final_balance().interest == 2869.44. Por eso esta prueba verifica el saldo, no ese metodo.
    assert resultado.final_balance().principal == Decimal("427900.00")
    assert resultado.final_balance().interest > Decimal("0.00")
    assert resultado.total_payments_applied() == Decimal("0.00")


def test_civil_familia_aplica_un_abono_reduciendo_el_saldo():
    strategy = CivilFamiliaStrategy()
    obligacion = _obligacion_puntual()
    abono = Abono(
        id=1,
        obligacion_id=1,
        fecha=date(2025, 12, 1),
        monto=Decimal("100000.00"),
        referencia="ref-1",
    )

    resultado = strategy.liquidar(
        obligaciones=[obligacion], abonos=[abono], fecha_corte=date(2026, 1, 1)
    )

    assert resultado.total_payments_applied() == Decimal("100000.00")
    assert resultado.final_balance().total() < obligacion.valor


def test_civil_familia_expande_obligacion_recurrente_en_cuotas_mensuales():
    strategy = CivilFamiliaStrategy()
    obligacion = Obligacion(
        id=2,
        expediente_id=1,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        dia_pago=5,
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2026, 3, 5),
    )

    resultado = strategy.liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 3, 5)
    )

    # 3 cuotas de 500000 causadas: enero, febrero, marzo
    assert resultado.final_balance().principal == Decimal("1500000.00")


def test_civil_familia_recurrente_nino_beneficiario_deja_de_causar_cuotas_al_cumplir_18():
    """Sprint 74: una obligacion RECURRENTE de Civil/Familia con un beneficiario
    NINO sin discapacidad deja de generar cuotas (ephemeral, RecurringScheduler)
    una vez el beneficiario cumple 18 anos, aunque la fecha de corte de la
    liquidacion sea muy posterior. Beneficiario nace 2010-01-05, cumple 18 el
    2028-01-05 -- cuota de dia_pago=5: la vigencia es inclusiva (mismo criterio
    que `Obligacion.fecha_fin` en el resto del motor), asi que la cuota que cae
    justo el dia del cumpleanos (2028-01-05) SI se causa; la de febrero 2028 ya
    no."""
    strategy = CivilFamiliaStrategy()
    obligacion = Obligacion(
        id=3,
        expediente_id=1,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        dia_pago=5,
        fecha_inicio=date(2026, 1, 1),
        beneficiario=Beneficiario(
            nombre="Juan Perez",
            fecha_nacimiento=date(2010, 1, 5),
            tipo=TipoBeneficiario.NINO,
            estudia=False,
        ),
    )

    resultado = strategy.liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2030, 1, 1)
    )

    # 25 cuotas: enero 2026 a enero 2028 inclusive (la de enero 2028 coincide
    # con el cumpleanos 18, todavia vigente) -- sin el tope de vigencia, la
    # fecha de corte 2030-01-01 habria generado 49 cuotas (enero 2026 a enero
    # 2030).
    assert resultado.final_balance().principal == Decimal("500000.00") * 25


def test_civil_familia_recurrente_nino_discapacidad_permanente_no_se_corta_por_edad():
    """Contraparte del test anterior: un NINO_DISCAPACIDAD permanente es
    vitalicio -- la obligacion sigue generando cuotas hasta la fecha de corte,
    igual que si no tuviera beneficiario capturado."""
    strategy = CivilFamiliaStrategy()
    obligacion = Obligacion(
        id=4,
        expediente_id=1,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        dia_pago=5,
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2026, 3, 5),
        beneficiario=Beneficiario(
            nombre="Maria Perez",
            fecha_nacimiento=date(2000, 1, 1),
            tipo=TipoBeneficiario.NINO_DISCAPACIDAD,
            discapacidad_permanente=True,
        ),
    )

    resultado = strategy.liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 3, 5)
    )

    assert resultado.final_balance().principal == Decimal("1500000.00")


def test_civil_familia_recurrente_conyuge_beneficiario_no_aplica_limite_de_edad():
    """Definicion de Hecho del Sprint 74, punto 2: un caso con beneficiario
    CONYUGE no debe aplicar el limite de edad de los ninos, sin importar que
    fecha de nacimiento tenga capturada."""
    strategy = CivilFamiliaStrategy()
    obligacion = Obligacion(
        id=5,
        expediente_id=1,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Alimentos conyuge",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        dia_pago=5,
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2026, 3, 5),
        beneficiario=Beneficiario(
            nombre="Ana Perez",
            # Si esta fecha se tratara como la de un NINO, ya tendria mas de 18
            # años en 2026 -- confirma que el tope de edad de NINO no se aplica.
            fecha_nacimiento=date(1990, 1, 1),
            tipo=TipoBeneficiario.CONYUGE,
        ),
    )

    resultado = strategy.liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 3, 5)
    )

    assert resultado.final_balance().principal == Decimal("1500000.00")


def test_civil_familia_recurrente_con_reajuste_y_cuotas_generadas_no_duplica_capital():
    """Sprint 41, Task 4: si la obligacion RECURRENTE tiene tipo_reajuste_anual
    activo Y ya tiene cuotas hijas persistidas (obligacion_padre_id apuntando a
    ella, generadas por app/services/reajuste_anual.py), liquidar() debe usar
    SOLO esas cuotas hijas (como cualquier PUNTUAL normal) -- la obligacion
    padre no debe volver a expandirse con RecurringScheduler, o el capital de
    cada cuota contaria doble."""
    strategy = CivilFamiliaStrategy()
    padre = Obligacion(
        id=10,
        expediente_id=1,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        dia_pago=5,
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2026, 3, 5),
        tipo_reajuste_anual=TipoReajusteAnual.SMMLV,
    )
    cuota_enero = Obligacion(
        id=11,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Cuota alimentaria de enero 2026",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 5),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        obligacion_padre_id=10,
    )
    cuota_febrero = Obligacion(
        id=12,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Cuota alimentaria de febrero 2026",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 2, 5),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        obligacion_padre_id=10,
    )

    resultado = strategy.liquidar(
        obligaciones=[padre, cuota_enero, cuota_febrero], abonos=[], fecha_corte=date(2026, 3, 5)
    )

    # Solo las 2 cuotas hijas (500000 x 2 = 1000000) -- la obligacion padre no
    # aporta capital propio, ni las 3 cuotas fantasma que RecurringScheduler
    # habria generado por su cuenta (que habria dado 2500000: 1000000 de las
    # cuotas reales + 1500000 fantasma).
    assert resultado.final_balance().principal == Decimal("1000000.00")


def test_civil_familia_cuota_hija_usa_capital_primero_en_su_propio_abono():
    # Sprint 75, Task 2: toda cuota-hija (Obligacion PUNTUAL generada por
    # generar_cuotas_mensuales, obligacion_padre_id seteado) debe liquidar sus
    # propios abonos con capital-primero -- sin este wiring, un abono directo
    # sobre la cuota (fuera de la cascada, ej. via AbonoFormDialog) usaria por
    # error el orden legal general (interes antes que capital).
    obligacion_recurrente = _obligacion_civil_familia_recurrente_persistida(
        valor=Decimal("150000.00"),
        fecha_inicio=date(2022, 4, 1),
        tasa_efectiva_anual=Decimal("12.00"),
        tipo_reajuste_anual=TipoReajusteAnual.NINGUNO,
    )
    cuotas = generar_cuotas_mensuales(obligacion_recurrente, fecha_corte=date(2024, 4, 1))
    cuota_marzo = next(c for c in cuotas if c.fecha_origen == date(2024, 3, 1))
    assert cuota_marzo.obligacion_padre_id == obligacion_recurrente.id

    # Abono que cubre el capital de esa cuota individual (150000.00) mas solo una
    # parte de su interes de mora (aprox. 444.00 causados en 31 dias al 12% EA) --
    # calibrado para que el resultado sea distinto segun el orden de imputacion:
    # capital-primero deja saldo en INTERES; interes-primero (el orden legal
    # general) dejaria saldo en CAPITAL.
    abono = Abono(obligacion_id=cuota_marzo.id, fecha=date(2024, 4, 1), monto=Decimal("151000.00"))

    # Se liquida SOLO la cuota-hija (no el expediente completo con el padre y las
    # demas 24 cuotas hermanas) para poder verificar, sin ruido, el saldo final
    # propio de esta cuota -- liquidar el expediente completo consolida el
    # capital_base de TODAS las obligaciones del expediente en cada fila
    # (_fusionar_resultados), lo que enmascararia esta verificacion puntual.
    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[cuota_marzo],
        abonos=[abono],
        fecha_corte=date(2024, 4, 1),
    )

    saldo = resultado.final_balance()
    assert saldo.principal == Decimal("0.00")
    assert saldo.interest > Decimal("0.00")


def test_civil_familia_recurrente_sin_reajuste_y_cuotas_generadas_no_duplica_capital():
    """Bug encontrado en revision de codigo del Sprint 75 (Task 1 + Task 2):
    Task 1 hizo que generar_cuotas_mensuales funcione tambien para
    tipo_reajuste_anual = NINGUNO (antes solo SMMLV/IPC podian tener cuotas
    hijas reales). El guard de _eventos_de_obligacion que evita re-expandir
    una obligacion RECURRENTE padre que ya tiene cuotas hijas generadas
    exigia `reajuste_activo` (SMMLV/IPC) ademas de la membresia en
    ids_con_cuotas_generadas -- por lo que una obligacion NINGUNO con cuotas
    reales generadas NO se saltaba la expansion efimera de FamilyScheduler,
    duplicando el capital (una vez via las cuotas reales, otra vez via los
    eventos fantasma). Ver test analogo para SMMLV/IPC arriba:
    test_civil_familia_recurrente_con_reajuste_y_cuotas_generadas_no_duplica_capital."""
    obligacion_recurrente = _obligacion_civil_familia_recurrente_persistida(
        valor=Decimal("150000.00"),
        fecha_inicio=date(2024, 1, 1),
        tasa_efectiva_anual=Decimal("12.00"),
        tipo_reajuste_anual=TipoReajusteAnual.NINGUNO,
    )
    cuotas = generar_cuotas_mensuales(obligacion_recurrente, fecha_corte=date(2024, 3, 1))
    assert len(cuotas) == 3
    for cuota in cuotas:
        assert cuota.obligacion_padre_id == obligacion_recurrente.id

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_recurrente, *cuotas],
        abonos=[],
        fecha_corte=date(2024, 3, 1),
    )

    # Solo las 3 cuotas hijas reales (150000 x 3 = 450000) -- la obligacion
    # padre no debe aportar capital propio via expansion efimera encima de
    # las cuotas ya generadas. Sin el fix, esto da 900000.00 (el doble).
    total_esperado = sum((cuota.valor for cuota in cuotas), Decimal("0.00"))
    assert total_esperado == Decimal("450000.00")
    assert resultado.final_balance().principal == total_esperado


def test_civil_familia_recurrente_con_reajuste_pero_sin_cuotas_generadas_usa_expansion_efimera():
    """Complemento del test anterior: si tipo_reajuste_anual esta activo pero
    TODAVIA no se generaron cuotas hijas (el usuario no presiono "Generar
    cuotas" en la UI), se preserva el comportamiento anterior a este sprint
    (expansion efimera con RecurringScheduler, capital constante) -- liquidar
    debe seguir funcionando, no producir un saldo en cero."""
    strategy = CivilFamiliaStrategy()
    padre = Obligacion(
        id=20,
        expediente_id=1,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        dia_pago=5,
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2026, 3, 5),
        tipo_reajuste_anual=TipoReajusteAnual.SMMLV,
    )

    resultado = strategy.liquidar(obligaciones=[padre], abonos=[], fecha_corte=date(2026, 3, 5))

    # 3 cuotas efimeras de 500000 (enero, febrero, marzo), igual que la obligacion
    # sin reajuste -- mismo comportamiento previo a este sprint.
    assert resultado.final_balance().principal == Decimal("1500000.00")


def test_civil_familia_fechas_fijas_sin_cuotas_generadas_usa_expansion_efimera_por_fechas():
    """Sprint 73: una obligacion RECURRENTE con tipo_recurrencia
    FECHAS_ANUALES_FIJAS, liquidada ANTES de presionar "Generar cuotas" (sin
    hijas persistidas todavia), debe expandirse efimeramente en las fechas
    MM-DD configuradas -- NUNCA en 12 cuotas mensuales (que es justo el bug
    que este sprint corrige: antes de este cambio, el fallback de
    _eventos_de_obligacion solo sabia expandir mensualmente)."""
    strategy = CivilFamiliaStrategy()
    obligacion = Obligacion(
        id=30,
        expediente_id=1,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Gastos de vestuario",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("150000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2026, 12, 31),
        tipo_recurrencia=TipoRecurrencia.FECHAS_ANUALES_FIJAS,
        fechas_anuales_fijas=serializar_fechas_anuales(["06-15", "12-15", "03-22"]),
    )

    resultado = strategy.liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 12, 31)
    )

    # Exactamente 3 ocurrencias de 150000 (450000 total) -- no 12 cuotas
    # mensuales (que habrian dado 1800000).
    assert resultado.final_balance().principal == Decimal("450000.00")


def test_civil_familia_fechas_fijas_con_cuotas_generadas_no_duplica_capital():
    """Complemento del test anterior: una vez que existen cuotas hijas reales
    (obligacion_padre_id apuntando a la RECURRENTE padre), la obligacion padre
    no debe aportar capital propio -- mismo criterio ya probado para
    reajuste SMMLV/IPC (Sprint 41), ahora generalizado a cualquier obligacion
    con cuotas hijas persistidas, sin importar el generador que las creo."""
    strategy = CivilFamiliaStrategy()
    padre = Obligacion(
        id=31,
        expediente_id=1,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Gastos de vestuario",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("150000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2026, 12, 31),
        tipo_recurrencia=TipoRecurrencia.FECHAS_ANUALES_FIJAS,
        fechas_anuales_fijas=serializar_fechas_anuales(["06-15", "12-15", "03-22"]),
    )
    cuota_marzo = Obligacion(
        id=32,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Gastos de vestuario - 22/03/2026",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2026, 3, 22),
        valor=Decimal("150000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        obligacion_padre_id=31,
    )

    resultado = strategy.liquidar(
        obligaciones=[padre, cuota_marzo], abonos=[], fecha_corte=date(2026, 12, 31)
    )

    # Solo la cuota hija real (150000) -- ni las 3 fantasma de la expansion
    # efimera (450000), ni el capital propio de la obligacion padre.
    assert resultado.final_balance().principal == Decimal("150000.00")


def test_civil_familia_puntual_sin_indexacion_no_genera_evento_indexation():
    strategy = CivilFamiliaStrategy()
    obligacion = _obligacion_puntual()  # aplica_indexacion_ipc no seteado -> falsy

    resultado = strategy.liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
    )

    assert all(item.balance.event_type != "INDEXATION" for item in resultado.items)
    assert resultado.final_balance().indexation == Decimal("0.00")


def test_civil_familia_puntual_con_indexacion_genera_evento_indexation_con_monto_correcto():
    obligacion = Obligacion(
        id=3,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Dano emergente",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2024, 7, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=True,
    )

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 12, 31)
    )

    eventos_indexacion = [
        item for item in resultado.items if item.balance.event_type == "INDEXATION"
    ]
    assert len(eventos_indexacion) == 1
    # Sprint 80: ambas fechas (2024-07-01 y 2025-12-31) caen dentro del rango
    # cubierto por el indice IPC MENSUAL real (_IPC_MENSUAL, 2003-01 a
    # 2026-03), asi que CivilFamiliaStrategy ya usa
    # get_ipc_interpolado_mensual_for_date en vez de la anual -- el monto
    # cambio de 77,633.53 (formula anual, version pre-Sprint-80 de este test)
    # a 61,933.78 (formula mensual). Recalculado con el motor real, no a mano.
    assert eventos_indexacion[0].indexation_amount == Decimal("61933.78")
    assert eventos_indexacion[0].concept == "Indexación IPC — Dano emergente"
    assert resultado.final_balance().indexation == Decimal("61933.78")


def test_civil_familia_recurrente_con_indexacion_cada_cuota_indexa_desde_su_propia_fecha():
    obligacion = Obligacion(
        id=4,
        expediente_id=1,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2025, 1, 1),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        dia_pago=5,
        fecha_inicio=date(2025, 1, 1),
        fecha_fin=date(2025, 2, 5),
        aplica_indexacion_ipc=True,
    )

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 12, 31)
    )

    eventos_indexacion = sorted(
        (item for item in resultado.items if item.balance.event_type == "INDEXATION"),
        key=lambda item: item.date,
    )
    # 2 cuotas (5-ene y 5-feb-2025), cada una con su propio monto de indexacion
    # porque cada una arranca a indexar desde una fecha distinta -- si ambas
    # dieran el mismo monto, seria señal de que se esta usando fecha_inicio de
    # la obligacion en vez de la fecha de cada cuota.
    assert len(eventos_indexacion) == 2
    assert eventos_indexacion[0].date == date(2025, 1, 5)
    assert eventos_indexacion[1].date == date(2025, 2, 5)
    # Sprint 80: ambas cuotas caen dentro del rango IPC mensual (2003-01 a
    # 2026-03), asi que se recalcularon con get_ipc_interpolado_mensual_for_date
    # en vez de la anual (valores previos: 25133.13/22869.89) -- recalculado
    # con el motor real.
    assert eventos_indexacion[0].indexation_amount == Decimal("24709.43")
    assert eventos_indexacion[1].indexation_amount == Decimal("19563.64")
    assert eventos_indexacion[0].indexation_amount != eventos_indexacion[1].indexation_amount


def test_civil_familia_indexacion_dentro_del_rango_mensual_usa_ipc_mensual_no_anual():
    # Sprint 80: ambas fechas (causacion y corte) caen dentro del rango
    # cubierto por _IPC_MENSUAL (2003-01 a 2026-03), asi que
    # CivilFamiliaStrategy._evento_indexacion debe usar
    # get_ipc_interpolado_mensual_for_date (exigido por el despacho, Sprint 8)
    # en vez de la interpolacion anual generica. Se compara contra el calculo
    # esperado usando la funcion mensual directamente, y se confirma que NO
    # coincide con lo que daria la interpolacion anual (para probar que
    # efectivamente cambio de una formula a otra, no solo que el motor sigue
    # sin tronar).
    obligacion = Obligacion(
        id=3,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Dano emergente",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2024, 7, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=True,
    )

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 12, 31)
    )

    esperado_mensual = IPCIndexation.calculate(
        capital=Decimal("1000000.00"),
        initial_index=get_ipc_interpolado_mensual_for_date(date(2024, 7, 1)),
        final_index=get_ipc_interpolado_mensual_for_date(date(2025, 12, 31)),
    )
    esperado_anual = IPCIndexation.calculate(
        capital=Decimal("1000000.00"),
        initial_index=get_ipc_interpolado_for_date(date(2024, 7, 1)),
        final_index=get_ipc_interpolado_for_date(date(2025, 12, 31)),
    )
    assert esperado_mensual != esperado_anual  # las dos formulas dan numeros distintos

    eventos_indexacion = [
        item for item in resultado.items if item.balance.event_type == "INDEXATION"
    ]
    assert len(eventos_indexacion) == 1
    assert eventos_indexacion[0].indexation_amount == esperado_mensual
    assert resultado.final_balance().indexation == esperado_mensual


def test_civil_familia_indexacion_fuera_del_rango_mensual_cae_a_interpolacion_anual():
    # Sprint 80: fecha_causacion (1999) es anterior al primer mes cargado en
    # _IPC_MENSUAL (2003-01) -- get_ipc_interpolado_mensual_for_date lanza
    # IPCMensualNoDisponibleError, y el fallback documentado en
    # CivilFamiliaStrategy._evento_indexacion debe usar la interpolacion anual
    # para AMBAS fechas (nunca mezclar un indice mensual con uno anual: son
    # series con bases distintas, y mezclarlas arruinaria la razon
    # final_index/initial_index).
    obligacion = Obligacion(
        id=3,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Dano emergente antiguo",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(1999, 6, 15),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=True,
    )

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 12, 31)
    )

    esperado_anual = IPCIndexation.calculate(
        capital=Decimal("1000000.00"),
        initial_index=get_ipc_interpolado_for_date(date(1999, 6, 15)),
        final_index=get_ipc_interpolado_for_date(date(2025, 12, 31)),
    )

    eventos_indexacion = [
        item for item in resultado.items if item.balance.event_type == "INDEXATION"
    ]
    assert len(eventos_indexacion) == 1
    assert eventos_indexacion[0].indexation_amount == esperado_anual


def test_civil_familia_recurrente_con_indexacion_reutiliza_ipc_entre_cuotas_del_mismo_anio(
    monkeypatch,
):
    from app.services import parametro_service

    llamadas = []
    original = parametro_service._resolver_fila

    def _contando(clave, fecha):
        llamadas.append((clave, fecha))
        return original(clave, fecha)

    monkeypatch.setattr(parametro_service, "_resolver_fila", _contando)

    obligacion = Obligacion(
        id=99,
        expediente_id=1,
        tipo=TipoObligacion.RECURRENTE,
        concepto="Cuota alimentaria",
        categoria="CHILD_SUPPORT",
        fecha_origen=date(2025, 1, 1),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        dia_pago=5,
        fecha_inicio=date(2025, 1, 1),
        fecha_fin=date(2025, 12, 5),
        aplica_indexacion_ipc=True,
    )

    CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 12, 5)
    )

    llamadas_ipc = [llamada for llamada in llamadas if llamada[0] == "IPC_INDICE_ACUMULADO"]
    # 12 cuotas (una por mes de 2025) todas resuelven IPC_INDICE_ACUMULADO
    # contra date(2025,1,1) (fecha_causacion, mismo año) y date(2025,1,1)
    # (fecha_corte 2025-12-05, tambien 2025) -- con la cache activa, ambas
    # colapsan a una sola consulta real en vez de hasta 24.
    assert len(llamadas_ipc) <= 2


def test_civil_familia_genera_evento_de_costas_si_esta_configurado():
    # valor = 123.500.000, fecha_origen forzada a 2024-06-01 (SMLMV 2024 =
    # 1.300.000.00): punto medio exacto del tier menor cuantia (52.000.000 a
    # 195.000.000) -> pct = 7% -> costas = 8.645.000,00. Mismo caso de
    # referencia usado en Tasks 4, 11, 13 y 14.
    # Sprint 61: tasa_efectiva_anual = 0.00 ahora activa el fallback a
    # CIVIL_ANNUAL_RATE (ya sembrada por la fixture autouse de este archivo) --
    # aunque este test no le importa el interes, fecha_corte == fecha_origen
    # asi que nunca se acumula ninguno de todas formas.
    obligacion = _obligacion_puntual(valor=_Decimal("123500000.00"))
    obligacion.fecha_origen = _date(2024, 6, 1)
    obligacion.tasa_efectiva_anual = _Decimal("0.00")
    obligacion.costas_tipo_proceso = "declarativo_general"
    obligacion.costas_instancia = "primera"

    resultado = CivilFamiliaStrategy().liquidar(
        [obligacion],
        [],
        fecha_corte=obligacion.fecha_origen,
    )
    tipos_evento = {item.balance.event_type for item in resultado.items}
    assert "COSTAS_PROCESALES" in tipos_evento
    # Sprint 79: costas fuera de principal (nunca generan interes).
    assert resultado.final_balance().principal == _Decimal("123500000.00")
    assert resultado.final_balance().costas == _Decimal("8645000.00")
    assert resultado.final_balance().total() == _Decimal("132145000.00")  # 123.500.000 + 8.645.000


def test_civil_familia_obligaciones_tasas_distintas_fechas_solapadas_usan_tasa_propia():
    fecha_corte = date(2026, 1, 11)
    obligacion_a = Obligacion(
        id=101,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Obligacion A",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("12.00"),
    )
    obligacion_b = Obligacion(
        id=102,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Obligacion B",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("24.00"),
    )

    resultado_combinado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_a, obligacion_b], abonos=[], fecha_corte=fecha_corte
    )
    resultado_solo_a = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_a], abonos=[], fecha_corte=fecha_corte
    )
    resultado_solo_b = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_b], abonos=[], fecha_corte=fecha_corte
    )

    assert resultado_combinado.final_balance().principal == Decimal("2000000.00")
    # El interes combinado debe ser exactamente la suma de cada obligacion liquidada con
    # su propia tasa por separado -- no depende de interacciones entre obligaciones porque
    # no hay abonos en este caso.
    interes_esperado = (
        resultado_solo_a.final_balance().interest + resultado_solo_b.final_balance().interest
    )
    assert resultado_combinado.final_balance().interest == interes_esperado
    # Si el bug de "toma la tasa de la primera obligacion para todo el expediente" siguiera
    # presente, el interes combinado seria 2 * interes_solo_a (ambas al 12%) en vez de la
    # suma de cada una a su propia tasa -- como B esta al doble de tasa que A, estos dos
    # valores son observablemente distintos, asi que esta asercion por si sola detecta el bug.
    assert (
        resultado_combinado.final_balance().interest
        != Decimal("2") * resultado_solo_a.final_balance().interest
    )


def test_civil_familia_abono_de_una_obligacion_no_afecta_el_saldo_de_otra():
    fecha_corte = date(2026, 1, 11)
    obligacion_a = Obligacion(
        id=103,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Obligacion A",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("12.00"),
    )
    obligacion_b = Obligacion(
        id=104,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Obligacion B",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("12.00"),
    )
    abono_a = Abono(
        id=201,
        obligacion_id=103,
        fecha=date(2026, 1, 5),
        monto=Decimal("300000.00"),
        referencia="pago-a",
    )

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_a, obligacion_b], abonos=[abono_a], fecha_corte=fecha_corte
    )
    resultado_solo_b_sin_abono = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_b], abonos=[], fecha_corte=fecha_corte
    )
    resultado_solo_a_con_abono = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_a], abonos=[abono_a], fecha_corte=fecha_corte
    )

    assert resultado.total_payments_applied() == Decimal("300000.00")
    # El interes de B no debe verse afectado por el abono registrado contra A: el interes
    # combinado debe ser exactamente A-con-abono + B-sin-abono, no una mezcla donde el abono
    # de A tambien reduce lo que B acumula.
    interes_esperado = (
        resultado_solo_a_con_abono.final_balance().interest
        + resultado_solo_b_sin_abono.final_balance().interest
    )
    assert resultado.final_balance().interest == interes_esperado


def test_civil_familia_abono_con_obligacion_id_ajeno_al_expediente_lanza_value_error():
    obligacion = _obligacion_puntual()
    abono_huerfano = Abono(
        id=202,
        obligacion_id=999,
        fecha=date(2025, 12, 1),
        monto=Decimal("1000.00"),
        referencia="huerfano",
    )

    with pytest.raises(ValueError):
        CivilFamiliaStrategy().liquidar(
            obligaciones=[obligacion], abonos=[abono_huerfano], fecha_corte=date(2026, 1, 1)
        )


def test_civil_familia_dos_obligaciones_producen_una_sola_fila_de_cierre_consolidada():
    fecha_corte = date(2026, 1, 11)
    obligacion_a = Obligacion(
        id=105,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Obligacion A",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("12.00"),
    )
    obligacion_b = Obligacion(
        id=106,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Obligacion B",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2026, 1, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("24.00"),
    )

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_a, obligacion_b], abonos=[], fecha_corte=fecha_corte
    )

    filas_de_cierre = [
        item for item in resultado.items if item.balance.event_type == "LIQUIDATION_CUTOFF"
    ]
    assert len(filas_de_cierre) == 1
    assert resultado.final_balance().principal == Decimal("2000000.00")


def test_civil_familia_soporta_indexacion_ipc_es_true():
    assert CivilFamiliaStrategy().soporta_indexacion_ipc is True


def test_civil_familia_items_tienen_rate_source_poblado():
    strategy = CivilFamiliaStrategy()
    obligacion = _obligacion_puntual()

    resultado = strategy.liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2026, 1, 1)
    )

    assert all(
        item.rate_source == "Tasa pactada en la obligación (Art. 1617 C.C.)"
        for item in resultado.items
    )


def test_civil_familia_suma_unica_activa_interes_es_mayor_que_legado():
    obligacion_legado = Obligacion(
        id=6,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Dano emergente",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2024, 7, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=False,
    )
    obligacion_suma_unica = Obligacion(
        id=7,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Dano emergente",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2024, 7, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=True,
    )

    resultado_legado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_legado], abonos=[], fecha_corte=date(2025, 12, 31)
    )
    resultado_suma_unica = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_suma_unica], abonos=[], fecha_corte=date(2025, 12, 31)
    )

    # Mismo capital, misma indexacion (61933.78 desde el Sprint 80 -- IPC mensual,
    # ver test_civil_familia_puntual_con_indexacion_...), misma tasa y periodo --
    # la unica diferencia es la base del interes. El interes del legado
    # (87488.20) no cambio con el Sprint 80 porque se calcula solo sobre el
    # capital original, independiente del monto de indexacion; el de Suma
    # Unica si cambio (94283.40 -> 92907.92) porque se calcula sobre
    # principal+indexation.
    assert resultado_legado.final_balance().indexation == Decimal("61933.78")
    assert resultado_suma_unica.final_balance().indexation == Decimal("61933.78")
    # Sprint 76 (formula lineal simple, 0,06/365 = 0,000164383562): legado
    # 1.000.000 -> 164,38/dia x 548 = 90.080,24 (antes 87.488,20); Suma Unica
    # 1.061.933,78 -> 174,56/dia x 548 = 95.658,88 (antes 92.907,92).
    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 90080.24.
    assert resultado_legado.final_balance().interest == Decimal("90082.19")
    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 95658.88.
    assert resultado_suma_unica.final_balance().interest == Decimal("95661.32")
    assert (
        resultado_suma_unica.final_balance().interest > resultado_legado.final_balance().interest
    )


def test_civil_familia_suma_unica_mezclada_liquida_cada_obligacion_con_su_criterio():
    # Desde el Sprint 21, cada obligacion corre en su propio LiquidationCore
    # (PendingDebt independiente, ver _liquidar_por_obligacion), asi que ya no
    # hay un unico saldo compartido a nivel de expediente -- mezclar criterios
    # de Suma Unica entre obligaciones del mismo expediente ya no es un error
    # de captura (a diferencia de la version original de este test, escrita
    # antes del Sprint 21): cada obligacion simplemente liquida con su propio
    # criterio, y _fusionar_resultados suma los saldos individuales.
    obligacion_a = Obligacion(
        id=8,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Dano emergente A",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2024, 7, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=True,
    )
    obligacion_b = Obligacion(
        id=9,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Dano emergente B",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2024, 7, 1),
        valor=Decimal("500000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=False,
    )

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_a, obligacion_b], abonos=[], fecha_corte=date(2025, 12, 31)
    )

    # Verificado contra el motor real (Sprint 80: IPC mensual para
    # CivilFamiliaStrategy): obligacion_a sola (Suma Unica) da
    # indexation=61933.78/interest=92907.92; obligacion_b sola (legado) da
    # indexation=30966.89/interest=43746.84. El resultado fusionado del
    # expediente es la suma exacta de ambos saldos independientes.
    fb = resultado.final_balance()
    assert fb.principal == Decimal("1500000.00")
    assert fb.indexation == Decimal("92900.67")
    # Sprint 76 (lineal simple): 95.658,88 (a) + 82,19 x 548 = 45.040,12 (b)
    # = 140.699,00 (antes, efectiva compuesta: 92.907,92 + 43.746,84 = 136.654,76).
    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 140699.00.
    assert fb.interest == Decimal("140702.42")


def test_civil_familia_suma_unica_ignora_obligaciones_sin_indexacion_activa():
    obligacion_indexada = Obligacion(
        id=10,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Dano emergente",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2024, 7, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=True,
    )
    obligacion_sin_indexar = Obligacion(
        id=11,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Otro concepto",
        categoria="DANOS_MORALES",
        fecha_origen=date(2024, 7, 1),
        valor=Decimal("200000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=False,
        interes_sobre_capital_indexado=False,
    )

    # La obligacion sin indexacion activa no aporta indexation al saldo fusionado,
    # sin importar su propio valor de interes_sobre_capital_indexado (Suma Unica
    # solo tiene efecto cuando aplica_indexacion_ipc tambien es True).
    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_indexada, obligacion_sin_indexar],
        abonos=[],
        fecha_corte=date(2025, 12, 31),
    )
    # Sprint 80: 61933.78 (IPC mensual), ver test_civil_familia_puntual_con_indexacion_...
    assert resultado.final_balance().indexation == Decimal("61933.78")


def test_pdf_pagina_69_ejemplo_credito_indexado_50_millones_2010_a_2025():
    # PDF pag. 69, "Actualizacion por IPC": capital $50.000.000 firmado el 1/1/2010,
    # liquidado el 1/1/2025. El PDF usa indices ilustrativos (140 -> 200, Va=$71.428.571)
    # solo como ejemplo pedagogico; este test usa la serie IPC real del motor
    # (historical_index.py, transcrita de las paginas 55-62 del mismo PDF) para las
    # mismas fechas y el mismo capital, por lo que el resultado numerico es distinto
    # del ilustrativo de la pag. 69 -- ver docstring del test y spec de este sprint.
    obligacion = Obligacion(
        id=12,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Credito indexado",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2010, 1, 1),
        valor=Decimal("50000000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=True,
    )

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 1, 1)
    )

    fb = resultado.final_balance()
    # Va (capital ya indexado) = principal + indexation, calculado con la serie IPC
    # real: Va = 50.000.000 x (IPC(2025-01-01) / IPC(2010-01-01)).
    # Sprint 80: ambas fechas (2010-01-01 y 2025-01-01) caen dentro del rango
    # cubierto por el indice IPC mensual real (2003-01 a 2026-03), asi que
    # CivilFamiliaStrategy ya usa get_ipc_interpolado_mensual_for_date en vez de
    # la anual -- indexation/interest recalculados con el motor real (valores
    # previos, formula anual: indexation=51762113.73, interest=89015614.51).
    assert fb.principal == Decimal("50000000.00")
    assert fb.indexation == Decimal("51749792.77")
    va = fb.principal + fb.indexation
    assert va == Decimal("101749792.77")
    # Paso 2 (Suma Unica): interes civil 6% EA aplicado sobre Va, no sobre el capital
    # historico -- verificado independientemente replicando la acumulacion diaria del
    # motor (DailyInterest + EffectiveRateConverter) con capital=Va constante durante
    # todo el periodo (la indexacion se causa el mismo dia que el capital).
    # Sprint 76 (lineal simple 0,06/365): 101.749.792,77 x 0,000164383562 ->
    # 16.725,99/dia x 5.479 dias = 91.641.699,21 (antes, efectiva compuesta:
    # 89.004.820,88).
    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 91641699.21.
    assert fb.interest == Decimal("91641717.47")

    # Contraste: con el algoritmo legado (interes solo sobre el capital historico),
    # el mismo caso da un interes bastante menor -- confirma que Suma Unica
    # efectivamente cambia el resultado, no solo que el motor no truena.
    obligacion_legado = Obligacion(
        id=13,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Credito indexado",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2010, 1, 1),
        valor=Decimal("50000000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=False,
    )
    resultado_legado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion_legado], abonos=[], fecha_corte=date(2025, 1, 1)
    )
    # Sprint 76 (lineal simple): 8.219,18/dia x 5.479 = 45.032.887,22 (antes 43.737.103,72).
    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 45032887.22.
    assert resultado_legado.final_balance().interest == Decimal("45032876.71")
    assert fb.interest > resultado_legado.final_balance().interest


def test_civil_familia_suma_unica_con_abonos_reproduce_el_patron_x9_tramo_a_tramo():
    """Sprint 104 (antes Sprint 102, que documentaba la brecha): Suma Unica +
    abonos liquida tramo por tramo con el algoritmo del despacho (22/08/2026,
    Respondidas "Sprint 102"): en cada abono se indexa el capital vigente desde
    el corte anterior (IPC_abono / IPC_anterior, indice MENSUAL DANE que usa
    Civil/Familia desde el Sprint 80), se causa interes compuesto con la tasa
    pura mensual 0,0048676 (Respondidas "Sprint 104 (seguimiento)") sobre el
    capital ya indexado, en meses comerciales 30/360, y el abono se imputa
    primero a intereses (Art. 1653 C.C.) y el remanente al capital indexado,
    que pasa a ser la nueva base.

    Caso sintetico (sin cifra del despacho: X9 no trae ejemplo resuelto):
    capital $1.000.000 el 2024-07-01, abonos de $400.000 (2025-01-01) y
    $300.000 (2025-06-01), corte 2025-12-31. Tramos 30/360: 180, 150 y 209
    dias (6, 5 y 6,9666... meses). El calculo de referencia de abajo se hace
    a mano con la formula, sin pasar por el motor; cifras resultantes en los
    asserts literales del final."""
    fecha_origen = date(2024, 7, 1)
    fechas = [fecha_origen, date(2025, 1, 1), date(2025, 6, 1), date(2025, 12, 31)]
    indices = [get_ipc_interpolado_mensual_for_date(f) for f in fechas]
    meses = [Decimal("180") / 30, Decimal("150") / 30, Decimal("209") / 30]
    abonos_montos = [Decimal("400000.00"), Decimal("300000.00")]
    tasa = Decimal("0.0048676")
    centavos = Decimal("0.01")

    base = Decimal("1000000.00")
    indexaciones, intereses = [], []
    for tramo in range(3):
        indexacion = (base * (indices[tramo + 1] / indices[tramo] - 1)).quantize(centavos)
        capital_indexado = base + indexacion
        interes = (capital_indexado * ((1 + tasa) ** meses[tramo] - 1)).quantize(centavos)
        indexaciones.append(indexacion)
        intereses.append(interes)
        if tramo < 2:
            # Ambos abonos cubren el interes del tramo -> el remanente reduce capital.
            assert abonos_montos[tramo] > interes
            base = capital_indexado - (abonos_montos[tramo] - interes)
    capital_final_esperado = capital_indexado
    interes_final_esperado = intereses[2]
    # Mismo primer tramo que ya fijaba el Sprint 102 (indexacion mensual).
    assert indexaciones[0] == Decimal("10701.74")

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[_obligacion_x9()], abonos=_abonos_x9(), fecha_corte=fechas[3]
    )

    filas_abono = [i for i in resultado.items if i.balance.event_type == "PAYMENT"]
    assert [f.indexation_amount for f in filas_abono] == indexaciones[:2]
    assert [f.interest_amount for f in filas_abono] == intereses[:2]
    # Tras cada abono no queda interes pendiente (ambos lo cubren).
    assert all(f.balance.debt.interest == Decimal("0.00") for f in filas_abono)
    # Ya no existe el evento unico de indexacion al corte global.
    assert not any(i.balance.event_type == "INDEXATION" for i in resultado.items)

    final = resultado.final_balance()
    assert final.principal + final.indexation == capital_final_esperado
    assert final.interest == interes_final_esperado
    assert final.total() == capital_final_esperado + interes_final_esperado
    assert resultado.items[-1].indexation_amount == indexaciones[2]
    assert resultado.alertas == []
    # Cifras resultantes (para el abogado): tramo 1 indexa 10.701,74 y causa
    # 29.879,70 (1.010.701,74 x ((1,0048676)^6 - 1)); el abono de 400.000 deja
    # 370.120,30 para capital -> base 640.581,44. Tramo 2: +23.079,51 y 16.310,19
    # de interes -> base 379.971,14. Tramo 3: +5.376,87 y 13.258,81 de interes.
    assert intereses == [Decimal("29879.70"), Decimal("16310.19"), Decimal("13258.81")]
    assert indexaciones[1:] == [Decimal("23079.51"), Decimal("5376.87")]
    assert final.total() == Decimal("398606.82")

    # Contraste con la referencia literal del despacho (funcion aislada, redondeo
    # solo al final, misma serie IPC): mismo resultado salvo centavos de redondeo.
    from app.engine.indexation.suma_unica_con_abonos import (
        liquidar_obligacion_con_abonos_tramo_por_tramo,
    )

    referencia = liquidar_obligacion_con_abonos_tramo_por_tramo(
        capital_historico_inicial=Decimal("1000000.00"),
        fecha_origen=fecha_origen,
        abonos=list(zip(fechas[1:3], abonos_montos, strict=True)),
        fecha_liquidacion_final=fechas[3],
        tasa_interes_mensual=tasa,
        indice_ipc_fn=get_ipc_interpolado_mensual_for_date,
    )
    assert abs(referencia.gran_total_adeudado - final.total()) <= Decimal("0.05")


def test_civil_familia_suma_unica_sin_abonos_no_usa_tramo_a_tramo():
    # Sin abonos el comportamiento de siempre se conserva: evento INDEXATION
    # unico al corte e interes lineal diario sobre el capital indexado.
    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[_obligacion_x9()], abonos=[], fecha_corte=date(2025, 12, 31)
    )
    assert any(i.balance.event_type == "INDEXATION" for i in resultado.items)
    assert "Tasa pura mensual" not in resultado.items[-1].rate_source


def test_civil_familia_abonos_sin_suma_unica_no_usa_tramo_a_tramo():
    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[_obligacion_x9(interes_sobre_capital_indexado=False)],
        abonos=_abonos_x9(),
        fecha_corte=date(2025, 12, 31),
    )
    assert any(i.balance.event_type == "INDEXATION" for i in resultado.items)
    assert all("Tasa pura mensual" not in i.rate_source for i in resultado.items)


def test_civil_familia_tramo_a_tramo_ignora_tasa_pactada_distinta_y_alerta():
    # El despacho fijo la tasa pura 0,0048676 para Suma Unica con abonos; una
    # tasa pactada distinta del 6 % legal no se usa, pero se avisa al abogado.
    con_pactada = CivilFamiliaStrategy().liquidar(
        obligaciones=[_obligacion_x9(tasa=Decimal("12.00"))],
        abonos=_abonos_x9(),
        fecha_corte=date(2025, 12, 31),
    )
    legal = CivilFamiliaStrategy().liquidar(
        obligaciones=[_obligacion_x9()], abonos=_abonos_x9(), fecha_corte=date(2025, 12, 31)
    )
    assert con_pactada.final_balance() == legal.final_balance()
    assert len(con_pactada.alertas) == 1
    assert formatear_porcentaje(Decimal("12.00")) + " EA" in con_pactada.alertas[0]
    assert "0,48676" in con_pactada.alertas[0]


def test_civil_familia_tramo_a_tramo_no_aplica_a_cuotas_hija():
    # Las cuotas generadas por recurrencia (Sprint 75) conservan su cascada
    # capital-primero; el algoritmo tramo a tramo del despacho es para una
    # cantidad unica (X9).
    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[_obligacion_x9(obligacion_padre_id=77)],
        abonos=_abonos_x9(),
        fecha_corte=date(2025, 12, 31),
    )
    assert any(i.balance.event_type == "INDEXATION" for i in resultado.items)


def test_civil_familia_marca_obligacion_prescrita_sin_cambiar_el_total():
    obligacion = _obligacion_puntual()
    obligacion.fecha_origen = date(2015, 1, 1)
    fecha_corte = date(2026, 1, 1)  # 11 años despues -> prescrita bajo EJECUTIVA (5 años)

    referencia = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )
    assert all(not item.prescrita for item in referencia.items)

    _sembrar_prescripcion_ejecutiva()
    marcado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=fecha_corte
    )

    assert any(item.prescrita for item in marcado.items)
    assert marcado.final_balance() == referencia.final_balance()


def test_sprint76_civil_10_millones_30_dias_6_pct_usa_formula_lineal():
    # A mano: 10.000.000 x 0,06 x 30/365 = 49.315,068... -> $49.315,07 exacto.
    # Politica vigente (LEGADA_DIARIA_REDONDEADA): tasa cuantizada a 12
    # decimales (0,000164383562) x 10.000.000 = 1.643,83562 -> 1.643,84 por dia
    # (redondeo diario) x 30 dias = $49.315,20 (+0,13 por el redondeo diario).
    # Con la Opcion B anterior habria dado 1.596,54 x 30 = $47.896,20.
    obligacion = _obligacion_puntual(valor=Decimal("10000000.00"))
    obligacion.fecha_origen = date(2025, 1, 1)

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 1, 31)
    )

    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 49315.20.
    assert resultado.final_balance().interest == Decimal("49315.07")


def test_sprint76_civil_fallback_civil_annual_rate_tambien_es_lineal():
    obligacion = _obligacion_puntual(valor=Decimal("10000000.00"))
    obligacion.fecha_origen = date(2025, 1, 1)
    obligacion.tasa_efectiva_anual = Decimal("0.00")

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=[obligacion], abonos=[], fecha_corte=date(2025, 1, 31)
    )

    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 49315.20.
    assert resultado.final_balance().interest == Decimal("49315.07")


def test_sprint76_civil_politica_exacta_reproduce_el_calculo_a_mano_al_centavo():
    from app.engine.liquidation.politica import PoliticaCausacion
    from app.engine.temporal.schedulers.base import Event

    obligacion = _obligacion_puntual(valor=Decimal("10000000.00"))
    obligacion.fecha_origen = date(2025, 1, 1)
    provider = CivilFamiliaStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2025, 1, 31)
    )
    core = LiquidationCore(
        rate_provider=provider,
        politica_causacion=PoliticaCausacion.EXACTA_POR_PERIODO,
    )
    resultado = core.process(
        [
            Event(
                date=date(2025, 1, 1),
                payload={"amount": Decimal("10000000.00"), "label": "Capital"},
                event_type="DANO_EMERGENTE",
            )
        ],
        cutoff_date=date(2025, 1, 31),
    )

    assert resultado.final_balance().interest == Decimal("49315.07")


def test_sprint76_civil_tasa_pactada_sin_capitalizacion_tambien_es_lineal():
    obligacion = _obligacion_puntual()
    obligacion.tasa_efectiva_anual = Decimal("12.00")
    provider = CivilFamiliaStrategy()._construir_rate_provider_obligacion(
        obligacion, date(2026, 1, 1)
    )
    assert provider.get_rate(date(2025, 12, 1)).value == Decimal("0.12") / Decimal("365")


def test_sprint76_radicado_2224_reproduce_el_gran_total_con_la_opcion_a():
    # Caso de la prueba practica del Sprint 76 (Radicado 2224, ver
    # docs/despacho/Preguntas-Para-Abogado-Abiertas.md): cuota de $300.000/mes desde
    # noviembre de 2023, dia 1, reajustada cada 1 de enero por SMMLV
    # (1.160.000 -> 1.300.000 -> 1.423.500, redondeo encadenado a centavos:
    # 336.206,90 en 2024 y 368.146,56 en 2025), 6 % anual, sin IPC, corte
    # 31/08/2025. Reconstruido con cuotas PUNTUAL equivalentes (los datos reales
    # viven solo en bastium.db). Capital = 2 x 300.000 + 12 x 336.206,90 +
    # 8 x 368.146,56 = 7.579.655,28. Valores esperados con la Opcion A tomados
    # de esa pregunta: intereses 422.866,16 y Gran Total 8.002.521,44 (con la
    # Opcion B anterior: 410.700,80 / 7.990.356,08).
    cuotas = []
    anio, mes = 2023, 11
    while (anio, mes) <= (2025, 8):
        valor = {
            2023: Decimal("300000.00"),
            2024: Decimal("336206.90"),
            2025: Decimal("368146.56"),
        }[anio]
        cuotas.append(
            Obligacion(
                id=len(cuotas) + 1,
                expediente_id=1,
                tipo=TipoObligacion.PUNTUAL,
                concepto=f"Cuota {anio}-{mes:02d}",
                categoria="CHILD_SUPPORT",
                fecha_origen=date(anio, mes, 1),
                valor=valor,
                tasa_efectiva_anual=Decimal("6.00"),
            )
        )
        mes += 1
        if mes == 13:
            anio, mes = anio + 1, 1

    resultado = CivilFamiliaStrategy().liquidar(
        obligaciones=cuotas, abonos=[], fecha_corte=date(2025, 8, 31)
    )

    fb = resultado.final_balance()
    assert fb.principal == Decimal("7579655.28")
    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 422866.16.
    assert fb.interest == Decimal("422840.23")
    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 8002521.44.
    assert fb.principal + fb.interest == Decimal("8002495.51")


def test_sprint79_civil_costas_no_cambian_el_interes_y_suman_en_seco():
    # Misma obligacion Civil con y sin costas, liquidada 6 meses despues del
    # origen: el interes debe ser IDENTICO (las costas no generan interes) y el
    # total debe diferir exactamente en el monto de costas (8.645.000,00, mismo
    # caso de referencia de test_civil_familia_genera_evento_de_costas...).
    def _obligacion(con_costas):
        obligacion = _obligacion_puntual(valor=_Decimal("123500000.00"))
        obligacion.fecha_origen = _date(2024, 6, 1)
        if con_costas:
            obligacion.costas_tipo_proceso = "declarativo_general"
            obligacion.costas_instancia = "primera"
        return obligacion

    fecha_corte = _date(2024, 12, 1)
    sin = CivilFamiliaStrategy().liquidar([_obligacion(False)], [], fecha_corte=fecha_corte)
    con = CivilFamiliaStrategy().liquidar([_obligacion(True)], [], fecha_corte=fecha_corte)

    assert sin.final_balance().interest > _Decimal("0.00")
    assert con.final_balance().interest == sin.final_balance().interest
    assert con.final_balance().costas == _Decimal("8645000.00")
    assert con.final_balance().total() - sin.final_balance().total() == _Decimal("8645000.00")


def _indemnizacion(**kwargs) -> Obligacion:
    campos = {
        "id": 1,
        "expediente_id": 1,
        "tipo": TipoObligacion.PUNTUAL,
        "concepto": "Accidente de tránsito",
        "categoria": "INDEMNIZACION_PERJUICIOS",
        "variante_indemnizacion": "LUCRO_CESANTE_VICTIMA",
        "valor": Decimal("50000000.00"),
        "tasa_efectiva_anual": Decimal("0.00"),
        "fecha_origen": date(2020, 3, 10),
        "aplica_indexacion_ipc": False,
        "interes_sobre_capital_indexado": False,
    }
    campos.update(kwargs)
    return Obligacion(**campos)


def test_indemnizacion_de_perjuicios_queda_bloqueada_con_aviso_y_sin_liquidar_nada():
    resultado = CivilFamiliaStrategy().liquidar([_indemnizacion()], [], date(2026, 6, 1))

    assert resultado.items[-1].balance.debt.principal == Decimal("0.00")
    assert resultado.total_interest_accrued() == Decimal("0.00")
    assert [i.balance.event_type for i in resultado.items] == [
        "INDEMNIZACION_PERJUICIOS_INFORMATIVO",
        "LIQUIDATION_CUTOFF",
    ]
    avisos = [a for a in resultado.alertas if a.startswith("Indemnización de perjuicios")]
    assert len(avisos) == 1
    assert "Lucro cesante de la víctima" in avisos[0]
    assert "aún no está disponible" in avisos[0]


def test_indemnizacion_de_perjuicios_no_cambia_las_cifras_de_otras_obligaciones():
    capital = Obligacion(
        id=2,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Daño emergente plano",
        categoria="DANO_EMERGENTE",
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=Decimal("6.00"),
        fecha_origen=date(2020, 3, 10),
        aplica_indexacion_ipc=False,
        interes_sobre_capital_indexado=False,
    )
    sola = CivilFamiliaStrategy().liquidar([capital], [], date(2026, 6, 1))
    junta = CivilFamiliaStrategy().liquidar([capital, _indemnizacion()], [], date(2026, 6, 1))

    assert junta.items[-1].balance.debt.principal == sola.items[-1].balance.debt.principal
    assert junta.total_interest_accrued() == sola.total_interest_accrued()
    assert junta.items[-1].balance.debt.principal == Decimal("1000000.00")


def test_indemnizacion_de_perjuicios_sin_variante_lo_dice_en_el_aviso():
    resultado = CivilFamiliaStrategy().liquidar(
        [_indemnizacion(variante_indemnizacion=None)], [], date(2026, 6, 1)
    )

    assert any("variante sin elegir" in alerta for alerta in resultado.alertas)
