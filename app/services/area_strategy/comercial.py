"""Estrategia de liquidación del área Comercial.

Parte de `app/services/area_strategy/` (antes un solo archivo; partido por área el 2026-12-08)."""

from datetime import date, timedelta
from decimal import Decimal

from app.domain.obligation.payment import Payment
from app.engine.currency.converter import convertir_a_pesos
from app.engine.currency.trm_provider import ManualTRMProvider, SFCTRMProvider, TRMProvider
from app.engine.interest.forma_tasa import (
    ETIQUETAS_FORMA_TASA,
    FormaTasa,
    normalizar_forma_tasa,
    porcentaje_anual_equivalente,
    tasa_diaria,
)
from app.engine.interest.provider import MemoryRateProvider
from app.engine.interest.rate import Rate
from app.engine.interest.rate_conversion import EffectiveRateConverter
from app.engine.interest.usury_validator import calcular_tope_usura
from app.engine.liquidation.models import LiquidationItem, PendingDebt, RunningBalance
from app.engine.liquidation.result import LiquidationResult
from app.engine.temporal.schedulers.base import Event
from app.engine.temporal.schedulers.family import FamilyScheduler
from app.services.area_strategy.comun import (
    AreaStrategy,
    _evento_costas_procesales,
    _liquidar_por_obligacion,
)
from app.services.motor_universal import UniversalLiquidationService
from app.services.parametro_service import cache_de_liquidacion


