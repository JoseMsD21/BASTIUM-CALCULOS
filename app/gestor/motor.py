"""ÚNICA puerta del gestor al cálculo (ADR-008, ADR-009).

Todo cálculo de dinero usa el motor determinista `app.engine` (el mismo del escritorio):
`LiquidationCore` con política `EXACTA_POR_PERIODO` (redondeo una vez por tramo, Sprint 131-B),
imputación costas → intereses → capital (Sprint 79 y Sprint 131 P1) y `Rounding`/`IPCIndexation`
para los reajustes. Este módulo solo traduce datos del caso a eventos del motor y devuelve
tablas listas para documentos, con su huella de verificación.

Alcance del gestor hoy:
- Interés legal civil (Código Civil, art. 1617: 6 % anual) sobre partidas y cuotas, con abonos.
- Cuotas de alimentos con reajuste anual por SMMLV o IPC (mismas fórmulas del escritorio).
- Plazos (calendario judicial propio, `app.gestor.nucleo.calendario`).
Las liquidaciones con tasa de usura, laborales, pensionales y tributarias siguen en el motor
de escritorio hasta unificar los parámetros legales (tarea D2-1): aquí se bloquean con un
mensaje claro en vez de calcular con datos incompletos.
"""

from __future__ import annotations

import calendar as _cal
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Protocol

from app._version import __version__ as VERSION_MOTOR
from app.engine.indexation.ipc import IPCIndexation
from app.engine.interest.provider import MemoryRateProvider
from app.engine.interest.rate import Rate
from app.engine.liquidation.allocation import AllocationEngine
from app.engine.liquidation.engine import LiquidationCore
from app.engine.liquidation.politica import PoliticaCausacion
from app.engine.math.rounding import Rounding
from app.engine.temporal.schedulers.base import Event
from app.gestor import __version__ as VERSION_GESTOR
from app.gestor.nucleo.dinero import a_decimal
from app.gestor.nucleo.errores import DatoInvalido, ReglaIncumplida
from app.gestor.nucleo.huella import huella_contenido

TASA_LEGAL_CIVIL = Decimal("6")
NORMA_INTERES_CIVIL = "Código Civil, art. 1617"
POLITICA = PoliticaCausacion.EXACTA_POR_PERIODO


@dataclass(frozen=True)
class Partida:
    """Suma que se debe desde `fecha` (exigibilidad). `costas` nunca genera interés."""

    fecha: date
    monto: Decimal
    concepto: str
    costas: bool = False


@dataclass(frozen=True)
class Abono:
    fecha: date
    monto: Decimal
    referencia: str = "abono"


@dataclass(frozen=True)
class FilaLiquidacion:
    fecha: date
    concepto: str
    capital_base: Decimal
    tasa_anual_pct: Decimal
    interes_periodo: Decimal
    abono: Decimal
    saldo_capital: Decimal
    saldo_intereses: Decimal
    saldo_costas: Decimal
    saldo_total: Decimal


@dataclass(frozen=True)
class ResultadoLiquidacion:
    filas: tuple[FilaLiquidacion, ...]
    total_capital: Decimal
    total_intereses: Decimal
    total_abonos: Decimal
    saldo_capital: Decimal
    saldo_intereses: Decimal
    saldo_costas: Decimal
    saldo_total: Decimal
    saldo_a_favor: Decimal
    fecha_corte: date
    parametros: dict[str, str]
    alertas: tuple[str, ...]
    huella: str
    version_motor: str


class ProveedorParametros(Protocol):
    """Series legales (salario mínimo, IPC). Cada valor debe tener fuente oficial."""

    fuente: str

    def smmlv(self, anio: int) -> Decimal: ...

    def ipc_diciembre(self, anio: int) -> Decimal: ...


@dataclass
class ParametrosManuales:
    """Valores digitados por el abogado con su fuente (p. ej. «Decreto 1470 de 2025»)."""

    smmlv_por_anio: dict[int, Decimal] = field(default_factory=dict)
    ipc_por_anio: dict[int, Decimal] = field(default_factory=dict)
    fuente: str = "Valores digitados por el despacho"

    def smmlv(self, anio: int) -> Decimal:
        if anio not in self.smmlv_por_anio:
            raise DatoInvalido(f"Falta el salario mínimo de {anio} para reajustar la cuota.")
        return a_decimal(self.smmlv_por_anio[anio])

    def ipc_diciembre(self, anio: int) -> Decimal:
        if anio not in self.ipc_por_anio:
            raise DatoInvalido(f"Falta el IPC de diciembre de {anio} para reajustar la cuota.")
        return a_decimal(self.ipc_por_anio[anio])


