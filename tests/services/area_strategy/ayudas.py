"""Ayudantes compartidos por las pruebas de esta carpeta.

Partido de `tests/services/test_area_strategy.py` (reorganización de tests, 2026-12-08)."""

from datetime import date
from datetime import datetime as _dt
from decimal import Decimal
from decimal import Decimal as _Decimal

import database.session as session_module
from database.models import (
    Abono,
    Obligacion,
    ParametroLegal,
    TipoContratoLaboral,
    TipoObligacion,
    TipoReajusteAnual,
)


def _obligacion_puntual(expediente_id=1, valor=Decimal("427900.00")):
    return Obligacion(
        id=1,
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Gastos medicos",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2025, 11, 20),
        valor=valor,
        tasa_efectiva_anual=Decimal("6.00"),
    )


def _obligacion_civil_familia_recurrente_persistida(
    valor: Decimal,
    fecha_inicio: date,
    tasa_efectiva_anual: Decimal,
    tipo_reajuste_anual: TipoReajusteAnual,
    expediente_id: int = 1,
) -> Obligacion:
    """Persiste una obligacion RECURRENTE de Civil/Familia en la sesion en memoria
    (fixture autouse `_parametros_legales_en_memoria` de este archivo) -- necesario
    porque `generar_cuotas_mensuales` (Sprint 41/75) requiere una obligacion con `id`
    real para poder generar y persistir las cuotas hijas."""
    session = session_module.get_session()
    obligacion = Obligacion(
        expediente_id=expediente_id,
        tipo=TipoObligacion.RECURRENTE,
        concepto="CUOTA ALIMENTARIA",
        categoria="CHILD_SUPPORT",
        fecha_origen=fecha_inicio,
        fecha_inicio=fecha_inicio,
        dia_pago=fecha_inicio.day,
        valor=valor,
        tasa_efectiva_anual=tasa_efectiva_anual,
        tipo_reajuste_anual=tipo_reajuste_anual,
    )
    session.add(obligacion)
    session.commit()
    session.close()
    return obligacion


def _obligacion_comercial(
    expediente_id=1,
    valor=Decimal("1000000.00"),
    tasa_remuneratoria=Decimal("6.00"),
    tasa_moratoria=Decimal("24.00"),
    ibc=Decimal("20.00"),
    fecha_origen=date(2025, 1, 1),
    fecha_vencimiento=date(2025, 2, 1),
    anatocismo_demanda_judicial=False,
    anatocismo_fecha_acuerdo=None,
):
    return Obligacion(
        id=1,
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Capital de pagare",
        categoria="CAPITAL_PAGARE",
        fecha_origen=fecha_origen,
        valor=valor,
        tasa_efectiva_anual=tasa_remuneratoria,
        tasa_moratoria_anual=tasa_moratoria,
        fecha_vencimiento=fecha_vencimiento,
        ibc_vigente_anual=ibc,
        anatocismo_demanda_judicial=anatocismo_demanda_judicial,
        anatocismo_fecha_acuerdo=anatocismo_fecha_acuerdo,
    )


def _interes_referencia_ea_compuesta(
    capital: Decimal, tasa_anual_pct: Decimal, fecha_origen: date, fecha_corte: date
) -> Decimal:
    """Referencia independiente del interes de una tasa EFECTIVA ANUAL compuesta
    (Opcion B, `EffectiveRateConverter.annual_to_daily`) sobre capital constante,
    con la politica exacta (suma sin redondear y UN solo redondeo por tramo, Sprint 131), desde el
    dia siguiente a `fecha_origen` hasta `fecha_corte` inclusive. Sprint 76: antes
    estos tests usaban CivilFamiliaStrategy como referencia de "la misma tasa sin
    correccion de usura", pero desde ese sprint Civil/Familia convierte con la
    formula lineal simple y Comercial (Art. 884) sigue con la efectiva compuesta."""
    from decimal import localcontext

    from app.engine.interest.rate_conversion import EffectiveRateConverter
    from app.engine.math.rounding import Rounding
    from config.decimal_config import CONTEXTO_FORENSE

    tasa_diaria = EffectiveRateConverter.annual_to_daily(tasa_anual_pct)
    with localcontext(CONTEXTO_FORENSE):
        return Rounding.money(capital * tasa_diaria.value * (fecha_corte - fecha_origen).days)


class _TRMProviderDeCalendario:
    """Test double de TRMProvider (Sprint 12): retorna una TRM distinta por
    fecha exacta, para probar que la conversion es realmente dinamica -- nunca
    hace red."""

    def __init__(self, trm_por_fecha: dict):
        self._trm_por_fecha = trm_por_fecha

    def get_trm(self, fecha_referencia):
        return self._trm_por_fecha[fecha_referencia]


