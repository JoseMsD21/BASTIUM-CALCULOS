"""Estrategia de liquidación del área Honorarios.

Parte de `app/services/area_strategy/` (antes un solo archivo; partido por área el 2026-12-08)."""

from datetime import date
from decimal import Decimal

from app.core.exceptions import CuotaLitisExcedeTopeError
from app.core.formato import formatear_moneda, formatear_porcentaje
from app.engine.interest.provider import MemoryRateProvider
from app.engine.liquidation.result import LiquidationResult
from app.engine.temporal.schedulers.base import Event
from app.services.area_strategy.comun import (
    AreaStrategy,
    _evento_costas_procesales,
    _liquidar_por_obligacion,
)
from app.services.parametro_service import cache_de_liquidacion, get_parametro


class HonorariosStrategy(AreaStrategy):
    """
    Area Honorarios / Litigio (cobro de honorarios profesionales y costas judiciales).
    Cada obligacion es un hecho puntual que resulta en 1 o 2 eventos de capital:
    honorarios profesionales (tarifa fija + cuota litis, validados contra ambos topes
    legales) y, si aplica, un evento adicional de costas procesales. Costas procesales:
    `costas_pct_manual` (si el juez ya fijo un porcentaje en el auto) tiene prioridad;
    si no esta seteado, se calcula automaticamente segun el Acuerdo PSAA16-10554 (tabla
    completa en `app/engine/costs/agencias_en_derecho.py`) cuando la obligacion trae
    `costas_tipo_proceso`/`costas_instancia`.

    Tope de cuota litis (un solo tope, no dos en cascada -- corregido Sprint 4, ver
    respuesta del despacho en docs/despacho/Preguntas-Para-Abogado-Respondidas.md: el PDF trae un
    50% en una
    seccion y un 30% en otra, pero el tope legal absoluto y definitivo es el 50%
    acumulado, no ambos a la vez):
    - honorarios fijos + cuota litis <= 50% del beneficio obtenido. Si se excede,
      se bloquea la liquidacion con una alerta de riesgo disciplinario ("Honorarios
      Desproporcionados - Art. 35 Num. 4 Ley 1123/2007").

    No soporta obligaciones RECURRENTE.

    Indexacion IPC (Sprint 43, respuesta del despacho -- SI, habilitada por defecto
    [checkbox visible, no oculto], compatible con el interes civil): formula EXACTA
    exigida por el despacho --
        Capital_Honorarios x (IPC_Final / IPC_Inicial)
            + Interés_Civil_6%_Anual(Capital_Actualizado)
    -- IPC_Inicial es el indice del mes en que la obligacion se hizo exigible o se
    presento la cuenta de cobro, que en este modelo es `fecha_origen` (mismo campo
    que ya representa esa fecha para el resto de esta clase). Implementacion:
    cuando `aplica_indexacion_ipc` esta marcado, se agrega un evento de indexacion
    IPC sobre `total_honorarios` (primer termino) y la liquidacion corre en modo
    Suma Unica (`usar_suma_unica`, interes sobre capital YA indexado) con una tasa
    civil FIJA del 6% anual (`_tasa_civil_anual_pct`, Art. 1617 C.C. -- NO la
    `tasa_efectiva_anual` pactada de esta obligacion, que el despacho no menciona en
    la formula) para el segundo termino. Sin el checkbox marcado, el comportamiento
    es identico a antes de este sprint (tasa pactada, sin indexar).

    Limitaciones conocidas, documentadas en vez de construidas (fuera de alcance
    razonable de este sprint, ver docs/plan/Pendientes.md Sprint 43):
    - "De oficio" (automatico, sin checkbox, en etapa declarativa/restitucion de
      mutuos) vs. "a peticion de parte" (con checkbox, en etapa ejecutiva): este
      modelo no tiene un concepto de "etapa procesal" del expediente, asi que el
      checkbox queda siempre a discrecion del abogado (equivalente al caso "a
      peticion de parte") en vez de auto-marcarse en la etapa declarativa.
    - Alerta "Improcedente por acumulación" (titulo sin IPC previsto + intereses
      comerciales cobrados en etapa ejecutiva): esta clase no distingue "tipo de
      interes" (civil vs. comercial) ni tiene un campo de "IPC previsto en el
      titulo", asi que esta alerta especifica no se genera.
    - La pregunta de seguimiento sobre si es juridicamente valido cobrar el interes
      civil SOBRE el capital ya indexado sigue abierta
      (`Preguntas-Para-Abogado-Abiertas.md`, "Sprint 43 (seguimiento)") -- esta
      clase implementa la formula tal cual la dio el despacho, sin ajustes
      especulativos.
    """

    soporta_indexacion_ipc = True

    @cache_de_liquidacion()
    def liquidar(self, obligaciones: list, abonos: list, fecha_corte: date) -> LiquidationResult:
        if not obligaciones:
            raise ValueError("Un expediente necesita al menos una obligacion para liquidar.")

        for obligacion in obligaciones:
            self._validar_obligacion_honorarios(obligacion)

        return _liquidar_por_obligacion(
            obligaciones=obligaciones,
            abonos=abonos,
            fecha_corte=fecha_corte,
            eventos_fn=lambda obligacion: self._eventos_de_obligacion(obligacion, fecha_corte),
            rate_provider_fn=self._construir_rate_provider_obligacion,
            usar_suma_unica_fn=lambda obligacion: bool(obligacion.aplica_indexacion_ipc),
        )

    def _validar_obligacion_honorarios(self, obligacion) -> None:
        if obligacion.tipo.value != "PUNTUAL":
            raise ValueError(
                f"La obligacion de honorarios '{obligacion.concepto}' debe ser PUNTUAL."
            )
        campos_requeridos = {
            "honorarios_fijos_pactados": obligacion.honorarios_fijos_pactados,
            "cuota_litis_pactada_pct": obligacion.cuota_litis_pactada_pct,
            "beneficio_obtenido": obligacion.beneficio_obtenido,
        }
        for nombre_campo, valor in campos_requeridos.items():
            if valor is None:
                raise ValueError(
                    f"La obligacion de honorarios '{obligacion.concepto}' necesita el campo "
                    f"'{nombre_campo}' para liquidar."
                )

        cuota_litis_monto = self._cuota_litis_monto(obligacion)
        total_honorarios = obligacion.honorarios_fijos_pactados + cuota_litis_monto
        tope_total_pct = get_parametro("HONORARIOS_TOTAL_PCT", obligacion.fecha_origen)
        tope_total = obligacion.beneficio_obtenido * tope_total_pct / Decimal("100")
        if total_honorarios > tope_total:
            raise CuotaLitisExcedeTopeError(
                f"Honorarios Desproporcionados - Art. 35 Num. 4 Ley 1123/2007: la suma de "
                f"honorarios fijos + cuota litis de '{obligacion.concepto}' "
                f"({formatear_moneda(total_honorarios)}) "
                f"excede el tope legal del {formatear_porcentaje(tope_total_pct)} del beneficio "
                f"obtenido ({formatear_moneda(tope_total)})."
            )

    def _cuota_litis_monto(self, obligacion) -> Decimal:
        return obligacion.beneficio_obtenido * obligacion.cuota_litis_pactada_pct / Decimal("100")

    def _eventos_de_obligacion(self, obligacion, fecha_corte: date) -> list[Event]:
        cuota_litis_monto = self._cuota_litis_monto(obligacion)
        total_honorarios = obligacion.honorarios_fijos_pactados + cuota_litis_monto

        eventos = [
            Event(
                date=obligacion.fecha_origen,
                payload={"amount": total_honorarios, "label": obligacion.concepto},
                event_type=obligacion.categoria,
            )
        ]
        if obligacion.aplica_indexacion_ipc:
            eventos.append(
                self._evento_indexacion_ipc(
                    fecha_causacion=obligacion.fecha_origen,
                    capital=total_honorarios,
                    concepto=obligacion.concepto,
                    fecha_corte=fecha_corte,
                )
            )
        evento_costas = _evento_costas_procesales(
            obligacion, pretensiones_reconocidas=obligacion.beneficio_obtenido
        )
        if evento_costas is not None:
            eventos.append(evento_costas)
        return eventos

    def _construir_rate_provider_obligacion(
        self, obligacion, fecha_corte: date
    ) -> MemoryRateProvider:
        # Sprint 43: con IPC activo, el segundo termino de la formula del despacho es
        # una tasa civil FIJA del 6% anual (Art. 1617 C.C.), no la tasa_efectiva_anual
        # pactada de esta obligacion -- ver docstring de la clase.
        if obligacion.aplica_indexacion_ipc:
            return self._rate_provider_tasa_plana(
                obligacion.fecha_origen,
                fecha_corte,
                self._tasa_civil_anual_pct(obligacion.fecha_origen),
                source="Interés civil puro (Art. 1617 C.C.) — capital ya indexado por IPC",
                lineal_simple=True,
            )
        # Sprint 76: honorarios son una obligacion de dinero puro; la tasa pactada
        # (sin capitalizacion -- esta clase no modela anatocismo) se convierte con
        # la formula lineal simple (tasa / 365), igual que el interes civil.
        return self._rate_provider_tasa_plana(
            obligacion.fecha_origen,
            fecha_corte,
            obligacion.tasa_efectiva_anual,
            lineal_simple=True,
        )