class ParametrosEscritorio:
    """Lee las series verificadas de la base del motor de escritorio (si está instalado)."""

    fuente = "Parámetros legales del motor de escritorio (tabla versionada, ADR-004)"

    def smmlv(self, anio: int) -> Decimal:
        from app.engine.indexation.historical_index import get_smlmv_for_year

        return get_smlmv_for_year(anio)

    def ipc_diciembre(self, anio: int) -> Decimal:
        from app.engine.indexation.historical_index import get_ipc_for_date

        return get_ipc_for_date(date(anio, 12, 31))


def _fecha_dia(anio: int, mes: int, dia: int) -> date:
    return date(anio, mes, min(dia, _cal.monthrange(anio, mes)[1]))


def reajustar_cuota(
    cuota: Decimal, anio: int, tipo: str, parametros: ProveedorParametros
) -> Decimal:
    """Cuota reajustada al 1 de enero de `anio` (fórmula del escritorio, Sprint 41)."""
    if tipo == "SMMLV":
        actual, anterior = parametros.smmlv(anio), parametros.smmlv(anio - 1)
        pct = (actual - anterior) / anterior * Decimal("100")
        return Rounding.money(cuota + cuota * pct / Decimal("100"))
    if tipo == "IPC":
        delta = IPCIndexation.calculate(
            capital=cuota,
            initial_index=parametros.ipc_diciembre(anio - 1),
            final_index=parametros.ipc_diciembre(anio),
        )
        return cuota + delta
    raise DatoInvalido(f"Tipo de reajuste no admitido: {tipo}")


