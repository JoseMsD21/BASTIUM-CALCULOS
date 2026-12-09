from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.engine.indexation.historical_index import get_smlmv_for_year
from app.engine.labor.aportes_por_periodo import (
    ALERTA_TARIFA_ANTERIOR_2003,
    tarifa_pension_total,
    tarifa_salud_total,
)
from app.engine.math.rounding import Rounding
from app.services.parametro_service import get_parametro

TOPE_ARL_PCT = Decimal("0.087")  # Ley 1562/2012: tope maximo para cualquier nivel de riesgo ARL


@dataclass(frozen=True)
class CotizacionesResult:
    ibc_mensual: Decimal
    monto_pension: Decimal
    monto_salud: Decimal
    monto_arl: Decimal
    monto_fsp: Decimal
    total: Decimal
    alertas: tuple[str, ...] = ()


class SeguridadSocialCalculator:
    """
    Cotizaciones de seguridad social (pension, salud, ARL, FSP) sobre el IBC
    de un contrato laboral, para reclamarlas como aportes dejados de pagar
    dentro de una liquidacion judicial (PDF pags. 51-52, "Middleware de
    Seguridad Social: Cotizaciones").

    Base de aporte: monto total (empleador + trabajador), no solo la porcion
    del empleador -- decision tomada con el usuario, ver spec del Sprint 16.
    """

    @staticmethod
    def calcular(
        salario_base: Decimal,
        dias_trabajados: int,
        dias_suspension: int,
        nivel_riesgo_arl: str,
        fecha_referencia: date,
        fecha_inicio: date | None = None,
    ) -> CotizacionesResult:
        """Con `fecha_inicio`, pensión y salud usan la tarifa del año en que se causó
        cada día (respuesta del despacho del 27/11/2026, Sprint 119 P3; Sprint 131,
        bloque F); sin ella, la del año de `fecha_referencia`. Los días anteriores a 2003
        no tienen tarifa verificada: no suman y el resultado trae la alerta."""
        dias_trab = Decimal(str(dias_trabajados))
        dias_susp = Decimal(str(dias_suspension))

        smmlv = get_smlmv_for_year(fecha_referencia.year)
        ibc = min(max(salario_base, smmlv), smmlv * Decimal("25"))  # PDF pag. 51: 1-25 SMMLV

        monto_pension = Decimal("0.00")
        monto_salud = Decimal("0.00")
        alertas: list[str] = []
        for periodo, dias in _dias_por_anio(fecha_inicio, fecha_referencia, dias_trabajados):
            pct_pension = tarifa_pension_total(periodo)
            pct_salud = tarifa_salud_total(periodo)
            if pct_pension is None or pct_salud is None:
                if ALERTA_TARIFA_ANTERIOR_2003 not in alertas:
                    alertas.append(ALERTA_TARIFA_ANTERIOR_2003)
                continue
            monto_pension += Rounding.money(ibc * pct_pension * dias / Decimal("30"))
            monto_salud += Rounding.money(ibc * pct_salud * dias / Decimal("30"))

        dias_con_arl = dias_trab - dias_susp  # suspension excluye SOLO ARL (PDF pag. 52)
        # Tope legal del 8.7% (Ley 1562/2012, respuesta del despacho Sprint 16): se aplica
        # sin importar el valor cargado en parametros_legales -- si alguien sube un nivel de
        # riesgo por encima de eso desde la pantalla de Parametros, el motor sigue
        # respetando el tope legal, no el valor cargado.
        arl_pct = min(
            get_parametro(f"SS_ARL_NIVEL_{nivel_riesgo_arl}_PCT", fecha_referencia), TOPE_ARL_PCT
        )
        monto_arl = Rounding.money(ibc * arl_pct * dias_con_arl / Decimal("30"))

        monto_fsp = Decimal("0.00")
        if ibc >= smmlv * Decimal("4"):
            fsp_pct = _resolver_tramo_fsp(ibc, smmlv, fecha_referencia)
            monto_fsp = Rounding.money(ibc * fsp_pct * dias_trab / Decimal("30"))

        total = monto_pension + monto_salud + monto_arl + monto_fsp
        return CotizacionesResult(
            ibc_mensual=ibc,
            monto_pension=monto_pension,
            monto_salud=monto_salud,
            monto_arl=monto_arl,
            monto_fsp=monto_fsp,
            total=total,
            alertas=tuple(alertas),
        )


def _dias_por_anio(
    fecha_inicio: date | None, fecha_fin: date, dias_trabajados: int
) -> list[tuple[date, Decimal]]:
    """Reparte los días trabajados por año calendario: [(1 de enero del año, días)].

    Los días son los de `dias_trabajados` (calendario, sin +1): el rango [inicio, fin).
    Sin `fecha_inicio`, todos van al año de `fecha_fin`.
    """
    if fecha_inicio is None or fecha_inicio >= fecha_fin:
        return [(date(fecha_fin.year, 1, 1), Decimal(dias_trabajados))]
    tramos = []
    for anio in range(fecha_inicio.year, fecha_fin.year + 1):
        desde = max(fecha_inicio, date(anio, 1, 1))
        hasta = min(fecha_fin, date(anio + 1, 1, 1))
        if hasta > desde:
            tramos.append((date(anio, 1, 1), Decimal((hasta - desde).days)))
    return tramos


def _resolver_tramo_fsp(ibc: Decimal, smmlv: Decimal, fecha: date) -> Decimal:
    # Tramos del Fondo de Solidaridad Pensional, Ley 797/2003 art. 8, en
    # multiplos de SMMLV del IBC (el PDF solo describe "escala progresiva
    # desde 1% hasta 2%", sin tramos exactos -- ver spec del Sprint 16).
    tramos = [
        (Decimal("16"), "SS_FSP_TRAMO_1_PCT"),  # 4  - 16 SMMLV
        (Decimal("17"), "SS_FSP_TRAMO_2_PCT"),  # 16 - 17 SMMLV
        (Decimal("18"), "SS_FSP_TRAMO_3_PCT"),  # 17 - 18 SMMLV
        (Decimal("19"), "SS_FSP_TRAMO_4_PCT"),  # 18 - 19 SMMLV
        (Decimal("20"), "SS_FSP_TRAMO_5_PCT"),  # 19 - 20 SMMLV
    ]
    for limite_superior, clave in tramos:
        if ibc < smmlv * limite_superior:
            return get_parametro(clave, fecha)
    return get_parametro("SS_FSP_TRAMO_6_PCT", fecha)  # > 20 SMMLV
