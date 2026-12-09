"""Beneficio dejado de percibir como fruto civil (Sprint 100).

Regla del despacho (respuesta al "Sprint 97 (seguimiento)", ver
docs/despacho/Preguntas-Para-Abogado-Respondidas.md):

    "El fruto civil se calcula sobre el rendimiento financiero u operativo
    real del activo (ej. canon de arrendamiento de mercado), indexado mes a
    mes por IPC, deduciendo solo gastos ordinarios de conservacion
    (Art. 964 C.C.)."

y expresamente: NO usa la mecanica de cuota recurrente pensional
(IBL x tasa de reemplazo, ni la tasa 0,0048676 de las formulas actuariales
del Sprint 97). Por eso este modulo NO reutiliza `generar_cuotas_mensuales`,
`app/engine/labor/ibl.py` ni `lucro_cesante_actuarial.py`, y NO aplica el
"Incremento Anual" de la plantilla X6 (era parte de esa mecanica pensional).

Funcion AISLADA del area Civil -- sin cablear a ningun `AreaStrategy`, modelo
de datos ni UI todavia.

Convenciones (decisiones de implementacion, documentadas en
docs/arquitectura/specifications/08_motor_civil_fruto_civil.md):

1. Indexacion mes a mes: canon del mes m =
   `canon_mensual x IPC(m) / IPC(fecha_referencia)`, donde IPC(m) es el
   indice mensual DANE del mes m (equivale al interpolado al ultimo dia del
   mes) e IPC(fecha_referencia) es el interpolado por dias dentro del mes
   (`get_ipc_interpolado_mensual_for_date`, misma funcion que usa
   `CivilFamiliaStrategy._evento_indexacion` desde el Sprint 80). Es la razon
   pura de indices: si la fecha de referencia es POSTERIOR a un mes del
   periodo (p. ej. canon de mercado certificado hoy para una privacion
   pasada), el canon de ese mes queda por debajo del canon de referencia --
   se lleva el canon al nivel de precios de cada mes, no se aplica el piso de
   deflacion de `IPCIndexation.calculate` (que protege un capital en mora,
   caso distinto).
2. Fallback de serie: si alguna fecha (referencia o algun mes del periodo) es
   anterior a ene-2003 (primer mes de `_IPC_MENSUAL`), TODAS las fechas pasan
   a la interpolacion anual (`get_ipc_interpolado_for_date`) -- nunca se
   mezclan series de bases distintas (mismo criterio del Sprint 80).
3. Periodo de privacion: `fecha_inicial` y `fecha_final` ambas inclusive. El
   primer y el ultimo mes, si no estan completos, se prorratean por dias
   calendario: `dias_privados_en_el_mes / dias_del_mes_calendario`.
4. Gastos ordinarios de conservacion: (a) un gasto mensual fijo, prorrateado
   con la misma fraccion que el canon; y/o (b) gastos puntuales por fecha,
   descontados completos en el mes en que ocurren (deben caer dentro del
   periodo). Se descuentan por su valor nominal (la respuesta no pide
   indexarlos).
5. Redondeo: canon indexado del mes completo a centavos; canon del periodo,
   gasto mensual prorrateado y neto a centavos; los totales suman los valores
   redondeados de cada mes (lo que ve el usuario en el detalle cuadra con el
   total). El neto de un mes puede ser negativo si los gastos superan el
   canon: se muestra tal cual, sin pisos.

Sprint 131, bloque J (respuesta del despacho del 27/11/2026, Sprint 120 P5 y
Sprint 121 P2; arts. 964 a 966 C.C.):

6. `modo_buena_fe_frutos`: `BUENA_FE` restituye frutos desde la contestacion de
   la demanda (`fecha_buena_fe_hasta`, obligatoria; el dia de la contestacion
   es el primero con frutos); `MALA_FE` (valor por defecto, equivale al
   comportamiento anterior al bloque J) desde el inicio de la posesion, es
   decir, desde `fecha_inicial`. Los gastos ordinarios puntuales anteriores a
   la contestacion no se descuentan en buena fe (no hay frutos restituidos que
   los justifiquen) y quedan en `gastos_no_abonados`.
7. `descuento_equidad_sin_gastos`: si el poseedor no prueba los gastos
   ordinarios pero si la explotacion economica, descuento del 15 % del valor
   bruto de cada mes. No se combina con gastos probados.
8. Expensas necesarias (art. 965): siempre se abonan al poseedor, por el monto
   que fija el usuario (lo que valgan al restituir), sin indexar (supuesto
   propio: la respuesta solo indexa impuestos prediales y similares, que el
   usuario debe indicar ya al valor que corresponda).
9. Mejoras utiles (art. 966): solo en buena fe y solo las hechas antes de la
   contestacion; en mala fe no se pagan en dinero. El duenio elige entre el
   valor de las obras al restituir (`VALOR_OBRAS`, por defecto) y el mayor valor
   venal del bien (`MAYOR_VALOR_VENAL`).
10. `base_costas_frutos`: base de las costas, que se presentan separadas del
    capital de frutos: `TOTAL_FRUTOS` (por defecto), `DERECHO_DISPUTADO`
    (avaluo que fija la cuantia, art. 26 CGP) o `DERECHO_DISPUTADO_MAS_FRUTOS`.

Fuera de alcance (no confirmado por el despacho): intereses sobre los frutos y
frutos que el duenio "hubiera podido percibir". El motor sigue sin cablear.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import Enum

from app.core.exceptions import IPCMensualNoDisponibleError
from app.engine.indexation.historical_index import (
    get_ipc_interpolado_for_date,
    get_ipc_interpolado_mensual_for_date,
)
from app.engine.math.rounding import Rounding

SERIE_MENSUAL = "MENSUAL"
SERIE_ANUAL = "ANUAL"

DESCUENTO_EQUIDAD = Decimal("0.15")
CRITERIO_VALOR_OBRAS = "VALOR_OBRAS"
CRITERIO_MAYOR_VALOR_VENAL = "MAYOR_VALOR_VENAL"


class ModoBuenaFeFrutos(Enum):
    BUENA_FE = "BUENA_FE"  # frutos desde la contestacion de la demanda (art. 964)
    MALA_FE = "MALA_FE"  # frutos desde el inicio de la posesion


class BaseCostasFrutos(Enum):
    TOTAL_FRUTOS = "TOTAL_FRUTOS"
    DERECHO_DISPUTADO = "DERECHO_DISPUTADO"
    DERECHO_DISPUTADO_MAS_FRUTOS = "DERECHO_DISPUTADO_MAS_FRUTOS"


@dataclass(frozen=True)
class GastoConservacion:
    """Gasto ordinario de conservacion puntual (Art. 964 C.C.), descontado
    completo en el mes de `fecha`."""

    fecha: date
    monto: Decimal
    concepto: str = ""


@dataclass(frozen=True)
class ExpensaNecesaria:
    """Expensa necesaria (art. 965 C.C.): se abona al poseedor siempre."""

    fecha: date
    monto: Decimal
    concepto: str = ""


@dataclass(frozen=True)
class MejoraUtil:
    """Mejora util (art. 966 C.C.): `valor_obras` es lo que valen las obras al
    restituir; `mayor_valor_venal` el mayor valor del bien (criterio alterno)."""

    fecha: date
    valor_obras: Decimal
    mayor_valor_venal: Decimal | None = None
    concepto: str = ""


@dataclass(frozen=True)
class FrutoCivilMes:
    anio: int
    mes: int
    desde: date
    hasta: date
    dias: int
    dias_mes: int
    ipc_mes: Decimal
    canon_indexado_mes: Decimal
    canon_periodo: Decimal
    gastos_conservacion: Decimal
    fruto_neto: Decimal


@dataclass(frozen=True)
class ResultadoFrutoCivil:
    canon_mensual: Decimal
    fecha_referencia: date
    ipc_referencia: Decimal
    serie_ipc: str
    meses: list[FrutoCivilMes] = field(default_factory=list)
    total_canon: Decimal = Decimal("0.00")
    total_gastos_conservacion: Decimal = Decimal("0.00")
    total_fruto_civil: Decimal = Decimal("0.00")
    modo_buena_fe_frutos: ModoBuenaFeFrutos = ModoBuenaFeFrutos.MALA_FE
    fecha_inicio_frutos: date | None = None
    gastos_no_abonados: Decimal = Decimal("0.00")
    descuento_equidad_aplicado: bool = False
    total_expensas_necesarias: Decimal = Decimal("0.00")
    total_mejoras_utiles: Decimal = Decimal("0.00")
    criterio_mejoras: str = CRITERIO_VALOR_OBRAS
    # Frutos menos expensas y mejoras: positivo = el poseedor debe al duenio.
    saldo_neto_frutos: Decimal = Decimal("0.00")
    base_costas_frutos: BaseCostasFrutos = BaseCostasFrutos.TOTAL_FRUTOS
    base_costas: Decimal = Decimal("0.00")


def _tramos_mensuales(fecha_inicial: date, fecha_final: date) -> list[tuple[date, date, int]]:
    """Parte [fecha_inicial, fecha_final] (inclusive) en tramos por mes
    calendario: (desde, hasta, dias_del_mes)."""
    tramos = []
    anio, mes = fecha_inicial.year, fecha_inicial.month
    while (anio, mes) <= (fecha_final.year, fecha_final.month):
        dias_mes = calendar.monthrange(anio, mes)[1]
        desde = max(fecha_inicial, date(anio, mes, 1))
        hasta = min(fecha_final, date(anio, mes, dias_mes))
        tramos.append((desde, hasta, dias_mes))
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
    return tramos


def _indices_ipc(
    fecha_referencia: date, cierres_mes: list[date]
) -> tuple[Decimal, list[Decimal], str]:
    try:
        ipc_ref = get_ipc_interpolado_mensual_for_date(fecha_referencia)
        ipc_meses = [get_ipc_interpolado_mensual_for_date(f) for f in cierres_mes]
        return ipc_ref, ipc_meses, SERIE_MENSUAL
    except IPCMensualNoDisponibleError:
        ipc_ref = get_ipc_interpolado_for_date(fecha_referencia)
        ipc_meses = [get_ipc_interpolado_for_date(f) for f in cierres_mes]
        return ipc_ref, ipc_meses, SERIE_ANUAL


def _partir_linea(linea: str, minimo: int, maximo: int, ayuda: str) -> list[str]:
    partes = [parte.strip() for parte in linea.split(";")]
    if not minimo <= len(partes) <= maximo:
        raise ValueError(f"Línea no válida «{linea}»: use {ayuda}.")
    return partes


def _fecha_linea(texto: str, linea: str) -> date:
    try:
        return datetime.strptime(texto, "%d/%m/%Y").date()
    except ValueError as error:
        raise ValueError(f"Fecha no válida en «{linea}»: use dd/mm/aaaa.") from error


def _monto_linea(texto: str, linea: str) -> Decimal:
    try:
        monto = Decimal(texto)
    except InvalidOperation as error:
        raise ValueError(f"Monto no válido en «{linea}».") from error
    if not monto.is_finite() or monto < 0:
        raise ValueError(f"Monto no válido en «{linea}»: no puede ser negativo.")
    return monto


def parsear_expensas(texto: str | None) -> list[ExpensaNecesaria]:
    """Lee las expensas necesarias, una por línea: `dd/mm/aaaa; monto; concepto (opcional)`."""
    ayuda = "fecha dd/mm/aaaa; monto; concepto (opcional)"
    expensas = []
    for linea in (texto or "").splitlines():
        if not linea.strip():
            continue
        partes = _partir_linea(linea, 2, 3, ayuda)
        expensas.append(
            ExpensaNecesaria(
                fecha=_fecha_linea(partes[0], linea),
                monto=_monto_linea(partes[1], linea),
                concepto=partes[2] if len(partes) > 2 else "",
            )
        )
    return expensas


def parsear_mejoras(texto: str | None) -> list[MejoraUtil]:
    """Lee las mejoras útiles, una por línea:
    `dd/mm/aaaa; valor de las obras; mayor valor venal (opcional); concepto (opcional)`."""
    ayuda = (
        "fecha dd/mm/aaaa; valor de las obras; mayor valor venal (opcional); concepto (opcional)"
    )
    mejoras = []
    for linea in (texto or "").splitlines():
        if not linea.strip():
            continue
        partes = _partir_linea(linea, 2, 4, ayuda)
        venal = partes[2] if len(partes) > 2 and partes[2] else None
        mejoras.append(
            MejoraUtil(
                fecha=_fecha_linea(partes[0], linea),
                valor_obras=_monto_linea(partes[1], linea),
                mayor_valor_venal=_monto_linea(venal, linea) if venal else None,
                concepto=partes[3] if len(partes) > 3 else "",
            )
        )
    return mejoras


def calcular_fruto_civil(
    canon_mensual: Decimal,
    fecha_referencia: date,
    fecha_inicial: date,
    fecha_final: date,
    gasto_conservacion_mensual: Decimal = Decimal("0"),
    gastos_conservacion: list[GastoConservacion] | None = None,
    modo_buena_fe_frutos: ModoBuenaFeFrutos = ModoBuenaFeFrutos.MALA_FE,
    fecha_buena_fe_hasta: date | None = None,
    descuento_equidad_sin_gastos: bool = False,
    expensas_necesarias: list[ExpensaNecesaria] | None = None,
    mejoras_utiles: list[MejoraUtil] | None = None,
    criterio_mejoras: str = CRITERIO_VALOR_OBRAS,
    base_costas_frutos: BaseCostasFrutos = BaseCostasFrutos.TOTAL_FRUTOS,
    avaluo_derecho: Decimal | None = None,
) -> ResultadoFrutoCivil:
    """Liquida mes a mes el fruto civil dejado de percibir durante la
    privacion [fecha_inicial, fecha_final] (ambas inclusive).

    `canon_mensual` es el rendimiento real mensual del activo (p. ej. canon
    de arrendamiento de mercado) expresado a precios de `fecha_referencia`.
    Ver el docstring del modulo para las convenciones de indexacion,
    prorrateo, gastos y redondeo."""
    canon_mensual = Decimal(str(canon_mensual))
    gasto_conservacion_mensual = Decimal(str(gasto_conservacion_mensual))
    gastos_conservacion = list(gastos_conservacion or [])
    expensas_necesarias = list(expensas_necesarias or [])
    mejoras_utiles = list(mejoras_utiles or [])

    es_buena_fe = modo_buena_fe_frutos is ModoBuenaFeFrutos.BUENA_FE
    if es_buena_fe and fecha_buena_fe_hasta is None:
        raise ValueError(
            "En buena fe los frutos se restituyen desde la contestacion de la demanda: "
            "indique fecha_buena_fe_hasta."
        )
    if criterio_mejoras not in (CRITERIO_VALOR_OBRAS, CRITERIO_MAYOR_VALOR_VENAL):
        raise ValueError("Criterio de mejoras desconocido.")
    if base_costas_frutos is not BaseCostasFrutos.TOTAL_FRUTOS and avaluo_derecho is None:
        raise ValueError("Esta base de costas exige el avaluo del derecho disputado.")
    if avaluo_derecho is not None and Decimal(str(avaluo_derecho)) < 0:
        raise ValueError("El avaluo del derecho no puede ser negativo.")
    if descuento_equidad_sin_gastos and (gasto_conservacion_mensual > 0 or gastos_conservacion):
        raise ValueError(
            "El descuento de equidad del 15 % solo aplica cuando no se prueban gastos ordinarios."
        )
    for expensa in expensas_necesarias:
        if Decimal(str(expensa.monto)) < 0:
            raise ValueError("Una expensa necesaria no puede ser negativa.")
    for mejora in mejoras_utiles:
        if Decimal(str(mejora.valor_obras)) < 0 or Decimal(str(mejora.mayor_valor_venal or 0)) < 0:
            raise ValueError("Una mejora util no puede ser negativa.")

    if canon_mensual < 0:
        raise ValueError("El canon mensual del activo no puede ser negativo.")
    if fecha_final < fecha_inicial:
        raise ValueError("La fecha final de la privacion no puede ser anterior a la inicial.")
    if gasto_conservacion_mensual < 0:
        raise ValueError("El gasto mensual de conservacion no puede ser negativo.")
    for gasto in gastos_conservacion:
        if Decimal(str(gasto.monto)) < 0:
            raise ValueError("Un gasto de conservacion no puede ser negativo.")
        if not fecha_inicial <= gasto.fecha <= fecha_final:
            raise ValueError(
                f"El gasto de conservacion del {gasto.fecha.isoformat()} esta fuera del "
                "periodo de privacion."
            )

    # Art. 964: buena fe -> frutos desde la contestacion; mala fe -> desde la posesion.
    fecha_inicio_frutos = (
        max(fecha_inicial, fecha_buena_fe_hasta) if es_buena_fe else fecha_inicial
    )
    tramos = (
        _tramos_mensuales(fecha_inicio_frutos, fecha_final)
        if fecha_inicio_frutos <= fecha_final
        else []
    )
    cierres_mes = [date(desde.year, desde.month, dias_mes) for desde, _, dias_mes in tramos]
    ipc_ref, ipc_meses, serie = _indices_ipc(fecha_referencia, cierres_mes)

    meses: list[FrutoCivilMes] = []
    for (desde, hasta, dias_mes), ipc_mes in zip(tramos, ipc_meses, strict=True):
        dias = (hasta - desde).days + 1
        fraccion = Decimal(dias) / Decimal(dias_mes)

        canon_indexado_mes = Rounding.money(canon_mensual * ipc_mes / ipc_ref)
        # Mes completo -> fraccion 1 -> el canon del periodo es el del mes entero.
        canon_periodo = Rounding.money(canon_indexado_mes * fraccion)
        gasto_mensual = Rounding.money(gasto_conservacion_mensual * fraccion)
        gastos_puntuales = sum(
            (
                Decimal(str(g.monto))
                for g in gastos_conservacion
                if (g.fecha.year, g.fecha.month) == (desde.year, desde.month)
                and g.fecha >= fecha_inicio_frutos
            ),
            Decimal("0"),
        )
        gastos_mes = Rounding.money(gasto_mensual + gastos_puntuales)
        if descuento_equidad_sin_gastos:
            gastos_mes = Rounding.money(canon_periodo * DESCUENTO_EQUIDAD)

        meses.append(
            FrutoCivilMes(
                anio=desde.year,
                mes=desde.month,
                desde=desde,
                hasta=hasta,
                dias=dias,
                dias_mes=dias_mes,
                ipc_mes=ipc_mes,
                canon_indexado_mes=canon_indexado_mes,
                canon_periodo=canon_periodo,
                gastos_conservacion=gastos_mes,
                fruto_neto=canon_periodo - gastos_mes,
            )
        )

    total_canon = sum((m.canon_periodo for m in meses), Decimal("0.00"))
    total_gastos = sum((m.gastos_conservacion for m in meses), Decimal("0.00"))
    total_frutos = total_canon - total_gastos
    gastos_no_abonados = Rounding.money(
        sum(
            (Decimal(str(g.monto)) for g in gastos_conservacion if g.fecha < fecha_inicio_frutos),
            Decimal("0"),
        )
    )

    total_expensas = Rounding.money(
        sum((Decimal(str(e.monto)) for e in expensas_necesarias), Decimal("0"))
    )
    total_mejoras = Decimal("0.00")
    if es_buena_fe:  # art. 966: solo las hechas antes de contestar la demanda
        for mejora in mejoras_utiles:
            if mejora.fecha < fecha_buena_fe_hasta:
                valor = (
                    mejora.mayor_valor_venal
                    if criterio_mejoras == CRITERIO_MAYOR_VALOR_VENAL
                    and mejora.mayor_valor_venal is not None
                    else mejora.valor_obras
                )
                total_mejoras += Rounding.money(Decimal(str(valor)))

    avaluo = Rounding.money(Decimal(str(avaluo_derecho or 0)))
    if base_costas_frutos is BaseCostasFrutos.TOTAL_FRUTOS:
        base_costas = total_frutos
    elif base_costas_frutos is BaseCostasFrutos.DERECHO_DISPUTADO:
        base_costas = avaluo
    else:
        base_costas = avaluo + total_frutos

    return ResultadoFrutoCivil(
        canon_mensual=canon_mensual,
        fecha_referencia=fecha_referencia,
        ipc_referencia=ipc_ref,
        serie_ipc=serie,
        meses=meses,
        total_canon=total_canon,
        total_gastos_conservacion=total_gastos,
        total_fruto_civil=total_frutos,
        modo_buena_fe_frutos=modo_buena_fe_frutos,
        fecha_inicio_frutos=fecha_inicio_frutos,
        gastos_no_abonados=gastos_no_abonados,
        descuento_equidad_aplicado=descuento_equidad_sin_gastos,
        total_expensas_necesarias=total_expensas,
        total_mejoras_utiles=total_mejoras,
        criterio_mejoras=criterio_mejoras,
        saldo_neto_frutos=total_frutos - total_expensas - total_mejoras,
        base_costas_frutos=base_costas_frutos,
        base_costas=base_costas,
    )
