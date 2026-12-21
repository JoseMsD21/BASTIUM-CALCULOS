"""Piezas comunes de las estrategias por área: constantes, auxiliares y la clase base.

Parte de `app/services/area_strategy/` (antes un solo archivo; partido por área el 2026-12-08)."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from app.domain.obligation.payment import Payment
from app.engine.costs.agencias_en_derecho import (
    Instancia,
    TipoProceso,
    calcular_agencias_en_derecho,
    validar_costas_pct_manual,
)
from app.engine.indexation.historical_index import (
    get_ipc_interpolado_for_date,
)
from app.engine.indexation.ipc import IPCIndexation
from app.engine.indexation.suma_unica_con_abonos import CausacionTramoATramo
from app.engine.interest.provider import MemoryRateProvider
from app.engine.interest.rate_conversion import EffectiveRateConverter
from app.engine.liquidation.allocation import AllocationEngine
from app.engine.liquidation.models import LiquidationItem, PendingDebt, RunningBalance
from app.engine.liquidation.politica import PagoAnticipadoModo
from app.engine.liquidation.result import LiquidationResult
from app.engine.temporal.schedulers.base import Event
from app.services.motor_universal import UniversalLiquidationService
from app.services.parametro_service import get_parametro

# Sprint 93: categoria de Laboral que reabre, SOLO para ella, la exclusion de
# TipoObligacion.RECURRENTE que el Sprint 75 dejo explicita para toda el area
# -- ver LaboralStrategy._validar_obligacion_laboral/
# _liquidar_salarios_dejados_de_percibir mas abajo y el modulo
# app/services/salarios_dejados_de_percibir.py. Constante en vez de repetir el
# string literal en los 2 puntos donde se usa (mismo criterio que
# app.core.constants.CATEGORIAS_LABORAL, que trae el mismo codigo para el
# combo de la UI).
CATEGORIA_SALARIOS_DEJADOS_DE_PERCIBIR = "SALARIOS_DEJADOS_DE_PERCIBIR"

# Sprint 100 (wiring): categoria de Civil/Familia "Fruto civil" (beneficio
# dejado de percibir, Art. 964 C.C.) -- se liquida mes a mes con
# app/engine/civil/fruto_civil.py en vez de como un capital plano, y sin
# intereses. Ver CivilFamiliaStrategy._eventos_fruto_civil.
CATEGORIA_FRUTO_CIVIL = "FRUTO_CIVIL"
CATEGORIA_INDEMNIZACION_PERJUICIOS = "INDEMNIZACION_PERJUICIOS"


def _evento_costas_procesales(obligacion, pretensiones_reconocidas: Decimal) -> Event | None:
    """Costas procesales (agencias en derecho) para cualquier area de litigio
    judicial. costas_pct_manual (Sprint 4) tiene siempre prioridad sobre el
    calculo automatico del Acuerdo PSAA16-10554 (Sprint 18) -- si el auto
    judicial real ya fijo un porcentaje, ese manda, pero desde la correccion
    del Sprint 18 (2026-08-01) ese porcentaje manual se valida contra el rango
    permitido por cuantia (respuesta del despacho) y se RECHAZA (no se trunca)
    si esta fuera de rango -- ver validar_costas_pct_manual. En la rama
    automatica se propaga obligacion.fecha_providencia_costas (campo aditivo,
    Sprint 18 ultraactividad CPC->CGP): si esta definida y es anterior al
    1/1/2016, calcular_agencias_en_derecho lanza TarifaPreCGPNoDisponibleError
    en vez de aplicar la tabla granular del CGP; si es None (no capturada, el
    caso normal hoy) el comportamiento es identico al de antes de este sprint.
    Retorna None si la obligacion no tiene ninguno de los dos mecanismos
    activado (comportamiento identico al de antes de este sprint)."""
    if obligacion.costas_pct_manual is not None:
        validar_costas_pct_manual(
            obligacion.costas_pct_manual,
            pretensiones_reconocidas,
            obligacion.fecha_origen,
        )
        costas_monto = pretensiones_reconocidas * obligacion.costas_pct_manual / Decimal("100")
    elif obligacion.costas_tipo_proceso is not None and obligacion.costas_instancia is not None:
        costas_monto = calcular_agencias_en_derecho(
            tipo_proceso=TipoProceso(obligacion.costas_tipo_proceso),
            instancia=Instancia(obligacion.costas_instancia),
            pretensiones_reconocidas=pretensiones_reconocidas,
            fecha_radicacion=obligacion.fecha_origen,
            fecha_providencia_costas=obligacion.fecha_providencia_costas,
        )
    else:
        return None

    return Event(
        date=obligacion.fecha_origen,
        payload={"amount": costas_monto, "label": f"Costas procesales - {obligacion.concepto}"},
        event_type="COSTAS_PROCESALES",
    )


def _estrategia_imputacion_por_obligacion(obligacion):
    """Capital-primero para toda cuota-hija generada por recurrencia
    (obligacion_padre_id no nulo, Sprint 75); orden legal general
    (indexacion->interes->capital) para el resto -- ver decision 2 de
    docs/historico/superpowers/specs/2026-08-14-sprint75-cuotas-recurrentes-cascada-design.md."""
    if obligacion.obligacion_padre_id is not None:
        return AllocationEngine.allocate_capital_primero
    return AllocationEngine.allocate


def _liquidar_por_obligacion(
    obligaciones: list,
    abonos: list,
    fecha_corte: date,
    eventos_fn: Callable[[object], list[Event]],
    rate_provider_fn: Callable[[object, date], MemoryRateProvider],
    usar_suma_unica_fn: Callable[[object], bool] = lambda obligacion: False,
    monto_abono_fn: Callable[[object, object], Decimal] = lambda obligacion, abono: abono.monto,
    estrategia_imputacion_fn: Callable[[object], Callable] = _estrategia_imputacion_por_obligacion,
    causacion_tramo_fn: Callable[[object], CausacionTramoATramo | None] = lambda obligacion: None,
) -> LiquidationResult:
    """Corre un LiquidationCore independiente por obligacion -- cada una con su propia
    tasa (via rate_provider_fn) y solo sus propios abonos (Abono.obligacion_id) -- y
    fusiona los historiales en una sola linea de tiempo consolidada para el reporte del
    expediente. Ver docs/historico/superpowers/specs/2026-07-31-sprint21-multiples-tasas-design.md
    (Sprint 21): LiquidationCore mantiene un solo PendingDebt agregado por instancia, asi
    que la unica forma de que dos obligaciones acumulen interes a tasas distintas
    simultaneamente es correrlas en instancias separadas.

    usar_suma_unica_fn (Sprint 20, adaptado al Sprint 21): resuelve, por obligacion, si
    esa liquidacion individual debe usar el algoritmo "Suma Única" (interes sobre capital
    ya indexado). Default `False` para toda area que no lo soporte -- solo
    CivilFamiliaStrategy pasa una funcion real. Como cada obligacion ya corre en su propio
    LiquidationCore aislado, el criterio no necesita ser consistente entre obligaciones del
    mismo expediente.

    monto_abono_fn (Sprint 12, correccion 2026-08-01): resuelve el monto de cada abono
    antes de aplicarlo -- identidad por defecto (mismo comportamiento de siempre). Solo
    ComercialStrategy pasa una funcion real, para convertir a pesos con la TRM dinamica
    de la fecha de CADA abono (ver ComercialStrategy._monto_abono_en_pesos).

    causacion_tramo_fn (Sprint 104): configuracion de causacion tramo a tramo
    (Suma Unica con abonos, algoritmo del despacho) por obligacion, o None para el
    comportamiento de siempre -- solo CivilFamiliaStrategy pasa una funcion real."""
    ids_obligaciones = {obligacion.id for obligacion in obligaciones}
    for abono in abonos:
        if abono.obligacion_id not in ids_obligaciones:
            raise ValueError(
                f"El abono '{abono.referencia or abono.id}' (obligacion_id={abono.obligacion_id}) "
                f"no corresponde a ninguna obligacion de este expediente."
            )

    resultados = []
    for obligacion in obligaciones:
        abonos_obligacion = [abono for abono in abonos if abono.obligacion_id == obligacion.id]
        pagos = [
            Payment(
                date=abono.fecha,
                amount=monto_abono_fn(obligacion, abono),
                reference=abono.referencia or "",
            )
            for abono in abonos_obligacion
        ]
        service = UniversalLiquidationService()
        resultados.append(
            service.liquidar(
                eventos_causacion=eventos_fn(obligacion),
                pagos=pagos,
                fecha_corte=fecha_corte,
                rate_provider=rate_provider_fn(obligacion, fecha_corte),
                usar_suma_unica=usar_suma_unica_fn(obligacion),
                estrategia_imputacion=estrategia_imputacion_fn(obligacion),
                causacion_tramo_a_tramo=causacion_tramo_fn(obligacion),
                pago_anticipado_modo=PagoAnticipadoModo(
                    getattr(obligacion, "pago_anticipado_modo", None)
                    or PagoAnticipadoModo.IMPUTAR.value
                ),
                mutuo_con_intereses_pactados=bool(
                    getattr(obligacion, "mutuo_con_intereses_pactados", False)
                ),
            )
        )

    return _fusionar_resultados(resultados, fecha_corte)


def _fusionar_resultados(
    resultados: list[LiquidationResult], fecha_corte: date
) -> LiquidationResult:
    """Intercala los items de N LiquidationResult (uno por obligacion) en una sola linea
    de tiempo cronologica, recalculando el saldo consolidado del expediente en cada fila.
    Colapsa a la identidad cuando hay una sola obligacion (garantiza que los expedientes
    de una sola obligacion no cambien de resultado)."""
    if len(resultados) == 1:
        return resultados[0]

    filas_regulares = []
    for indice_obligacion, resultado in enumerate(resultados):
        for posicion, item in enumerate(resultado.items):
            if item.balance.event_type == "LIQUIDATION_CUTOFF":
                continue
            filas_regulares.append((item.date, indice_obligacion, posicion, item))
    # Empate de fecha -> orden de la obligacion en la lista recibida, luego orden de
    # emision original dentro de esa obligacion (determinista, sort() es estable).
    filas_regulares.sort(key=lambda fila: (fila[0], fila[1], fila[2]))

    saldo_cero = PendingDebt(Decimal("0.00"), Decimal("0.00"), Decimal("0.00"))
    ultimo_estado = {indice: saldo_cero for indice in range(len(resultados))}
    items_fusionados: list[LiquidationItem] = []
    for _fecha, indice_obligacion, _posicion, item in filas_regulares:
        ultimo_estado[indice_obligacion] = item.balance.debt
        saldo_consolidado = PendingDebt(
            principal=sum(
                (estado.principal for estado in ultimo_estado.values()), Decimal("0.00")
            ),
            interest=sum((estado.interest for estado in ultimo_estado.values()), Decimal("0.00")),
            indexation=sum(
                (estado.indexation for estado in ultimo_estado.values()), Decimal("0.00")
            ),
            costas=sum((estado.costas for estado in ultimo_estado.values()), Decimal("0.00")),
        )
        items_fusionados.append(
            replace(
                item,
                capital_base=saldo_consolidado.principal,
                balance=RunningBalance(
                    date=item.date, debt=saldo_consolidado, event_type=item.balance.event_type
                ),
            )
        )

    # Misma condicion que usa LiquidationCore.process() para agregar su propia fila de
    # cierre (last_event_date < cutoff_date): si al menos una obligacion la disparo, se
    # sintetiza una sola fila de cierre consolidada en vez de N filas individuales.
    hubo_cierre = any(
        any(item.balance.event_type == "LIQUIDATION_CUTOFF" for item in resultado.items)
        for resultado in resultados
    )
    if hubo_cierre:
        saldo_final = PendingDebt(
            principal=sum((r.final_balance().principal for r in resultados), Decimal("0.00")),
            interest=sum((r.final_balance().interest for r in resultados), Decimal("0.00")),
            indexation=sum((r.final_balance().indexation for r in resultados), Decimal("0.00")),
            costas=sum((r.final_balance().costas for r in resultados), Decimal("0.00")),
        )
        # Cada obligacion aislada ya causo su propio interes de cierre (el que corre
        # entre su ultimo evento y fecha_corte, ver LiquidationCore.process()) en su
        # propio LiquidationItem de tipo LIQUIDATION_CUTOFF -- pero ese item se
        # descarta arriba (filas_regulares excluye LIQUIDATION_CUTOFF) para no
        # mostrar N filas de cierre. Sin sumar ese interes aqui, el total que ve el
        # abogado en "Interes acumulado"/"Intereses Generados"
        # (LiquidationResult.total_interest_accrued(), que solo suma la columna
        # interest_amount fila por fila) queda por debajo del interes real de la
        # liquidacion en cualquier expediente con 2+ obligaciones, aunque el saldo
        # final (basado en balance.debt, no en esta columna) siempre fue correcto.
        interes_cierre_consolidado = sum(
            (
                item.interest_amount
                for resultado in resultados
                for item in resultado.items
                if item.balance.event_type == "LIQUIDATION_CUTOFF"
            ),
            Decimal("0.00"),
        )
        # Sprint 104: con causacion tramo a tramo el cierre tambien reindexa el
        # ultimo tramo (siempre 0,00 en cualquier otra obligacion).
        indexacion_cierre_consolidada = sum(
            (
                item.indexation_amount
                for resultado in resultados
                for item in resultado.items
                if item.balance.event_type == "LIQUIDATION_CUTOFF"
            ),
            Decimal("0.00"),
        )
        items_fusionados.append(
            LiquidationItem(
                date=fecha_corte,
                concept="Corte final de liquidación",
                capital_base=saldo_final.principal,
                interest_rate=Decimal("0.00"),
                interest_amount=interes_cierre_consolidado,
                indexation_amount=indexacion_cierre_consolidada,
                payment_amount=Decimal("0.00"),
                balance=RunningBalance(
                    date=fecha_corte, debt=saldo_final, event_type="LIQUIDATION_CUTOFF"
                ),
                rate_source="Varias tasas — ver detalle por fila arriba",
            )
        )

    return LiquidationResult(items_fusionados)


class AreaStrategy(ABC):
    """Contrato comun para el calculo de liquidacion por area del derecho."""

    soporta_indexacion_ipc: bool = True

    @abstractmethod
    def liquidar(self, obligaciones: list, abonos: list, fecha_corte: date) -> LiquidationResult:
        raise NotImplementedError

    @staticmethod
    def _rate_provider_tasa_plana(
        fecha_inicio: date,
        fecha_corte: date,
        tasa_efectiva_anual: Decimal,
        source: str = "N/A",
        lineal_simple: bool = False,
    ) -> MemoryRateProvider:
        """Un solo tramo de tasa diaria plana desde `fecha_inicio` hasta `fecha_corte` --
        patron compartido por Sancionatorio, Honorarios y Civil/Familia (Sprint 22,
        deduplicacion de `_construir_rate_provider_obligacion`).

        `lineal_simple` (Sprint 76): False (default) convierte la tasa como efectiva
        anual compuesta (`EffectiveRateConverter.annual_to_daily`); True usa la
        formula lineal simple `tasa_anual / 365` (`annual_simple_to_daily`) que el
        despacho exige (16/11/2026) para el interes civil del Art. 1617/2232 C.C. y
        las tasas pactadas sin capitalizacion en obligaciones de dinero puro. Cada
        llamador decide explicitamente -- ver el mapeo en el docstring de
        `EffectiveRateConverter`."""
        if lineal_simple:
            tasa_diaria = EffectiveRateConverter.annual_simple_to_daily(tasa_efectiva_anual)
        else:
            tasa_diaria = EffectiveRateConverter.annual_to_daily(tasa_efectiva_anual)
        provider = MemoryRateProvider()
        provider.add_rate_period(
            start=fecha_inicio - timedelta(days=1),
            end=fecha_corte,
            rate=tasa_diaria,
            source=source,
        )
        return provider

    @staticmethod
    def _evento_indexacion_ipc(
        fecha_causacion: date, capital: Decimal, concepto: str, fecha_corte: date
    ) -> Event:
        """Evento de indexacion IPC generico (Sprint 8, promovido a la clase base en
        el Sprint 43 para que Honorarios/Sancionatorio/Laboral/Comercial lo reutilicen
        tal cual en vez de reimplementar la misma formula -- interpolacion ANUAL,
        siempre. CivilFamiliaStrategy._evento_indexacion fue un alias de este metodo
        desde el Sprint 43 hasta el Sprint 80: desde el Sprint 80 tiene su propia
        implementacion (indice IPC MENSUAL real dentro de rango, con fallback
        documentado a esta misma interpolacion anual fuera de rango) -- ya NO es un
        alias, ver el docstring de CivilFamiliaStrategy._evento_indexacion para el
        detalle. `IPCIndexation.calculate` ya redondea y ya devuelve 0 si hay
        deflacion o si el capital es 0/negativo -- ver docstring de esa funcion."""
        monto = IPCIndexation.calculate(
            capital=capital,
            initial_index=get_ipc_interpolado_for_date(fecha_causacion),
            final_index=get_ipc_interpolado_for_date(fecha_corte),
        )
        return Event(
            date=fecha_causacion,
            payload={"amount": monto, "label": f"Indexación IPC — {concepto}"},
            event_type="INDEXATION",
        )

    @staticmethod
    def _tasa_civil_anual_pct(fecha: date) -> Decimal:
        """Tasa de interes civil legal anual (Art. 1617 C.C.), en forma porcentual
        (ej. Decimal("6.00")) lista para `_rate_provider_tasa_plana(...,
        lineal_simple=True)` (Sprint 76: el 6 % civil se convierte con la formula
        lineal simple `tasa / 365`, `EffectiveRateConverter.annual_simple_to_daily`).
        Consulta la clave versionada CIVIL_ANNUAL_RATE via `get_parametro` (fuente
        unica, `app/engine/interest/legal_rates.py`) en vez de hardcodear un 6% nuevo
        -- esa clave guarda la tasa en forma fraccion (0.06), de ahi el x100.
        Sprint 43: reutilizada por HonorariosStrategy (segundo termino de su formula)
        y por ComercialStrategy en el modo (b) de la regla XOR (capital indexado +
        interes civil puro, solo con pacto expreso)."""
        return get_parametro("CIVIL_ANNUAL_RATE", fecha) * Decimal("100")

    @staticmethod
    def _agregar_alerta(resultado: LiquidationResult, mensaje: str) -> LiquidationResult:
        """Adjunta un mensaje de advertencia NO bloqueante a `resultado` (Sprint 43) --
        ver docstring de `LiquidationResult.alertas`. La vista los muestra con
        `mostrar_toast(tipo="warning")` (mismo mecanismo del Sprint 36), reutilizado
        aqui en vez de inventar un segundo canal de alertas."""
        return replace(resultado, alertas=[*resultado.alertas, mensaje])
