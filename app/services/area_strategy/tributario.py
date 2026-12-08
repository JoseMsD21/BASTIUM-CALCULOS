"""Estrategia de liquidación del área Tributario.

Parte de `app/services/area_strategy/` (antes un solo archivo; partido por área el 2026-12-08)."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from app.engine.indexation.historical_index import (
    mensaje_pendiente_certificacion_usura,
)
from app.engine.interest.provider import MemoryRateProvider, RateProvider
from app.engine.interest.rate import Rate
from app.engine.liquidation.allocation import AllocationEngine
from app.engine.liquidation.result import LiquidationResult
from app.engine.tax.actualizacion_867_1 import (
    aplica_actualizacion_867_1,
    calcular_indexacion_867_1,
    calcular_indexacion_867_1_topada,
)
from app.engine.tax.moratory_interest import (
    calcular_interes_moratorio_tributario,
    construir_rate_provider_moratorio_tributario,
    fecha_fin_mora_certificada,
    mora_pendiente_de_certificacion,
)
from app.engine.tax.renta_liquida import depurar_renta_liquida_gravable
from app.engine.tax.sanciones import (
    calcular_sancion_error_aritmetico,
    calcular_sancion_extemporaneidad,
    calcular_sancion_inexactitud,
)
from app.engine.tax.tope_suspensivo import (
    BordeSuspension,
    RateProviderConTopeSuspensivo,
    calcular_fecha_reanudacion_interes,
    calcular_fecha_tope_24m,
    estimar_fecha_ejecutoria,
)
from app.engine.temporal.schedulers.base import Event
from app.services.area_strategy.comun import (
    AreaStrategy,
    _liquidar_por_obligacion,
)
from app.services.parametro_service import cache_de_liquidacion


class TributarioStrategy(AreaStrategy):
    """
    Area Tributario (cierre del Sprint 11b): impuesto a cargo, 3 sanciones (extemporaneidad,
    inexactitud, error aritmetico) y Renta Liquida Gravable informativa.

    Reutiliza el motor generico de liquidacion (UniversalLiquidationService/LiquidationCore)
    en vez de un motor de imputacion dedicado: el impuesto a cargo cae en el bucket
    'principal' (event_type = obligacion.categoria = "IMPUESTO_A_CARGO", agregado a
    _capital_concepts igual que cada area anterior), las 3 sanciones se normalizan a un unico
    event_type "SANCION_TRIBUTARIA" que cae en el bucket 'indexation'. Hasta el Sprint 84
    (seguimiento) los abonos seguian el orden de AllocationEngine.allocate (indexacion ->
    interes -> capital = sanciones -> intereses -> impuesto); desde entonces se imputan
    proporcionalmente (Art. 804 E.T.), ver mas abajo.

    El interes automatico (E.T. art. 635, nunca pactado) reutiliza
    construir_rate_provider_moratorio_tributario del Sprint 11a.

    "RENTA_LIQUIDA" no genera ningun evento de causacion -- es informativo (base gravable,
    no una deuda exigible) y se adjunta aparte en LiquidationResult.renta_liquida. Un
    expediente admite como maximo una obligacion "RENTA_LIQUIDA" (un solo periodo gravable
    por liquidacion).

    Indexacion IPC (Sprint 43, respuesta del despacho -- SI, pero intrinsecamente
    ligada al Art. 867-1 E.T., NO como opcion paralela libre): a diferencia de
    Civil/Familia, aqui no hay un checkbox manual -- IPC se activa automaticamente
    por el trigger de mora (`aplica_actualizacion_867_1`, mora > 3 años / 1095 dias,
    equivalente a la "mora > 36 meses" del despacho) y es mutuamente excluyente con
    el interes de mora en su componente inflacionario:
    - "Sanciones" (SANCION_*): bloquea el interes de mora, aplica EXCLUSIVAMENTE el
      factor IPC (ver `_construir_rate_provider_obligacion`, ya devuelve 0% para
      este caso desde el Sprint 15).
    - "Impuesto" (IMPUESTO_A_CARGO): intereses de mora + actualizacion IPC (AMBOS),
      topando la tasa combinada al techo de usura PLENA -- `calcular_indexacion_867_1_topada`
      (Sprint 15, ya implementado y aprobado por el despacho con su propio calculo de
      usura basado en tramos historicos de IBC, `calcular_interes_usura_plena`, NO
      `usury_validator.calcular_tope_usura` -- ese motor exige `ibc_vigente_anual`,
      un campo que Tributario no captura; se reutiliza el mecanismo de techo que YA
      existe para esta area en vez de duplicar otro). Lo que agrega este sprint es
      la ALERTA no bloqueante cuando el techo realmente recorta la indexacion (ver
      `liquidar()`, "Techo de usura alcanzado").
    - Prohibicion de doble cobro: si la obligacion ya incorpora su propia proteccion
      inflacionaria (`protegida_inflacion_uvr`, ej. UVR), se bloquea con ValueError
      si ademas se dispararia la indexacion IPC del Art. 867-1 (ver `liquidar()`).
    - Mora <= 3 años: sin cambios para ningun rubro (solo interes E.T. 635, sin IPC).

    Esto exige que cada obligacion corra en su propio LiquidationCore (via
    _liquidar_por_obligacion, mismo patron que Comercial/CivilFamilia desde el Sprint 21):
    un solo PendingDebt/rate provider compartido para todo el expediente no puede darle
    0% de interes a una sancion y la tasa E.T. 635 al impuesto al mismo tiempo.

    Imputacion proporcional (Sprint 84 seguimiento, respuesta del despacho 16/11/2026:
    "la imputacion proporcional es imperativa (no se imputa primero a intereses como en
    lo civil)", Art. 804 E.T.): cada abono se reparte entre los conceptos de SU
    obligacion (impuesto -> bucket 'principal'; sanciones y actualizacion Art. 867-1 ->
    'indexation'; intereses -> 'interest') en proporcion al saldo de cada uno en la
    fecha del abono -- ver AllocationEngine.allocate_proporcional_art_804. Las costas
    (Sprint 79) siguen pagandose primero. Limite conocido: como cada abono pertenece
    a UNA obligacion (Abono.obligacion_id, Sprint 21), el reparto proporcional ocurre
    dentro de esa obligacion; un abono no se reparte entre obligaciones distintas del
    mismo expediente (ej. un impuesto y su sancion capturados como 2 obligaciones).

    Suspension art. 634 par. 2 E.T. (Sprint 131, bloque G): si la obligacion tiene
    fecha_admision_demanda (demanda ante lo contencioso administrativo), el interes
    moratorio no se causa desde el dia siguiente al mes 24 de la admision hasta la
    ejecutoria de la providencia que pone fin al proceso (constancia o estimada) -- ver
    app/engine/tax/tope_suspensivo.py y `_construir_rate_provider_obligacion`.
    """

    soporta_indexacion_ipc = True

    @cache_de_liquidacion()
    def liquidar(self, obligaciones: list, abonos: list, fecha_corte: date) -> LiquidationResult:
        if not obligaciones:
            raise ValueError("Un expediente necesita al menos una obligacion para liquidar.")

        # Sprint 110: _evento_actualizacion_867_1 registra aqui (por id de
        # obligacion) los casos donde no se pudo calcular la actualizacion
        # porque _TRAMOS_IBC_USURA no cubre fecha_corte -- se agregan como
        # alerta no bloqueante despues de construir `resultado`, en vez de
        # dejar que la excepcion tumbe la liquidacion completa del
        # expediente. AreaRegistry.get_strategy crea una instancia nueva de
        # la estrategia en cada liquidacion (app/engine/liquidation/
        # registry.py), asi que no hay riesgo de que una liquidacion
        # anterior contamine esta lista.
        self._alertas_867_1_incompletas: dict[object, str] = {}

        obligaciones_renta_liquida = [o for o in obligaciones if o.categoria == "RENTA_LIQUIDA"]
        if len(obligaciones_renta_liquida) > 1:
            raise ValueError(
                "Un expediente tributario admite una sola obligacion 'RENTA_LIQUIDA' "
                "(un solo periodo gravable por liquidacion)."
            )

        obligaciones_deuda = [o for o in obligaciones if o.categoria != "RENTA_LIQUIDA"]
        for obligacion in obligaciones_deuda:
            self._validar_obligacion_tributaria(obligacion)
            # Prohibicion de doble cobro (Sprint 43): si esta obligacion ya incorpora su
            # propia proteccion inflacionaria (ej. UVR), no se puede ademas indexar por
            # IPC via el Art. 867-1 sobre el mismo capital.
            if obligacion.protegida_inflacion_uvr and aplica_actualizacion_867_1(
                obligacion.fecha_origen, fecha_corte
            ):
                raise ValueError(
                    f"La obligacion tributaria '{obligacion.concepto}' ya incorpora "
                    f"protección inflacionaria propia (ej. UVR) -- no se puede aplicar "
                    f"ADEMÁS la indexación IPC del Art. 867-1 E.T. sobre el mismo capital "
                    f"(prohibición de doble cobro)."
                )

        resultado = _liquidar_por_obligacion(
            obligaciones=obligaciones_deuda,
            abonos=abonos,
            fecha_corte=fecha_corte,
            eventos_fn=lambda obligacion: self._eventos_de_obligacion(obligacion, fecha_corte),
            rate_provider_fn=self._construir_rate_provider_obligacion,
            # Sprint 84 (seguimiento): Art. 804 E.T., imputacion proporcional
            # imperativa en toda obligacion tributaria.
            estrategia_imputacion_fn=lambda obligacion: (
                AllocationEngine.allocate_proporcional_art_804
            ),
        )

        for obligacion in obligaciones_deuda:
            alerta = self._alerta_tope_suspensivo(obligacion, fecha_corte)
            if alerta is not None:
                resultado = self._agregar_alerta(resultado, alerta)

        for obligacion in obligaciones_deuda:
            # Si _evento_actualizacion_867_1 ya no pudo calcular la
            # actualizacion de esta obligacion (tabla de usura sin cubrir
            # fecha_corte), _alerta_techo_usura_867_1 recalcularia lo mismo y
            # lanzaria la misma excepcion -- se salta, ya quedo su propia
            # alerta en self._alertas_867_1_incompletas.
            if obligacion.id in self._alertas_867_1_incompletas:
                continue
            alerta = self._alerta_techo_usura_867_1(obligacion, fecha_corte)
            if alerta is not None:
                resultado = self._agregar_alerta(resultado, alerta)

        for mensaje in self._alertas_867_1_incompletas.values():
            resultado = self._agregar_alerta(resultado, mensaje)

        for obligacion in obligaciones_deuda:
            alerta = self._alerta_pendiente_certificacion_usura(obligacion, fecha_corte)
            if alerta is not None:
                resultado = self._agregar_alerta(resultado, alerta)

        if obligaciones_renta_liquida:
            obligacion_renta = obligaciones_renta_liquida[0]
            renta_liquida = depurar_renta_liquida_gravable(
                ingresos_brutos=obligacion_renta.ingresos_brutos,
                devoluciones_rebajas_descuentos=obligacion_renta.devoluciones_rebajas_descuentos,
                costos=obligacion_renta.costos,
                deducciones=obligacion_renta.deducciones,
                rentas_exentas=obligacion_renta.rentas_exentas,
            )
            resultado = replace(resultado, renta_liquida=renta_liquida)

        return resultado

    @staticmethod
    def _fechas_tope_suspensivo(obligacion) -> tuple[date, date | None, bool] | None:
        """(fecha_tope_24m, fecha_reanudacion_interes, ejecutoria_estimada) calculadas
        a partir de los campos capturados, o None si la obligacion no tiene demanda
        contenciosa (fecha_admision_demanda nula). La ejecutoria sale de la constancia
        (fecha_ejecutoria); sin constancia se estima desde la notificacion de la
        sentencia; sin ninguna de las dos la reanudacion es None ("suspension en
        curso"). Sprint 131, bloque G (art. 634 par. 2 E.T.)."""
        if obligacion.fecha_admision_demanda is None:
            return None
        ejecutoria = obligacion.fecha_ejecutoria
        estimada = False
        if ejecutoria is None and obligacion.fecha_notificacion_sentencia is not None:
            ejecutoria = estimar_fecha_ejecutoria(obligacion.fecha_notificacion_sentencia)
            estimada = True
        reanudacion = None
        if ejecutoria is not None:
            reanudacion = calcular_fecha_reanudacion_interes(
                ejecutoria, BordeSuspension.INCLUSIVO_INICIO_Y_FIN
            )
        return calcular_fecha_tope_24m(obligacion.fecha_admision_demanda), reanudacion, estimada

    def _alerta_tope_suspensivo(self, obligacion, fecha_corte: date) -> str | None:
        """Alerta informativa (no bloqueante) con el periodo en que el art. 634 par. 2
        E.T. suspendio el interes moratorio. None si no hay demanda o si el periodo
        suspendido no alcanza a empezar antes de fecha_corte."""
        fechas = self._fechas_tope_suspensivo(obligacion)
        if fechas is None:
            return None
        tope, reanudacion, estimada = fechas
        primer_dia = tope + timedelta(days=1)
        if primer_dia > fecha_corte:
            return None
        if reanudacion is not None and reanudacion <= primer_dia:
            return None
        en_curso = reanudacion is None or reanudacion > fecha_corte
        ultimo_dia = (
            fecha_corte
            if reanudacion is None
            else min(reanudacion - timedelta(days=1), fecha_corte)
        )
        notas = [f"fecha del mes 24: {tope.isoformat()}"]
        if estimada:
            notas.append("ejecutoria estimada")
        if en_curso:
            notas.append("suspensión en curso")
        notas.append(f"borde de suspensión: {BordeSuspension.INCLUSIVO_INICIO_Y_FIN.value}")
        return (
            f"Intereses suspendidos por el art. 634, par. 2 del E.T. desde "
            f"{primer_dia.isoformat()} hasta {ultimo_dia.isoformat()} en "
            f"'{obligacion.concepto}' ({'; '.join(notas)})."
        )

    def _alerta_pendiente_certificacion_usura(self, obligacion, fecha_corte: date) -> str | None:
        """Sprint 110 (respuesta del despacho, 26/08/2026: "NUNCA extrapolar.
        Opcion (b)"): si esta obligacion causa interes E.T. 635 (impuesto, o
        sancion con mora <= 3 años) y parte de su mora cae despues del ultimo
        dia con tasa de usura certificada, ese interes quedo suspendido desde
        ese dia (construir_rate_provider_moratorio_tributario lo deja a 0%) --
        retorna la alerta "Pendiente de Certificación Oficial". None si toda la
        mora esta certificada o si la obligacion no causa interes de usura
        (sancion con mora > 3 años: solo IPC, Art. 867-1)."""
        aplica_867_1 = aplica_actualizacion_867_1(obligacion.fecha_origen, fecha_corte)
        es_impuesto = obligacion.categoria == "IMPUESTO_A_CARGO"
        if not es_impuesto and aplica_867_1:
            return None
        ultima_certificada = mora_pendiente_de_certificacion(obligacion.fecha_origen, fecha_corte)
        if ultima_certificada is None:
            return None
        rubro = f"interés moratorio E.T. art. 635 de '{obligacion.concepto}'"
        if es_impuesto and aplica_867_1:
            rubro += " y su actualización Art. 867-1 E.T. (topada por la tasa de usura plena)"
        return mensaje_pendiente_certificacion_usura(rubro, ultima_certificada)

    def _alerta_techo_usura_867_1(self, obligacion, fecha_corte: date) -> str | None:
        """Detecta si el techo de usura (Art. 867-1 E.T., `calcular_indexacion_867_1_topada`)
        realmente recorto la indexacion IPC de esta obligacion -- solo aplica al rubro
        "Impuesto" (unico que suma interes de mora + IPC, ver docstring de la clase). Retorna
        el mensaje de alerta si hubo recorte, None si no aplica o si la indexacion bruta no
        excedia el techo. Sprint 43: el recorte en si ya lo hacia
        `calcular_indexacion_867_1_topada` desde el Sprint 15 -- esto solo agrega la
        alerta no bloqueante que pedia el despacho."""
        if obligacion.categoria != "IMPUESTO_A_CARGO":
            return None
        if not aplica_actualizacion_867_1(obligacion.fecha_origen, fecha_corte):
            return None

        capital = obligacion.valor
        # Sprint 110: mismo periodo que _evento_actualizacion_867_1 (hasta el
        # ultimo dia con tasa de usura certificada).
        fecha_calculo = fecha_fin_mora_certificada(fecha_corte)
        interes_ya_liquidado = calcular_interes_moratorio_tributario(
            capital, obligacion.fecha_origen, fecha_calculo
        )
        indexacion_bruta = calcular_indexacion_867_1(
            capital, obligacion.fecha_origen, fecha_calculo
        )
        indexacion_topada = calcular_indexacion_867_1_topada(
            capital, obligacion.fecha_origen, fecha_calculo, interes_ya_liquidado
        )
        if indexacion_topada >= indexacion_bruta:
            return None
        return (
            f"Techo de usura alcanzado en '{obligacion.concepto}': la indexación IPC "
            f"(Art. 867-1 E.T.) se topó de {indexacion_bruta} a {indexacion_topada} para que "
            f"la tasa combinada (interés de mora + indexación) no supere la tasa de usura "
            f"plena."
        )

    def _validar_obligacion_tributaria(self, obligacion) -> None:
        if obligacion.tipo.value != "PUNTUAL":
            raise ValueError(
                f"La obligacion tributaria '{obligacion.concepto}' debe ser PUNTUAL "
                f"(un hecho tributario es un evento unico, no admite RECURRENTE)."
            )

        # Sprint 131, bloque G (art. 634 par. 2 E.T.): fechas de la demanda contenciosa.
        if obligacion.fecha_admision_demanda is None:
            if obligacion.fecha_notificacion_sentencia is not None:
                raise ValueError(
                    f"La obligacion tributaria '{obligacion.concepto}' tiene fecha de "
                    "notificacion de la sentencia pero no fecha de admision de la demanda."
                )
            if obligacion.fecha_ejecutoria is not None:
                raise ValueError(
                    f"La obligacion tributaria '{obligacion.concepto}' tiene fecha de "
                    "ejecutoria pero no fecha de admision de la demanda."
                )
        else:
            admision = obligacion.fecha_admision_demanda
            notificacion = obligacion.fecha_notificacion_sentencia
            if notificacion is not None and notificacion < admision:
                raise ValueError(
                    f"En la obligacion tributaria '{obligacion.concepto}' la fecha de "
                    "notificacion de la sentencia es anterior a la de admision de la "
                    "demanda."
                )
            ejecutoria = obligacion.fecha_ejecutoria
            if ejecutoria is not None and ejecutoria < (notificacion or admision):
                raise ValueError(
                    f"En la obligacion tributaria '{obligacion.concepto}' la fecha de "
                    "ejecutoria es anterior a la de notificacion de la sentencia (o a la "
                    "de admision de la demanda)."
                )

        if obligacion.categoria == "IMPUESTO_A_CARGO":
            if obligacion.valor is None or obligacion.valor <= Decimal("0.00"):
                raise ValueError(
                    f"El impuesto a cargo '{obligacion.concepto}' debe tener 'valor' mayor "
                    "que cero."
                )
            return

        if obligacion.categoria == "SANCION_EXTEMPORANEIDAD":
            if (
                obligacion.base_sancion_tributaria is None
                or obligacion.meses_extemporaneidad is None
            ):
                raise ValueError(
                    f"La sancion por extemporaneidad '{obligacion.concepto}' necesita "
                    f"'base_sancion_tributaria' y 'meses_extemporaneidad'."
                )
            return

        if obligacion.categoria == "SANCION_INEXACTITUD":
            if obligacion.base_sancion_tributaria is None:
                raise ValueError(
                    f"La sancion por inexactitud '{obligacion.concepto}' necesita "
                    "'base_sancion_tributaria' (la diferencia entre el saldo determinado "
                    "y el declarado)."
                )
            return

        if obligacion.categoria == "SANCION_ERROR_ARITMETICO":
            if obligacion.base_sancion_tributaria is None:
                raise ValueError(
                    f"La sancion por error aritmetico '{obligacion.concepto}' necesita "
                    f"'base_sancion_tributaria' (la diferencia generada por el error)."
                )
            return

        raise ValueError(f"Categoria tributaria desconocida: '{obligacion.categoria}'.")

    def _eventos_de_obligacion(self, obligacion, fecha_corte: date) -> list[Event]:
        eventos = [self._evento_de_obligacion(obligacion)]
        if aplica_actualizacion_867_1(obligacion.fecha_origen, fecha_corte):
            eventos.append(self._evento_actualizacion_867_1(obligacion, fecha_corte))
        return eventos

    def _evento_de_obligacion(self, obligacion) -> Event:
        if obligacion.categoria == "IMPUESTO_A_CARGO":
            return Event(
                date=obligacion.fecha_origen,
                payload={"amount": obligacion.valor, "label": obligacion.concepto},
                event_type=obligacion.categoria,
            )

        monto_sancion = self._calcular_monto_sancion(obligacion)
        return Event(
            date=obligacion.fecha_origen,
            payload={"amount": monto_sancion, "label": obligacion.concepto},
            event_type="SANCION_TRIBUTARIA",
        )

    def _evento_actualizacion_867_1(self, obligacion, fecha_corte: date) -> Event:
        """Art. 867-1 E.T. (Sprint 15, correccion 2026-08-01): indexacion IPC
        adicional cuando la mora supera 3 años -- ver docstring de la clase y
        app/engine/tax/actualizacion_867_1.py."""
        if obligacion.categoria == "IMPUESTO_A_CARGO":
            capital = obligacion.valor
            # Sprint 110 (respuesta del despacho, 26/08/2026: "NUNCA
            # extrapolar. Opcion (b)"): la actualizacion del rubro Impuesto
            # esta topada por el interes a la tasa de usura PLENA, que solo
            # existe hasta el ultimo dia certificado -- se calcula completa
            # (interes, IPC y techo) sobre ese mismo periodo, y lo posterior
            # queda "Pendiente de Certificación Oficial" (alerta en
            # _alerta_pendiente_certificacion_usura). Interpretacion: sin
            # techo certificado no hay forma de verificar que la tasa
            # combinada no supere la usura, asi que la indexacion de ese
            # tramo tambien se suspende (ver docs/arquitectura/specifications).
            fecha_calculo = fecha_fin_mora_certificada(fecha_corte)
            # Defensa en profundidad: solo lanza si la tabla de usura tiene un
            # vacio interno; nunca debe tumbar el expediente completo.
            try:
                interes_ya_liquidado = calcular_interes_moratorio_tributario(
                    capital, obligacion.fecha_origen, fecha_calculo
                )
                monto = calcular_indexacion_867_1_topada(
                    capital, obligacion.fecha_origen, fecha_calculo, interes_ya_liquidado
                )
            except ValueError as error:
                self._alertas_867_1_incompletas[obligacion.id] = (
                    "Actualización Art. 867-1 E.T. no se pudo calcular completamente "
                    f"para '{obligacion.concepto}': {error} Completar la tabla de tasas "
                    "de usura certificadas (Configuración → parámetros legales, "
                    "USURA_CONSUMO_ORDINARIO/IBC_CONSUMO_ORDINARIO)."
                )
                monto = Decimal("0.00")
        else:
            capital = self._calcular_monto_sancion(obligacion)
            monto = calcular_indexacion_867_1(capital, obligacion.fecha_origen, fecha_corte)

        return Event(
            date=obligacion.fecha_origen,
            payload={
                "amount": monto,
                "label": f"Actualización Art. 867-1 E.T. — {obligacion.concepto}",
            },
            event_type="INDEXATION",
        )

    def _calcular_monto_sancion(self, obligacion) -> Decimal:
        if obligacion.categoria == "SANCION_EXTEMPORANEIDAD":
            return calcular_sancion_extemporaneidad(
                impuesto_a_cargo=obligacion.base_sancion_tributaria,
                meses_o_fraccion=obligacion.meses_extemporaneidad,
                fecha_referencia=obligacion.fecha_origen,
            )
        if obligacion.categoria == "SANCION_INEXACTITUD":
            return calcular_sancion_inexactitud(
                diferencia=obligacion.base_sancion_tributaria,
                agravada=bool(obligacion.sancion_agravada),
                fecha_referencia=obligacion.fecha_origen,
            )
        # SANCION_ERROR_ARITMETICO (unica categoria de sancion restante, ya validada arriba)
        return calcular_sancion_error_aritmetico(
            diferencia=obligacion.base_sancion_tributaria,
            fecha_referencia=obligacion.fecha_origen,
        )

    def _construir_rate_provider_obligacion(self, obligacion, fecha_corte: date) -> RateProvider:
        """Rate provider E.T. 635 de la obligacion, envuelto con el tope
        suspensivo por demanda contenciosa cuando la obligacion lo tiene (Sprint
        84 seguimiento): los dias suspendidos quedan a 0%."""
        provider = self._construir_rate_provider_base(obligacion, fecha_corte)
        fechas = self._fechas_tope_suspensivo(obligacion)
        if fechas is None:
            return provider
        tope, reanudacion, _estimada = fechas
        return RateProviderConTopeSuspensivo(provider, tope, reanudacion)

    def _construir_rate_provider_base(self, obligacion, fecha_corte: date) -> MemoryRateProvider:
        provider = MemoryRateProvider()

        if obligacion.categoria != "IMPUESTO_A_CARGO" and aplica_actualizacion_867_1(
            obligacion.fecha_origen, fecha_corte
        ):
            # Sanciones con mora > 3 años (Art. 867-1 E.T., Sprint 15): sin interes
            # moratorio -- reemplazado integramente por la indexacion IPC (ver
            # _evento_actualizacion_867_1).
            provider.add_rate_period(
                start=obligacion.fecha_origen,
                end=fecha_corte,
                rate=Rate(Decimal("0.0")),
                source=(
                    "Sin interés moratorio: mora > 3 años, reemplazado por actualización "
                    "IPC (Art. 867-1 E.T.)"
                ),
            )
            return provider

        provider = construir_rate_provider_moratorio_tributario(
            obligacion.fecha_origen, fecha_corte
        )
        # construir_rate_provider_moratorio_tributario solo cubre desde el dia siguiente a la
        # exigibilidad (inicio_mora = fecha_origen + 1 dia, la mora nunca corre el mismo
        # dia en que nace la obligacion -- ver docstring del modulo). LiquidationCore, sin
        # embargo, consulta la tasa del propio dia de cada evento (incluyendo el evento de
        # causacion del capital/sancion, que cae justo en fecha_origen) solo para
        # trazabilidad/metadata, no para acumular interes ese dia. Sin este relleno, un
        # MemoryRateProvider vacio (caso comun: fecha_corte == fecha_origen, sin mora
        # todavia) lanzaria ValueError al liquidar. 0% es la tasa correcta para ese dia: no hay
        # mora antes de que empiece a correr.
        provider.add_rate_period(
            start=obligacion.fecha_origen,
            end=obligacion.fecha_origen,
            rate=Rate(Decimal("0.0")),
            source="Sin mora (fecha de exigibilidad, aun no corre el interes del E.T. art. 635)",
        )
        return provider