class MotorCalculos:
    """Fachada de cálculo. Sin estado; cada llamada es reproducible con su huella."""

    def cuotas_alimentos(
        self,
        cuota_inicial: Decimal,
        fecha_titulo: date,
        primera_cuota_adeudada: date,
        dia_pago: int,
        hasta: date,
        tipo_reajuste: str = "Ninguno",
        parametros: ProveedorParametros | None = None,
        fin_vigencia: date | None = None,
    ) -> tuple[list[Partida], list[str]]:
        """Cuotas mensuales exigibles entre la primera adeudada y `hasta` (inclusive).

        La cuota se reajusta cada 1 de enero posterior al año del título. `fin_vigencia`
        (p. ej. mayoría de edad sin estudios) corta la serie y se informa.
        """
        cuota_inicial = a_decimal(cuota_inicial)
        if cuota_inicial <= 0:
            raise DatoInvalido("La cuota debe ser mayor que cero.")
        if not 1 <= dia_pago <= 31:
            raise DatoInvalido("El día de pago debe estar entre 1 y 31.")
        tipo = tipo_reajuste.upper() if tipo_reajuste else "NINGUNO"
        if tipo not in ("SMMLV", "IPC", "NINGUNO"):
            raise DatoInvalido(f"Tipo de reajuste no admitido: {tipo_reajuste}")
        if tipo != "NINGUNO" and parametros is None:
            raise ReglaIncumplida(
                "Para reajustar la cuota se necesitan las series oficiales de salario mínimo "
                "o IPC. Cárguelas en Parámetros o use el motor de escritorio."
            )
        alertas: list[str] = []
        limite = min(hasta, fin_vigencia) if fin_vigencia else hasta
        if fin_vigencia and fin_vigencia < hasta:
            alertas.append(
                f"La obligación termina el {fin_vigencia.isoformat()} (fin de vigencia): "
                "no se causan cuotas posteriores."
            )
        valor_por_anio: dict[int, Decimal] = {fecha_titulo.year: cuota_inicial}

        def valor(anio: int) -> Decimal:
            if anio < fecha_titulo.year:
                raise DatoInvalido("Hay cuotas anteriores a la fecha del título.")
            if anio not in valor_por_anio:
                previo = valor(anio - 1)
                valor_por_anio[anio] = (
                    previo
                    if tipo == "NINGUNO"
                    else reajustar_cuota(previo, anio, tipo, parametros)  # type: ignore[arg-type]
                )
            return valor_por_anio[anio]

        partidas: list[Partida] = []
        anio, mes = primera_cuota_adeudada.year, primera_cuota_adeudada.month
        while True:
            vence = _fecha_dia(anio, mes, dia_pago)
            if vence > limite:
                break
            # La cuota del mes de la primera adeudada se incluye aunque su día de pago sea
            # anterior al día digitado: es la cuota de ese mes la que no se pagó.
            partidas.append(Partida(vence, valor(anio), f"Cuota de alimentos {mes:02d}/{anio}"))
            mes += 1
            if mes == 13:
                anio, mes = anio + 1, 1
        if tipo != "NINGUNO" and parametros is not None:
            alertas.append(
                f"Reajuste anual por {tipo}. Fuente de las series: {parametros.fuente}."
            )
        return partidas, alertas

    def liquidar_interes_legal(
        self,
        partidas: list[Partida],
        abonos: list[Abono],
        fecha_corte: date,
        tasa_anual_pct: Decimal = TASA_LEGAL_CIVIL,
        norma: str = NORMA_INTERES_CIVIL,
    ) -> ResultadoLiquidacion:
        """Interés simple anual sobre cada partida desde el día siguiente a su exigibilidad.

        Tasa diaria = tasa anual / 365 (como el cálculo manual que reproduce el juez:
        capital × tasa × días / 365). Redondeo una vez por tramo entre eventos.
        """
        if not partidas:
            raise DatoInvalido("No hay sumas que liquidar.")
        tasa = a_decimal(tasa_anual_pct)
        if not Decimal("0") <= tasa <= Decimal("100"):
            raise DatoInvalido("La tasa anual debe estar entre 0 % y 100 %.")
        for elemento in (*partidas, *abonos):
            if a_decimal(elemento.monto) <= 0:
                raise DatoInvalido("Todas las sumas y abonos deben ser mayores que cero.")
            if elemento.fecha > fecha_corte:
                raise DatoInvalido(
                    f"Hay una fecha ({elemento.fecha.isoformat()}) posterior al corte."
                )
        proveedor = MemoryRateProvider()
        proveedor.add_rate_period(
            date(1900, 1, 1),
            date(2200, 12, 31),
            Rate(tasa / Decimal("100") / Decimal("365")),
            norma,
        )
        nucleo = LiquidationCore(
            rate_provider=proveedor,
            politica_causacion=POLITICA,
            estrategia_imputacion=AllocationEngine.allocate_intereses_primero,
        )
        eventos: list[tuple[date, int, Event]] = []
        for p in partidas:
            tipo = "COSTAS_PROCESALES" if p.costas else "INSTALLMENT"
            eventos.append(
                (
                    p.fecha,
                    0,
                    Event(
                        date=p.fecha,
                        event_type=tipo,
                        payload={"amount": format(a_decimal(p.monto), "f"), "label": p.concepto},
                    ),
                )
            )
        for a in abonos:
            eventos.append(
                (
                    a.fecha,
                    1,
                    Event(
                        date=a.fecha,
                        event_type="PAYMENT",
                        payload={"amount": format(a_decimal(a.monto), "f"), "label": a.referencia},
                    ),
                )
            )
        eventos.sort(key=lambda e: (e[0], e[1]))
        resultado = nucleo.process([e[2] for e in eventos], fecha_corte)

        filas = tuple(
            FilaLiquidacion(
                fecha=i.date,
                concepto=i.concept,
                capital_base=i.capital_base,
                tasa_anual_pct=tasa,
                interes_periodo=i.interest_amount,
                abono=i.payment_amount,
                saldo_capital=i.balance.debt.principal,
                saldo_intereses=i.balance.debt.interest,
                saldo_costas=i.balance.debt.costas,
                saldo_total=i.balance.debt.total(),
            )
            for i in resultado.items
        )
        final = resultado.final_balance()
        total_capital = sum((a_decimal(p.monto) for p in partidas if not p.costas), Decimal("0"))
        parametros = {
            "tasa_anual": format(tasa, "f"),
            "base_dias": "365",
            "norma": norma,
            "politica_causacion": POLITICA.value,
            "imputacion": "costas, intereses, capital (Sprint 79; Sprint 131 P1)",
        }
        alertas = list(resultado.alertas)
        if resultado.total_saldo_a_favor() > 0:
            alertas.append("Los abonos superan la deuda: hay saldo a favor del deudor.")
        entrada = {
            "partidas": [p.__dict__ for p in partidas],
            "abonos": [a.__dict__ for a in abonos],
            "corte": fecha_corte,
            "parametros": parametros,
        }
        cuerpo = {
            "entrada": entrada,
            "filas": [f.__dict__ for f in filas],
            "saldo_total": final.total(),
        }
        return ResultadoLiquidacion(
            filas=filas,
            total_capital=total_capital,
            total_intereses=resultado.total_interest_accrued(),
            total_abonos=resultado.total_payments_applied(),
            saldo_capital=final.principal,
            saldo_intereses=final.interest,
            saldo_costas=final.costas,
            saldo_total=final.total(),
            saldo_a_favor=resultado.total_saldo_a_favor(),
            fecha_corte=fecha_corte,
            parametros=parametros,
            alertas=tuple(alertas),
            huella=huella_contenido(cuerpo),
            version_motor=f"motor {VERSION_MOTOR} · gestor {VERSION_GESTOR}",
        )

    def exigir_modulo_disponible(self, modulo_calculo: str) -> None:
        """Bloquea con explicación los regímenes que aún no viven en el gestor."""
        disponibles = {"ninguno", "mora_civil", "alimentos"}
        if modulo_calculo not in disponibles:
            raise ReglaIncumplida(
                f"El cálculo «{modulo_calculo}» se hace por ahora en el motor de escritorio "
                "(Iniciar BASTIUM): necesita las series oficiales de tasas y salarios que aún "
                "no están unificadas con el gestor (tarea D2-1)."
            )
