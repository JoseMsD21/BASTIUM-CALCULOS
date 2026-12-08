"""Estrategia de liquidación del área Sancionatorio.

Parte de `app/services/area_strategy/` (antes un solo archivo; partido por área el 2026-12-08)."""

from datetime import date

from app.engine.indexation.smlmv_to_uvt import resolver_base_sancion
from app.engine.interest.provider import MemoryRateProvider
from app.engine.liquidation.result import LiquidationResult
from app.engine.temporal.schedulers.base import Event
from app.services.area_strategy.comun import (
    AreaStrategy,
    _evento_costas_procesales,
    _liquidar_por_obligacion,
)
from app.services.parametro_service import cache_de_liquidacion


class SancionatorioStrategy(AreaStrategy):
    """
    Area Sancionatorio (multas SIC/Penal/Ambiental/Urbano en SMLMV o UVT, Ley 1955/2019
    art. 49). Cada obligacion es un hecho puntual: `cantidad_smlmv_uvt` se convierte a
    pesos segun la fecha del hecho (`fecha_origen`) via `resolver_base_sancion` -- SMLMV
    si es anterior a 2020-01-01, UVT (tabla historica 2006-2026) si es posterior.

    No soporta obligaciones RECURRENTE (una multa es un hecho unico).

    Indexacion IPC (Sprint 43, respuesta del despacho -- condicional, la conversion
    SMLMV/UVT prevalece): la prohibicion general del despacho ("bloquear IPC si el
    rubro esta parametrizado en UVT/SMLMV actualizado a la fecha de pago") no es
    alcanzable con el motor actual -- `resolver_base_sancion` (arriba) SIEMPRE
    resuelve la unidad SMLMV/UVT segun `fecha_origen` (la fecha DEL HECHO, no la de
    pago; no existe en este motor un modo que reconvierta la multa a la unidad
    vigente en la fecha de pago/corte), asi que toda obligacion sancionatoria cae
    siempre en la EXCEPCION del despacho ("el valor de la multa se anclo a UVT/SMLMV
    a la fecha del hecho -- faltas antiguas"), donde IPC SI es valido, desde la
    exigibilidad (aqui, `fecha_origen`, a falta de un campo propio de "firmeza del
    acto") hasta el pago efectivo (aqui, la fecha de corte). Mismo criterio que
    `CivilFamiliaStrategy` ya documenta para su propia combinacion inalcanzable: no
    se agrega un guard en tiempo de ejecucion para una rama que el modelo de datos
    actual no puede producir. Si en el futuro se modela una reconversion a la
    unidad vigente en la fecha de pago, esta nota deja de ser valida y hay que
    revisar este bloqueo.
    """

    soporta_indexacion_ipc = True

    @cache_de_liquidacion()
    def liquidar(self, obligaciones: list, abonos: list, fecha_corte: date) -> LiquidationResult:
        if not obligaciones:
            raise ValueError("Un expediente necesita al menos una obligacion para liquidar.")

        for obligacion in obligaciones:
            self._validar_obligacion_sancionatoria(obligacion)

        return _liquidar_por_obligacion(
            obligaciones=obligaciones,
            abonos=abonos,
            fecha_corte=fecha_corte,
            eventos_fn=lambda obligacion: self._eventos_de_obligacion(obligacion, fecha_corte),
            rate_provider_fn=self._construir_rate_provider_obligacion,
        )

    def _validar_obligacion_sancionatoria(self, obligacion) -> None:
        if obligacion.tipo.value != "PUNTUAL":
            raise ValueError(
                f"La obligacion sancionatoria '{obligacion.concepto}' debe ser PUNTUAL "
                f"(una multa es un hecho unico, no admite RECURRENTE)."
            )
        if obligacion.cantidad_smlmv_uvt is None:
            raise ValueError(
                f"La obligacion sancionatoria '{obligacion.concepto}' necesita el campo "
                f"'cantidad_smlmv_uvt' para liquidar."
            )

    def _eventos_de_obligacion(self, obligacion, fecha_corte: date) -> list[Event]:
        monto_pesos = resolver_base_sancion(obligacion.fecha_origen, obligacion.cantidad_smlmv_uvt)
        eventos = [
            Event(
                date=obligacion.fecha_origen,
                payload={"amount": monto_pesos, "label": obligacion.concepto},
                event_type=obligacion.categoria,
            )
        ]
        if obligacion.aplica_indexacion_ipc:
            eventos.append(
                self._evento_indexacion_ipc(
                    fecha_causacion=obligacion.fecha_origen,
                    capital=monto_pesos,
                    concepto=obligacion.concepto,
                    fecha_corte=fecha_corte,
                )
            )
        evento_costas = _evento_costas_procesales(obligacion, pretensiones_reconocidas=monto_pesos)
        if evento_costas is not None:
            eventos.append(evento_costas)
        return eventos

    def _construir_rate_provider_obligacion(
        self, obligacion, fecha_corte: date
    ) -> MemoryRateProvider:
        return self._rate_provider_tasa_plana(
            obligacion.fecha_origen, fecha_corte, obligacion.tasa_efectiva_anual
        )