def _obligacion_sancionatoria(
    expediente_id=1,
    cantidad_smlmv_uvt=Decimal("2"),
    fecha_origen=date(2019, 6, 1),
    tasa_efectiva_anual=Decimal("0.00"),
):
    return Obligacion(
        id=1,
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Multa SIC",
        categoria="MULTA_SANCIONATORIA",
        fecha_origen=fecha_origen,
        valor=Decimal("0.00"),
        tasa_efectiva_anual=tasa_efectiva_anual,
        cantidad_smlmv_uvt=cantidad_smlmv_uvt,
    )


def _obligacion_honorarios(
    expediente_id=1,
    honorarios_fijos_pactados=Decimal("1000000.00"),
    cuota_litis_pactada_pct=Decimal("20.00"),
    beneficio_obtenido=Decimal("10000000.00"),
    costas_pct_manual=None,
    fecha_origen=date(2026, 1, 1),
    tasa_efectiva_anual=Decimal("0.00"),
):
    return Obligacion(
        id=1,
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Honorarios proceso ejecutivo",
        categoria="HONORARIOS_PROFESIONALES",
        fecha_origen=fecha_origen,
        valor=Decimal("0.00"),
        tasa_efectiva_anual=tasa_efectiva_anual,
        honorarios_fijos_pactados=honorarios_fijos_pactados,
        cuota_litis_pactada_pct=cuota_litis_pactada_pct,
        beneficio_obtenido=beneficio_obtenido,
        costas_pct_manual=costas_pct_manual,
    )


def _obligacion_laboral(
    expediente_id=1,
    salario=Decimal("3000000.00"),
    fecha_inicio=date(2020, 1, 1),
    fecha_fin=date(2020, 12, 31),
    pagada=False,
    fecha_pago_total=None,
    tipo=TipoObligacion.PUNTUAL,
    despido_injustificado=False,
    tipo_contrato_laboral=TipoContratoLaboral.INDEFINIDO,
    fecha_fin_pactada=None,
):
    return Obligacion(
        id=1,
        expediente_id=expediente_id,
        tipo=tipo,
        concepto="Liquidacion de contrato",
        categoria="LIQUIDACION_CONTRATO_LABORAL",
        fecha_origen=fecha_inicio,
        valor=salario,
        tasa_efectiva_anual=Decimal("0.00"),
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        pagada=pagada,
        fecha_pago_total=fecha_pago_total,
        despido_injustificado=despido_injustificado,
        tipo_contrato_laboral=tipo_contrato_laboral,
        fecha_fin_pactada=fecha_fin_pactada,
    )


def _obligacion_tributaria(
    expediente_id=1,
    categoria="IMPUESTO_A_CARGO",
    fecha_origen=date(2024, 3, 1),
    valor=Decimal("0.00"),
    base_sancion_tributaria=None,
    meses_extemporaneidad=None,
    sancion_agravada=False,
    ingresos_brutos=None,
    devoluciones_rebajas_descuentos=None,
    costos=None,
    deducciones=None,
    rentas_exentas=None,
):
    return Obligacion(
        id=1,
        expediente_id=expediente_id,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Impuesto de renta 2024",
        categoria=categoria,
        fecha_origen=fecha_origen,
        valor=valor,
        tasa_efectiva_anual=Decimal("0.00"),
        base_sancion_tributaria=base_sancion_tributaria,
        meses_extemporaneidad=meses_extemporaneidad,
        sancion_agravada=sancion_agravada,
        ingresos_brutos=ingresos_brutos,
        devoluciones_rebajas_descuentos=devoluciones_rebajas_descuentos,
        costos=costos,
        deducciones=deducciones,
        rentas_exentas=rentas_exentas,
    )


def _obligacion_x9(tasa=Decimal("6.00"), interes_sobre_capital_indexado=True, **extra):
    return Obligacion(
        id=500,
        expediente_id=1,
        tipo=TipoObligacion.PUNTUAL,
        concepto="Prueba Sprint 104 (X9)",
        categoria="DANO_EMERGENTE",
        fecha_origen=date(2024, 7, 1),
        valor=Decimal("1000000.00"),
        tasa_efectiva_anual=tasa,
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=interes_sobre_capital_indexado,
        **extra,
    )


def _abonos_x9():
    return [
        Abono(
            id=1,
            obligacion_id=500,
            fecha=date(2025, 1, 1),
            monto=Decimal("400000.00"),
            referencia="a1",
        ),
        Abono(
            id=2,
            obligacion_id=500,
            fecha=date(2025, 6, 1),
            monto=Decimal("300000.00"),
            referencia="a2",
        ),
    ]


def _sembrar_prescripcion_ejecutiva(meses=60):
    session = session_module.get_session()
    session.add(
        ParametroLegal(
            clave="PRESCRIPCION_EJECUTIVA_MESES",
            valor=_Decimal(meses),
            vigente_desde=date(1900, 1, 1),
            vigente_hasta=None,
            usuario="test",
            motivo=None,
            creado_en=_dt.now(),
        )
    )
    session.commit()
    session.close()


_TASA_LINEAL_6 = Decimal("0.06") / Decimal("365")