class ComercialStrategy(AreaStrategy):
    """
    Area Comercial (Art. 884 C.Co.). Cada obligacion debe traer su propia tasa
    remuneratoria (tasa_efectiva_anual), tasa moratoria (tasa_moratoria_anual),
    fecha de vencimiento y el IBC vigente aplicable (ibc_vigente_anual) -- no hay
    fallback automatico a un IBC de referencia en este sprint (ver docs/plan/Pendientes.md,
    Sprint 2 y Sprint 5).

    Split real de tasa remuneratoria (antes del vencimiento) / moratoria (despues)
    solo aplica a obligaciones PUNTUAL. RECURRENTE usa una sola tasa moratoria para
    todo el periodo, igual que CivilFamiliaStrategy, porque el vencimiento de cada
    cuota individual no esta modelado
    (ver docs/historico/superpowers/specs/2026-07-15-area-comercial-design.md).

    Indexacion IPC (Sprint 43, respuesta del despacho -- XOR estricto, NO como
    opcion libre acumulable a los intereses comerciales): `soporta_indexacion_ipc`
    se mantiene en `False` -- la tasa comercial (remuneratoria/moratoria) ya
    incorpora un componente inflacionario, asi que combinarla con IPC seria doble
    actualizacion. El abogado elige exactamente uno de los dos modos:
      (a) [default] tasa comercial pactada (remuneratoria antes del vencimiento,
          moratoria despues) -- comportamiento identico a antes de este sprint.
      (b) `aplica_indexacion_ipc` marcado + `pacto_expreso_indexacion` marcado:
          capital indexado por IPC (desde `fecha_origen` hasta la fecha de corte)
          + interes civil puro del 6% anual (Art. 1617 C.C., `_tasa_civil_anual_pct`)
          sobre el capital YA indexado (Suma Unica, `usar_suma_unica`) EN VEZ DE la
          tasa comercial -- solo valido si existe pacto expreso en el titulo que lo
          autorice (Art. 884 C.Co. es supletivo, no imperativo). Marcar
          `aplica_indexacion_ipc` SIN `pacto_expreso_indexacion` bloquea la
          liquidacion con ValueError (ver `_validar_obligacion_comercial`) -- ese es
          el mecanismo real del XOR: nunca se liquida con tasa comercial + IPC a la
          vez para la misma obligacion. Alcance reducido a PUNTUAL (mismo criterio
          que el anatocismo de esta clase): RECURRENTE no modela un pacto expreso
          por cuota individual, se rechaza con ValueError si se intenta.

    TRM (Sprint 12, correccion 2026-08-01): respuesta del despacho -- "eliminar
    la logica de TRM congelada al inicio". Por defecto, cada obligacion en
    moneda extranjera se convierte a pesos con la TRM certificada por la
    Superintendencia Financiera EN LA FECHA DE CADA EVENTO (capital: fecha de
    origen; cada abono: su propia fecha de pago), consultada en vivo via
    `SFCTRMProvider`. Si la obligacion trae `trm_aplicable` seteado (flujo
    manual anterior a este sprint, conservado por compatibilidad y como
    respaldo si la API no responde), esa obligacion usa ese valor fijo para
    todo en vez de la API -- es la unica TRM "congelada" que sobrevive, y es
    una eleccion explicita del abogado por obligacion, no el comportamiento
    por defecto.
    """

    soporta_indexacion_ipc = False

    def __init__(self, trm_provider: TRMProvider | None = None):
        self._trm_provider_default = trm_provider or SFCTRMProvider()

    @cache_de_liquidacion()
    def liquidar(self, obligaciones: list, abonos: list, fecha_corte: date) -> LiquidationResult:
        if not obligaciones:
            raise ValueError("Un expediente necesita al menos una obligacion para liquidar.")

        for obligacion in obligaciones:
            self._validar_obligacion_comercial(obligacion)

        # Sprint 75 Task 3 -- mismo patron que CivilFamiliaStrategy (ver
        # docstring de _eventos_de_obligacion abajo): ids de obligaciones
        # RECURRENTE que ya tienen al menos una cuota hija persistida
        # (generar_cuotas_mensuales, app/services/reajuste_anual.py). `obligaciones`
        # ya trae esas cuotas como filas independientes del mismo expediente, asi
        # que basta con leer obligacion_padre_id de cada una.
        ids_con_cuotas_generadas = {
            obligacion.obligacion_padre_id
            for obligacion in obligaciones
            if obligacion.obligacion_padre_id is not None
        }

        resultado = _liquidar_por_obligacion(
            obligaciones=obligaciones,
            abonos=abonos,
            fecha_corte=fecha_corte,
            eventos_fn=lambda obligacion: self._eventos_de_obligacion(
                obligacion, fecha_corte, ids_con_cuotas_generadas
            ),
            rate_provider_fn=self._construir_rate_provider_obligacion,
            usar_suma_unica_fn=self._modo_ipc_activo,
            monto_abono_fn=self._monto_abono_en_pesos,
        )

        ajustes_usura = []
        for obligacion in obligaciones:
            # Modo (b) -- IPC + civil 6% (Sprint 43): la tasa realmente cobrada ya no
            # es tasa_efectiva_anual/tasa_moratoria_anual (ver
            # _construir_rate_provider_obligacion), es la civil legal fija, que nunca
            # es usuraria -- comparar esos dos campos (no usados para cobrar nada en
            # este modo) contra el tope de usura no tendria sentido y podria generar
            # una "sancion por usura" fantasma sobre una tasa que nunca se aplico.
            if self._modo_ipc_activo(obligacion):
                continue
            abonos_obligacion = [abono for abono in abonos if abono.obligacion_id == obligacion.id]
            ajuste = self._calcular_sancion_usura(
                obligacion, abonos_obligacion, fecha_corte, ids_con_cuotas_generadas
            )
            if ajuste is not None:
                ajustes_usura.append(ajuste)

        if ajustes_usura:
            resultado = self._aplicar_sanciones_usura(resultado, ajustes_usura, fecha_corte)

        return resultado

    def _modo_ipc_activo(self, obligacion) -> bool:
        """True si esta obligacion liquida en el modo (b) de la regla XOR del
        Sprint 43: capital indexado por IPC + interes civil puro, EN VEZ DE la tasa
        comercial -- solo cuando ambos flags estan marcados (ver docstring de la
        clase y `_validar_obligacion_comercial`, que bloquea la combinacion
        aplica_indexacion_ipc=True sin pacto_expreso_indexacion=True antes de
        llegar aqui)."""
        return bool(obligacion.aplica_indexacion_ipc) and bool(obligacion.pacto_expreso_indexacion)

    def _calcular_sancion_usura(
        self,
        obligacion,
        abonos: list,
        fecha_corte: date,
        ids_con_cuotas_generadas: set | None = None,
    ) -> dict | None:
        """Respuesta del despacho (docs/despacho/Preguntas-Para-Abogado-Respondidas.md, Sprint 2):
        una tasa
        pactada por encima de la usura NO se rechaza ni se recorta silenciosamente.
        Se liquida con la tasa realmente pactada y, aparte, se calcula:
          Intereses_Cobrados_En_Exceso = Intereses_Cobrados - Intereses_Cobrados_Con_Tasa_Usura
          Sancion = Intereses_Cobrados_En_Exceso x 2
        restando la sancion del saldo total (puede dejar saldo a favor del deudor).

        "Intereses_Cobrados_Con_Tasa_Usura" se obtiene corriendo la misma obligacion
        (mismos eventos, mismos abonos) por el motor con las tasas que excedan el tope
        recortadas a ese tope -- una liquidacion sombra que nunca se devuelve al
        usuario, solo se usa como referencia de cuanto interes habria causado la tasa
        legal. Retorna None si ninguna de las dos tasas (remuneratoria/moratoria)
        excede el tope.

        `ids_con_cuotas_generadas` (hallazgo de revision de codigo posterior al Sprint 75
        Task 3): se propaga tal cual a _eventos_de_obligacion, igual que en liquidar(),
        para que esta liquidacion sombra tambien salte la expansion efimera via
        FamilyScheduler de una obligacion RECURRENTE que ya tiene cuotas hijas reales
        generadas -- de lo contrario la sancion se calcularia dos veces: una vez sobre el
        capital fantasma del padre (aqui) y otra vez sobre cada cuota hija real."""
        tope = calcular_tope_usura(obligacion.ibc_vigente_anual, obligacion.fecha_origen)
        forma = getattr(obligacion, "forma_tasa", None)
        if (
            porcentaje_anual_equivalente(forma, obligacion.tasa_efectiva_anual) <= tope
            and porcentaje_anual_equivalente(forma, obligacion.tasa_moratoria_anual) <= tope
        ):
            return None

        eventos = self._eventos_de_obligacion(obligacion, fecha_corte, ids_con_cuotas_generadas)
        pagos = [
            Payment(
                date=abono.fecha,
                amount=self._monto_abono_en_pesos(obligacion, abono),
                reference=abono.referencia or "",
            )
            for abono in abonos
        ]

        intereses_cobrados = (
            UniversalLiquidationService()
            .liquidar(
                eventos_causacion=eventos,
                pagos=pagos,
                fecha_corte=fecha_corte,
                rate_provider=self._construir_rate_provider_obligacion(obligacion, fecha_corte),
            )
            .final_balance()
            .interest
        )

        intereses_con_tasa_usura = (
            UniversalLiquidationService()
            .liquidar(
                eventos_causacion=eventos,
                pagos=pagos,
                fecha_corte=fecha_corte,
                rate_provider=self._construir_rate_provider_obligacion(
                    obligacion, fecha_corte, tope=tope
                ),
            )
            .final_balance()
            .interest
        )

        exceso = intereses_cobrados - intereses_con_tasa_usura
        return {
            "obligacion": obligacion,
            "exceso": exceso,
            "sancion": exceso * Decimal("2"),
            "tope": tope,
        }

    def _aplicar_sanciones_usura(
        self, resultado: LiquidationResult, ajustes: list[dict], fecha_corte: date
    ) -> LiquidationResult:
        items = list(resultado.items)
        saldo = resultado.final_balance()
        for ajuste in ajustes:
            saldo = PendingDebt(
                principal=saldo.principal,
                interest=saldo.interest - ajuste["sancion"],
                indexation=saldo.indexation,
                costas=saldo.costas,
            )
            items.append(
                LiquidationItem(
                    date=fecha_corte,
                    concept=(
                        f"Sanción por usura (Art. 72 Ley 45/1990) — "
                        f"{ajuste['obligacion'].concepto}: "
                        f"exceso cobrado {ajuste['exceso']} x 2, devuelto doblado al deudor"
                    ),
                    capital_base=saldo.principal,
                    interest_rate=Decimal("0.00"),
                    interest_amount=-ajuste["sancion"],
                    indexation_amount=Decimal("0.00"),
                    payment_amount=Decimal("0.00"),
                    balance=RunningBalance(
                        date=fecha_corte, debt=saldo, event_type="SANCION_USURA"
                    ),
                    rate_source=f"Tope de usura vigente: {ajuste['tope']}% (Ley 45/1990 art. 72)",
                )
            )
        return LiquidationResult(items, renta_liquida=resultado.renta_liquida)

    def _validar_obligacion_comercial(self, obligacion) -> None:
        campos_requeridos = {
            "tasa_efectiva_anual": obligacion.tasa_efectiva_anual,
            "tasa_moratoria_anual": obligacion.tasa_moratoria_anual,
            "fecha_vencimiento": obligacion.fecha_vencimiento,
            "ibc_vigente_anual": obligacion.ibc_vigente_anual,
        }
        for nombre_campo, valor in campos_requeridos.items():
            if valor is None:
                raise ValueError(
                    f"La obligacion comercial '{obligacion.concepto}' necesita el campo "
                    f"'{nombre_campo}' para liquidar."
                )

        if obligacion.fecha_vencimiento < obligacion.fecha_origen:
            raise ValueError(
                f"La obligacion comercial '{obligacion.concepto}' tiene fecha_vencimiento "
                f"({obligacion.fecha_vencimiento}) anterior a fecha_origen "
                f"({obligacion.fecha_origen})."
            )

        # Una tasa pactada por encima del tope de usura ya NO se rechaza aqui (ver
        # respuesta del despacho, docs/despacho/Preguntas-Para-Abogado-Respondidas.md Sprint 2):
        # se liquida
        # igual y la sancion legal (perdida del exceso, doblado) se calcula y resta
        # del saldo en liquidar() -> _calcular_sancion_usura/_aplicar_sanciones_usura.

        # Indexacion IPC (Sprint 43): el XOR real. aplica_indexacion_ipc marcado
        # implica que la obligacion abandona la tasa comercial en favor del modo (b)
        # -- eso solo es valido con pacto expreso en el titulo (ver docstring de la
        # clase). Bloquear aqui, no en tiempo de calculo, evita liquidar con un modo
        # que el titulo no autoriza.
        if obligacion.aplica_indexacion_ipc and not obligacion.pacto_expreso_indexacion:
            raise ValueError(
                f"La obligacion comercial '{obligacion.concepto}' marca 'Aplica indexación "
                f"IPC' sin 'Pacto expreso de indexación en el título': la tasa comercial "
                f"(Art. 884 C.Co.) ya incorpora un componente inflacionario, asi que no se "
                f"puede acumular con IPC salvo que el titulo autorice expresamente el modo "
                f"capital indexado + interés civil puro 6% anual en su lugar."
            )
        if self._modo_ipc_activo(obligacion) and obligacion.tipo.value != "PUNTUAL":
            raise ValueError(
                f"La obligacion comercial '{obligacion.concepto}' tiene el modo de indexación "
                f"IPC (pacto expreso) activo, pero ese modo solo aplica a obligaciones PUNTUAL "
                f"(RECURRENTE no modela un pacto expreso por cuota individual, alcance "
                f"reducido del Sprint 43)."
            )

        # trm_aplicable/trm_fecha_referencia ya NO son obligatorios (Sprint 12,
        # correccion 2026-08-01): por defecto la TRM se consulta en vivo, por fecha,
        # via SFCTRMProvider -- ver docstring de la clase. trm_aplicable sigue siendo
        # una anulacion manual valida si el abogado la aporta, pero debe ser positiva.
        if obligacion.moneda not in (None, "COP") and obligacion.trm_aplicable is not None:
            if obligacion.trm_aplicable <= 0:
                raise ValueError(
                    f"La obligacion comercial '{obligacion.concepto}' tiene 'trm_aplicable' "
                    f"({obligacion.trm_aplicable}) que no es un valor positivo."
                )

        if (
            obligacion.anatocismo_demanda_judicial
            and obligacion.anatocismo_fecha_acuerdo is not None
        ):
            raise ValueError(
                f"La obligacion comercial '{obligacion.concepto}' no puede tener "
                f"'anatocismo_demanda_judicial' y 'anatocismo_fecha_acuerdo' activos a la vez "
                f"(son dos vias habilitantes excluyentes del Art. 886 C.Co.)."
            )

        anatocismo_activo = (
            obligacion.anatocismo_demanda_judicial
            or obligacion.anatocismo_fecha_acuerdo is not None
        )
        if anatocismo_activo and obligacion.tipo.value != "PUNTUAL":
            raise ValueError(
                f"La obligacion comercial '{obligacion.concepto}' tiene anatocismo activo, pero "
                f"el anatocismo solo aplica a obligaciones PUNTUAL (RECURRENTE no modela un "
                f"vencimiento por cuota individual)."
            )

        if obligacion.anatocismo_fecha_acuerdo is not None:
            fecha_minima_acuerdo = obligacion.fecha_vencimiento + timedelta(days=365)
            if obligacion.anatocismo_fecha_acuerdo < fecha_minima_acuerdo:
                raise ValueError(
                    f"La obligacion comercial '{obligacion.concepto}' tiene "
                    f"'anatocismo_fecha_acuerdo' "
                    f"({obligacion.anatocismo_fecha_acuerdo}) que no cumple el año de "
                    f"anterioridad exigido por el Art. 886 C.Co. "
                    f"(debe ser >= {fecha_minima_acuerdo})."
                )

    def _resolver_trm_provider(self, obligacion) -> TRMProvider:
        """`trm_aplicable` (si el abogado lo diligencio) es una anulacion manual
        fija para TODOS los eventos de esa obligacion -- comportamiento anterior
        a este sprint, conservado por compatibilidad. Sin esa anulacion, se usa
        el proveedor en vivo (SFCTRMProvider por defecto), consultado por fecha
        en cada llamada -- ver docstring de la clase."""
        if obligacion.trm_aplicable is not None:
            return ManualTRMProvider(obligacion.trm_aplicable)
        return self._trm_provider_default

    def _valor_en_pesos_en_fecha(self, valor: Decimal, obligacion, fecha: date) -> Decimal:
        return convertir_a_pesos(
            valor=valor,
            moneda=obligacion.moneda,
            provider=self._resolver_trm_provider(obligacion),
            fecha_referencia=fecha,
        )

    def _valor_en_pesos(self, obligacion) -> Decimal:
        return self._valor_en_pesos_en_fecha(obligacion.valor, obligacion, obligacion.fecha_origen)

    def _monto_abono_en_pesos(self, obligacion, abono) -> Decimal:
        """Respuesta del despacho (Sprint 12, correccion 2026-08-01): "eliminar
        la logica de TRM congelada al inicio" -- cada abono se convierte con la
        TRM vigente en SU PROPIA fecha de pago, no con la del origen de la
        obligacion. Para obligaciones en COP (o sin moneda), retorna el monto
        sin tocar -- identico al comportamiento de siempre."""
        return self._valor_en_pesos_en_fecha(abono.monto, obligacion, abono.fecha)

    def _fecha_capitalizacion_anatocismo(self, obligacion) -> date | None:
        if obligacion.anatocismo_demanda_judicial:
            return obligacion.fecha_vencimiento + timedelta(days=365)
        if obligacion.anatocismo_fecha_acuerdo is not None:
            return obligacion.anatocismo_fecha_acuerdo
        return None

    def _eventos_anatocismo(self, obligacion, fecha_corte: date) -> list[Event]:
        fecha_capitalizacion = self._fecha_capitalizacion_anatocismo(obligacion)
        if fecha_capitalizacion is None or fecha_capitalizacion > fecha_corte:
            return []

        eventos: list[Event] = []
        fecha_evento = fecha_capitalizacion
        while fecha_evento <= fecha_corte:
            eventos.append(
                Event(
                    date=fecha_evento,
                    payload={
                        "label": (
                            "Capitalización de intereses (Art. 886 C.Co. — anatocismo comercial)"
                        )
                    },
                    event_type="CAPITALIZACION_INTERESES_ANATOCISMO",
                )
            )
            fecha_evento += timedelta(days=365)
        return eventos

    def _eventos_de_obligacion(
        self, obligacion, fecha_corte: date, ids_con_cuotas_generadas: set | None = None
    ) -> list[Event]:
        valor_pesos = self._valor_en_pesos(obligacion)
        if obligacion.tipo.value == "PUNTUAL":
            eventos = [
                Event(
                    date=obligacion.fecha_origen,
                    payload={"amount": valor_pesos, "label": obligacion.concepto},
                    event_type=obligacion.categoria,
                )
            ]
            # Modo (b) -- IPC + civil 6% (Sprint 43): en vez de la tasa comercial, se
            # indexa el capital por IPC (ver docstring de la clase). Solo llega aqui
            # si _validar_obligacion_comercial ya confirmo el pacto expreso.
            if self._modo_ipc_activo(obligacion):
                eventos.append(
                    self._evento_indexacion_ipc(
                        fecha_causacion=obligacion.fecha_origen,
                        capital=valor_pesos,
                        concepto=obligacion.concepto,
                        fecha_corte=fecha_corte,
                    )
                )
            eventos.extend(self._eventos_anatocismo(obligacion, fecha_corte))
            evento_costas = _evento_costas_procesales(
                obligacion, pretensiones_reconocidas=valor_pesos
            )
            if evento_costas is not None:
                eventos.append(evento_costas)
            return eventos

        # RECURRENTE
        # Sprint 75 Task 3 -- mismo patron y misma razon que
        # CivilFamiliaStrategy._eventos_de_obligacion (ver el comentario extenso
        # de esa clase mas arriba en este archivo): si esta obligacion ya tiene
        # cuotas mensuales reales generadas y persistidas (Obligacion PUNTUAL
        # hijas, generar_cuotas_mensuales), esas cuotas ya vienen incluidas en
        # `obligaciones` como filas independientes -- la obligacion RECURRENTE
        # padre NO debe generar NINGUN evento de capital propio en ese caso,
        # o el capital se duplicaria (una vez via la expansion efimera de
        # FamilyScheduler de abajo, otra vez via cada cuota hija real). El
        # criterio de skip es unicamente la membresia en
        # ids_con_cuotas_generadas (obligacion_padre_id real, ver liquidar()
        # arriba) -- NO depende de tipo_reajuste_anual: ComercialStrategy
        # tambien puede tener cuotas hijas generadas con tipo_reajuste_anual =
        # NINGUNO (Sprint 75 Task 1), asi que exigir reajuste activo ademas de
        # la membresia reintroduciria el mismo bug ya corregido en
        # CivilFamiliaStrategy (ver
        # test_civil_familia_recurrente_sin_reajuste_y_cuotas_generadas_no_duplica_capital).
        if obligacion.id in (ids_con_cuotas_generadas or set()):
            return []

        scheduler = FamilyScheduler()
        scheduler.add_monthly_obligation(
            amount=valor_pesos,
            concept=obligacion.concepto,
            due_day=obligacion.dia_pago,
            category=obligacion.categoria,
        )
        fin = obligacion.fecha_fin or fecha_corte
        return scheduler.generate(start=obligacion.fecha_inicio, end=fin)

    @staticmethod
    def _tasa_diaria_con_tope(forma, porcentaje: Decimal, tope: Decimal | None) -> Rate:
        """Tasa diaria según la forma pactada. `tope` (usura, en % efectivo anual): si la tasa
        equivalente lo supera, se liquida con el tope como efectiva anual."""
        if tope is not None and porcentaje_anual_equivalente(forma, porcentaje) > tope:
            return EffectiveRateConverter.annual_to_daily(tope)
        return tasa_diaria(forma, porcentaje)

    def _construir_rate_provider_obligacion(
        self, obligacion, fecha_corte: date, tope: Decimal | None = None
    ) -> MemoryRateProvider:
        """`tope` (Sprint 2, sancion de usura): si se pasa, recorta ambas tasas
        (remuneratoria y moratoria) a ese tope antes de convertirlas a diarias --
        usado unicamente por _calcular_sancion_usura para la liquidacion sombra de
        referencia ("Intereses_Cobrados_Con_Tasa_Usura"), nunca en la liquidacion
        real que se devuelve al usuario.

        Modo (b) -- IPC + civil 6% (Sprint 43): la tasa comercial pactada
        (remuneratoria/moratoria) NO se usa en absoluto -- se reemplaza por una sola
        tasa civil legal plana (Art. 1617 C.C.) para todo el periodo, sobre el
        capital ya indexado (`usar_suma_unica`, ver liquidar()). `tope` no aplica
        aqui: la sancion de usura ya se salta esta obligacion por completo (ver
        liquidar())."""
        if self._modo_ipc_activo(obligacion):
            return self._rate_provider_tasa_plana(
                obligacion.fecha_origen,
                fecha_corte,
                self._tasa_civil_anual_pct(obligacion.fecha_origen),
                source="Interés civil puro (Art. 1617 C.C.) — pacto expreso de indexación IPC",
                # Sprint 76: interes civil del 6 % -> lineal simple (tasa / 365).
                # Las tasas del Art. 884 (abajo) siguen como efectivas anuales.
                lineal_simple=True,
            )

        tasa_remuneratoria_anual = obligacion.tasa_efectiva_anual
        tasa_moratoria_anual = obligacion.tasa_moratoria_anual

        provider = MemoryRateProvider()
        # Sprint 131, bloque O: se respeta la forma en que se pactó la tasa (por defecto
        # efectiva anual, que es la conversión de siempre).
        forma = getattr(obligacion, "forma_tasa", None)
        forma_normal = normalizar_forma_tasa(forma)
        # El documento imprime la forma usada cuando no es la efectiva anual por defecto.
        sufijo_forma = (
            ""
            if forma_normal is FormaTasa.EFECTIVA_ANUAL
            else " — " + ETIQUETAS_FORMA_TASA[forma_normal]
        )
        tasa_moratoria_diaria = self._tasa_diaria_con_tope(forma, tasa_moratoria_anual, tope)
        if obligacion.tipo.value == "PUNTUAL":
            tasa_remuneratoria_diaria = self._tasa_diaria_con_tope(
                forma, tasa_remuneratoria_anual, tope
            )
            inicio_remuneratorio = obligacion.fecha_origen - timedelta(days=1)
            fin_remuneratorio = min(obligacion.fecha_vencimiento, fecha_corte)
            provider.add_rate_period(
                start=inicio_remuneratorio,
                end=fin_remuneratorio,
                rate=tasa_remuneratoria_diaria,
                source="Tasa remuneratoria pactada (Art. 884 C.Co.)" + sufijo_forma,
            )
            if obligacion.fecha_vencimiento < fecha_corte:
                inicio_moratorio = obligacion.fecha_vencimiento + timedelta(days=1)
                provider.add_rate_period(
                    start=inicio_moratorio,
                    end=fecha_corte,
                    rate=tasa_moratoria_diaria,
                    source="Tasa moratoria pactada (Art. 884 C.Co.)" + sufijo_forma,
                )
        else:
            # RECURRENTE: sin split por cuota individual (alcance reducido, ver spec).
            inicio = obligacion.fecha_inicio - timedelta(days=1)
            provider.add_rate_period(
                start=inicio,
                end=fecha_corte,
                rate=tasa_moratoria_diaria,
                source="Tasa moratoria pactada (Art. 884 C.Co.)" + sufijo_forma,
            )

        return provider
