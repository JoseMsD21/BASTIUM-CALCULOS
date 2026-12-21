"""Estrategia de liquidación del área Laboral.

Parte de `app/services/area_strategy/` (antes un solo archivo; partido por área el 2026-12-08)."""

from datetime import date
from decimal import Decimal

from app.core.formato import formatear_moneda, formatear_porcentaje
from app.domain.obligation.payment import Payment
from app.engine.indexation.historical_index import (
    get_auxilio_transporte_for_year,
    get_smlmv_for_year,
    mensaje_pendiente_certificacion_usura,
)
from app.engine.labor.dismissal_indemnity import DismissalIndemnityCalculator
from app.engine.labor.horas_extra import (
    liquidar_hora_extra_con_porcentaje_manual,
)
from app.engine.labor.incapacidad import IncapacidadCalculator
from app.engine.labor.moratory_indemnity import MoratoryIndemnityCalculator
from app.engine.labor.salario_domestico import (
    TopeAuxilioBase,
    auxilio_transporte_con_alerta,
    calcular_ibc_seguridad_social_domestico,
    salario_diario_a_mensual,
)
from app.engine.labor.salario_integral import calcular_salario_integral
from app.engine.labor.seguridad_social import SeguridadSocialCalculator
from app.engine.liquidation.politica import ALERTA_NO_SUMA_INDEXACION_INTERESES
from app.engine.liquidation.result import LiquidationResult
from app.engine.math.rounding import Rounding
from app.engine.temporal.calendar import CalendarUtils
from app.engine.temporal.schedulers.base import Event
from app.engine.temporal.schedulers.labor import LaborScheduler
from app.services.area_strategy.comun import (
    CATEGORIA_SALARIOS_DEJADOS_DE_PERCIBIR,
    AreaStrategy,
    _evento_costas_procesales,
)
from app.services.motor_universal import UniversalLiquidationService
from app.services.parametro_service import cache_de_liquidacion
from app.services.salarios_dejados_de_percibir import (
    determinar_tipo_reajuste_salarios_dejados_de_percibir,
    generar_eventos_salarios_dejados_de_percibir,
)


class LaboralStrategy(AreaStrategy):
    """
    Area Laboral. Liquidacion final (finiquito) de UN contrato de trabajo por
    expediente: cesantias, intereses a cesantias, prima (junio/diciembre) y
    vacaciones (LaborScheduler), mas la indemnizacion moratoria bifasica del
    Art. 65 CST (MoratoryIndemnityCalculator) si el pago real o la fecha de
    corte quedan despues de la fecha de terminacion del contrato.

    Indexacion IPC (Sprint 43, respuesta del despacho -- condicional, excluyente
    con la indemnizacion moratoria del Art. 65 CST sobre el mismo rubro/periodo):
    el conteo de 360 dias (arriba) cuantifica la base temporal de las prestaciones;
    IPC actualiza ese valor resultante por perdida de poder adquisitivo -- son
    complementarios en concepto, pero el despacho exige elegir uno u otro, nunca
    los dos a la vez sobre el mismo saldo:
      - `aplica_indexacion_ipc` marcado + SIN mora (buena fe probada, excepcion 1
        del despacho): se indexa `monto_prestaciones` por IPC desde `fecha_fin`
        (cuando las prestaciones se hacen exigibles) hasta la fecha de corte.
      - `aplica_indexacion_ipc` marcado + CON mora: la indemnizacion moratoria del
        Art. 65 CST prevalece (via legal especifica, mas gravosa que IPC) y el IPC
        NO se aplica -- se agrega una alerta NO bloqueante "Doble Actualización
        Prohibida" a `LiquidationResult.alertas` en vez de bloquear la liquidacion
        (mismo mecanismo del Sprint 36, ver `_agregar_alerta`).
      - `aplica_indexacion_ipc` sin marcar: comportamiento identico a antes de este
        sprint (sin IPC, la mora se resuelve exclusivamente via SANCION_MORATORIA).

    Excepcion 2 del despacho (reliquidaciones pensionales, traer el IBL a valor
    presente) queda documentada como limitacion conocida, NO implementada: revisando
    `app/engine/labor/ibl.py` (Sprint 17), `calcular_ibl` ya indexa por IPC cada
    salario historico, pero es una funcion de calculo aislada, nunca conectada a
    `AreaRegistry`/`LiquidationResult` -- no existe hoy un concepto de "reliquidacion"
    como operacion de liquidar() distinta de una liquidacion normal sobre la que
    enganchar esta excepcion sin construir esa infraestructura desde cero (fuera de
    alcance de este sprint, ver "Alcance explícitamente excluido").

    Seguridad social (cotizaciones IBC, pension, salud, ARL, FSP) es opt-in
    via el flag `incluir_seguridad_social` de la obligacion (requiere ademas
    `nivel_riesgo_arl`, I-V) -- ver docs/plan/Pendientes.md, Sprint 16, y
    docs/historico/superpowers/specs/2026-07-18-area-laboral-design.md.

    Salarios y prestaciones dejadas de percibir (Sprint 93, categoria
    `SALARIOS_DEJADOS_DE_PERCIBIR`, ver `app.core.constants.CATEGORIAS_LABORAL`):
    submodo enteramente distinto del finiquito de arriba, para reconstruir el
    salario + las 4 prestaciones estatutarias que un trabajador habria
    devengado durante un periodo en que NO estuvo contratado (reintegro por
    despido declarado nulo, "salarios caidos"), año calendario por año
    calendario, con el salario reajustado el 1 de enero de cada año por IPC o
    SMMLV. `liquidar()` desvia a `_liquidar_salarios_dejados_de_percibir` para
    esta categoria ANTES de llegar a la logica de finiquito de abajo (que no
    aplica: no hay "fecha de terminacion" ni mora del Art. 65 CST sobre un
    contrato que nunca estuvo vigente en ese periodo).

    Decision de diseno (sin necesitar confirmacion del despacho, ver
    docs/plan/Pendientes.md Sprint 93): esta categoria nueva coexiste con
    `LIQUIDACION_CONTRATO_LABORAL` sin romper el invariante "1 obligacion = 1
    contrato" del Sprint 3 -- una obligacion `SALARIOS_DEJADOS_DE_PERCIBIR` no
    representa un contrato, representa la reconstruccion de un periodo SIN
    contrato, asi que modelarla como una obligacion propia (RECURRENTE, con
    `fecha_inicio`/`fecha_fin` marcando el periodo completo, en vez de una
    serie de "cuotas" mensuales reales como Civil/Familia) es coherente con lo
    que el dato representa, no una excepcion al invariante. `_validar_
    obligacion_laboral` reabre `TipoObligacion.RECURRENTE` (que el Sprint 75
    dejo bloqueado con ValueError para toda el area) EXCLUSIVAMENTE para esta
    categoria, y bloquea a proposito `despido_injustificado`/
    `incluir_seguridad_social` en ella (conceptos de finiquito que no aplican
    a un periodo sin contrato vigente -- fuera de alcance de este sprint, no
    un olvido).

    Horas extra (Sprint 95, conexion a la UI): filas `HoraExtraLaboral`
    (tabla `horas_extra_laborales`, hija de la obligacion, mismo patron que
    `descuentos_laborales`) -- NO una categoria nueva, porque el area liquida
    una sola obligacion por expediente. Cada fila genera un evento de capital
    HORAS_EXTRA (rubro propio en resultados y PDF/Word) con el factor del
    motor `app/engine/labor/horas_extra.py` vigente en su fecha de causacion
    (ver `_eventos_horas_extra`). Su promedio mensual entra en la base de
    cesantias, intereses, prima e indemnizaciones (Arts. 64 y 65 CST) y no en
    vacaciones (respuesta del despacho del 27/11/2026, Sprint 121 P1; ver
    `_promedio_mensual_horas_extra`). Solo en `LIQUIDACION_CONTRATO_LABORAL`.
    """

    soporta_indexacion_ipc = True

    @cache_de_liquidacion()
    def liquidar(self, obligaciones: list, abonos: list, fecha_corte: date) -> LiquidationResult:
        if not obligaciones:
            raise ValueError("Un expediente necesita al menos una obligacion para liquidar.")
        if len(obligaciones) != 1:
            raise ValueError(
                "El area Laboral liquida un solo contrato (una obligacion) por expediente."
            )

        obligacion = obligaciones[0]
        self._resolver_valor_pactado(obligacion)
        self._validar_obligacion_laboral(obligacion)

        # Sprint 93: SALARIOS_DEJADOS_DE_PERCIBIR se desvia por completo antes
        # de la logica de finiquito de abajo -- ver el docstring de la clase
        # (arriba) para el porque. Bloqueada explicitamente por
        # `_validar_obligacion_laboral`: `despido_injustificado`,
        # `incluir_seguridad_social` (asi que tampoco hay eventos_laborales/
        # incapacidades que procesar) y toda la mora del Art. 65 CST (no hay
        # "fecha de terminacion" de un contrato que nunca estuvo vigente en
        # este periodo).
        if obligacion.categoria == CATEGORIA_SALARIOS_DEJADOS_DE_PERCIBIR:
            return self._liquidar_salarios_dejados_de_percibir(obligacion, abonos, fecha_corte)

        # dias_trabajados (calendario real, resta simple, SIN +1): sigue
        # alimentando la seguridad social/incapacidades mas abajo en este
        # metodo -- fuera de alcance del Sprint 30 (la confirmacion del
        # despacho de conteo inclusivo aplico especificamente a prestaciones
        # sociales, no se extendio a cotizaciones de seguridad social en
        # este sprint).
        dias_trabajados = (obligacion.fecha_fin - obligacion.fecha_inicio).days
        auxilio_transporte, alerta_auxilio = self._auxilio_transporte_domestico(obligacion)
        promedio_horas_extra = self._promedio_mensual_horas_extra(obligacion)
        eventos, monto_prestaciones = self._eventos_prestaciones_sociales(
            obligacion, auxilio_transporte, promedio_horas_extra
        )

        alertas_seguridad_social: tuple[str, ...] = ()
        if obligacion.incluir_seguridad_social:
            alertas_seguridad_social = self._eventos_seguridad_social(
                obligacion, dias_trabajados, eventos
            )

        # fecha_pago_total (si existe) es cuando realmente se extinguio la
        # deuda; nunca puede ser posterior a fecha_corte para efectos de este
        # reporte -- si el pago real fue despues del corte elegido, la mora
        # se calcula solo hasta el corte (foto historica), no hasta el pago.
        hay_mora, alerta_mora_no_calculada = self._eventos_mora_articulo_65(
            obligacion, fecha_corte, monto_prestaciones, eventos, promedio_horas_extra
        )

        # Indemnizacion por despido injustificado, Art. 64 CST (Sprint 92) --
        # concepto legal distinto de la moratoria de arriba (Art. 65 CST):
        # compensa la terminacion sin justa causa, no la mora en el pago de
        # prestaciones ya causadas. Deliberadamente independiente del bloque
        # de mora de arriba (ninguno excluye al otro): el despacho confirmo
        # que ambos son compatibles y pueden coexistir en el mismo expediente
        # (ver docs/despacho/Preguntas-Para-Abogado-Abiertas.md, Sprint 92), asi que el
        # evento se agrega solo si `despido_injustificado` esta marcado, sin
        # depender de `hay_mora`.
        self._eventos_despido_injustificado(obligacion, eventos, promedio_horas_extra)

        # Horas extra HED/HEN/HEFD/HEFN (Sprint 95, conexion a la UI): rubro
        # propio (evento HORAS_EXTRA). Desde el Sprint 131 (bloque F) su
        # promedio mensual ya entro arriba en la base de cesantias, prima y
        # indemnizaciones; no entra en vacaciones, indexacion IPC ni costas.
        self._eventos_horas_extra(obligacion, eventos)

        # Indexacion IPC (Sprint 43): ver docstring de la clase. Solo se agrega el
        # evento de indexacion cuando NO hay mora (excepcion 1, buena fe probada) --
        # si hay mora, la moratoria prevalece y se registra una alerta no bloqueante
        # despues de liquidar (ver mas abajo, necesita el LiquidationResult final).
        aplica_ipc_sin_mora = (
            obligacion.aplica_indexacion_ipc
            and not hay_mora
            and monto_prestaciones > Decimal("0.00")
        )
        if aplica_ipc_sin_mora:
            eventos.append(
                self._evento_indexacion_ipc(
                    fecha_causacion=obligacion.fecha_fin,
                    capital=monto_prestaciones,
                    concepto="Prestaciones sociales",
                    fecha_corte=fecha_corte,
                )
            )

        # Descuentos del empleador (Sprint 44, punto 3): se inyectan como
        # eventos PAYMENT mas -- mismo mecanismo de pagos/allocation que ya
        # usan los abonos (AllocationEngine.allocate, via LiquidationCore),
        # no uno nuevo. `es_legal` es solo metadata descriptiva para que el
        # reporte distinga un descuento autorizado de uno que no lo fue (la
        # etiqueta queda en el concepto de la fila); matematicamente ambos
        # reducen el neto adeudado exactamente igual.
        self._eventos_descuentos_empleador(obligacion, eventos)

        pagos = [
            Payment(date=abono.fecha, amount=abono.monto, reference=abono.referencia or "")
            for abono in abonos
        ]

        service = UniversalLiquidationService()
        resultado = service.liquidar(
            eventos_causacion=eventos,
            pagos=pagos,
            fecha_corte=fecha_corte,
        )
        # Sin rate_provider: la tasa diaria generica de UniversalLiquidationService
        # queda en 0 por defecto. Toda la mora del area Laboral ya esta resuelta
        # en el evento SANCION_MORATORIA -- pasar un rate_provider aqui
        # duplicaria el castigo por mora.

        if obligacion.aplica_indexacion_ipc and hay_mora:
            resultado = self._agregar_alerta(
                resultado,
                "Doble Actualización Prohibida: hay indemnización moratoria (Art. 65 CST) "
                "vigente sobre las prestaciones sociales de este contrato -- la indexación "
                "IPC no se aplicó sobre el mismo rubro/periodo (la moratoria prevalece).",
            )
            resultado = self._agregar_alerta(resultado, ALERTA_NO_SUMA_INDEXACION_INTERESES)
        if alerta_mora_no_calculada is not None:
            resultado = self._agregar_alerta(resultado, alerta_mora_no_calculada)
        if alerta_auxilio is not None:
            resultado = self._agregar_alerta(resultado, alerta_auxilio)
        if getattr(obligacion, "salario_integral", False):
            # Sprint 131, bloque N: solo verifica el piso de 13 SMMLV (CST art. 132) del año
            # de terminacion; no cambia ninguna cifra de la liquidacion.
            for alerta_integral in calcular_salario_integral(
                obligacion.valor, get_smlmv_for_year(obligacion.fecha_fin.year)
            ).alertas:
                resultado = self._agregar_alerta(resultado, alerta_integral)
        for alerta_cotizacion in alertas_seguridad_social:
            resultado = self._agregar_alerta(resultado, alerta_cotizacion)
        if promedio_horas_extra > Decimal("0.00"):
            resultado = self._agregar_alerta(
                resultado, "Vacaciones liquidadas sin horas extra (CST, art. 192, num. 1)."
            )
        return resultado

    def _resolver_valor_pactado(self, obligacion) -> None:
        """Sprint 44/96: `obligacion.valor` digitado a mano se descarta y se
        resuelve en memoria (nunca se persiste aqui -- eso lo hace el
        formulario al guardar), para que la liquidacion siempre use el dato
        mas actualizado.

        es_smmlv (Sprint 44, punto 1): se resuelve desde el SMLMV vigente del
        año de origen del contrato, incluso si se corrigio despues de que la
        obligacion se guardo.

        salario_diario/dias_laborados_semana (Sprint 96): mismo patron que
        es_smmlv arriba, pero para trabajo domestico por dias/jornada
        parcial -- se resuelve desde el salario pactado por dia via
        salario_diario_a_mensual. Respuesta del despacho (22/08/2026): "no
        existe diferencia algebraica en las formulas de liquidacion tras la
        Ley 1788" -- se reutiliza LaborScheduler sin cambios, solo con esta
        base convertida.
        """
        if obligacion.es_smmlv:
            obligacion.valor = get_smlmv_for_year(obligacion.fecha_origen.year)
        if obligacion.salario_diario is not None and obligacion.dias_laborados_semana is not None:
            obligacion.valor = salario_diario_a_mensual(
                obligacion.salario_diario, obligacion.dias_laborados_semana
            )

    def _auxilio_transporte_domestico(self, obligacion) -> tuple[Decimal, str | None]:
        """Auxilio de transporte mensual proporcional de un contrato de
        trabajo domestico por dias (Sprint 96, seguimiento) -- retorna
        `(auxilio, alerta)`. Respuesta del despacho (23/08/2026): "Aplica para
        salarios de hasta 2 SMMLV. Para trabajo domestico por dias o jornadas
        fraccionadas, se liquida estricta y proporcionalmente a los dias
        efectivamente laborados en el mes (Auxilio_Mensual / 30) *
        Dias_Trabajados. Ademas, este auxilio forma parte obligatoria de la
        base de liquidacion para cesantias y prima de servicios."

        - Solo cuando `salario_diario`/`dias_laborados_semana` estan poblados
          (la respuesta se limito al trabajo domestico por dias); el resto de
          contratos Laborales no cambia (auxilio 0).
        - Auxilio mensual y SMMLV del tope: los del año de `fecha_fin` (mismo
          criterio que el piso de IBC de seguridad social de este contrato).
        - Tope: `obligacion.valor` ya resuelto por `_resolver_valor_pactado`
          (salario mensual equivalente via `salario_diario_a_mensual`).
        - Sin AUXILIO_TRANSPORTE configurado para ese año: auxilio 0 y alerta
          NO bloqueante (no se inventa un valor ni se tumba la liquidacion).
        """
        por_dias = obligacion.salario_diario is not None and (
            obligacion.dias_laborados_semana is not None
        )
        anio = obligacion.fecha_fin.year
        try:
            auxilio_mensual = get_auxilio_transporte_for_year(anio)
        except ValueError as error:
            return Decimal("0.00"), (
                f"Auxilio de transporte no incluido en la base de cesantías y prima: {error} "
                "Agréguelo en Configuración > Parámetros legales (AUXILIO_TRANSPORTE)."
            )
        return auxilio_transporte_con_alerta(
            auxilio_mensual=auxilio_mensual,
            dias_laborados_semana=obligacion.dias_laborados_semana if por_dias else 7,
            salario_mensual_equivalente=obligacion.valor,
            smmlv_mensual=get_smlmv_for_year(anio),
            salario_tiempo_completo=(
                obligacion.salario_diario * Decimal("30") if por_dias else obligacion.valor
            ),
            tope_base=TopeAuxilioBase(
                getattr(obligacion, "tope_auxilio_base", None)
                or TopeAuxilioBase.DEVENGADO_MES.value
            ),
        )

    def _promedio_mensual_horas_extra(self, obligacion) -> Decimal:
        """Promedio mensual de horas extra y recargos del contrato (Sprint 131,
        bloque F). Respuesta del despacho (27/11/2026, Sprint 121 P1): entra en
        la base de cesantias, prima e indemnizaciones, sin indicador de
        habitualidad (si el valor existe en el periodo, entra); no entra en
        vacaciones. Como todas las prestaciones se liquidan en el finiquito, el
        periodo es el del contrato: total de las horas extra dividido entre los
        meses comerciales (dias de prestaciones / 30). 0 si no hay horas extra
        o el contrato no tiene dias."""
        if not obligacion.horas_extra_laborales:
            return Decimal("0.00")
        dias = CalendarUtils.dias_comerciales_360(obligacion.fecha_inicio, obligacion.fecha_fin)
        if dias <= 0:
            return Decimal("0.00")
        total = sum(
            (
                liquidar_hora_extra_con_porcentaje_manual(
                    h.concepto,
                    h.numero_horas,
                    h.valor_hora,
                    h.fecha_causacion,
                    h.porcentaje_manual,
                )[0]
                for h in obligacion.horas_extra_laborales
            ),
            Decimal("0.00"),
        )
        return Rounding.money(total * Decimal("30") / Decimal(dias))

    def _eventos_prestaciones_sociales(
        self,
        obligacion,
        auxilio_transporte: Decimal = Decimal("0.00"),
        horas_extra_promedio: Decimal = Decimal("0.00"),
    ) -> tuple[list, Decimal]:
        """Genera los eventos de capital de las 4 prestaciones estatutarias
        (cesantias/intereses/prima/vacaciones) via LaborScheduler mas costas
        procesales, si aplican. `auxilio_transporte` (Sprint 96, seguimiento)
        entra solo en la base de cesantias y prima -- ver LaborScheduler.

        dias_trabajados_prestaciones (Sprint 30, corregido 2026-08-03):
        conteo inclusivo (+1) sobre base comercial de 360 dias (12 meses de
        30 dias) -- confirmado por el despacho para cesantias/intereses/
        prima/vacaciones (docs/despacho/Preguntas-Para-Abogado-Respondidas.md, Sprint 3).
        NO es el mismo valor que `dias_trabajados` (calendario real) que usa
        seguridad social.
        """
        dias_trabajados_prestaciones = CalendarUtils.dias_comerciales_360(
            obligacion.fecha_inicio, obligacion.fecha_fin
        )
        eventos = LaborScheduler(
            salario_base=obligacion.valor,
            dias_trabajados=dias_trabajados_prestaciones,
            fecha_liquidacion=obligacion.fecha_fin,
            auxilio_transporte=auxilio_transporte,
            horas_extra_promedio=horas_extra_promedio,
        ).generate()

        monto_prestaciones = sum((e.payload["amount"] for e in eventos), Decimal("0.00"))

        evento_costas = _evento_costas_procesales(
            obligacion, pretensiones_reconocidas=monto_prestaciones
        )
        if evento_costas is not None:
            eventos.append(evento_costas)

        return eventos, monto_prestaciones

    def _eventos_seguridad_social(
        self, obligacion, dias_trabajados: int, eventos: list
    ) -> tuple[str, ...]:
        """Cotizaciones IBC (pension, salud, ARL, FSP) e incapacidades --
        opt-in via `obligacion.incluir_seguridad_social` (ver
        docs/plan/Pendientes.md, Sprint 16, y
        docs/historico/superpowers/specs/2026-07-18-area-laboral-design.md). Muta
        `eventos` directamente en vez de retornar una lista nueva; retorna las alertas de
        las cotizaciones (p. ej. dias anteriores a 2003 sin tarifa verificada). Pension y
        salud usan la tarifa del año de cada dia (Sprint 131, bloque F, parte 8).
        """
        dias_suspension = sum(
            (evento.fecha_fin - evento.fecha_inicio).days
            for evento in obligacion.eventos_laborales
            if evento.tipo.value == "SUSPENSION"
        )
        # IBC_Seguridad_Social = max(salario_proporcional, 1 SMMLV) --
        # solo para trabajo domestico por dias/jornada parcial (Sprint
        # 96, respuesta del despacho 22/08/2026): la cotizacion a
        # seguridad social nunca puede basarse en un IBC menor a 1 SMMLV,
        # aunque el salario proporcional real si sea menor. NO se aplica
        # este piso a las prestaciones sociales de arriba (cesantias/
        # prima/vacaciones), que siguen usando el salario proporcional
        # real -- ni al resto de contratos Laborales (salario_diario
        # None), fuera del alcance de esta respuesta.
        base_seguridad_social = obligacion.valor
        if obligacion.salario_diario is not None:
            base_seguridad_social = calcular_ibc_seguridad_social_domestico(
                salario_proporcional=obligacion.valor,
                smmlv_mensual=get_smlmv_for_year(obligacion.fecha_fin.year),
            )
        cotizaciones = SeguridadSocialCalculator.calcular(
            salario_base=base_seguridad_social,
            dias_trabajados=dias_trabajados,
            dias_suspension=dias_suspension,
            nivel_riesgo_arl=obligacion.nivel_riesgo_arl,
            fecha_referencia=obligacion.fecha_fin,
            fecha_inicio=obligacion.fecha_inicio,
        )
        for concepto, monto, etiqueta in [
            (
                "COTIZACION_PENSION",
                cotizaciones.monto_pension,
                "Cotizacion Pension (seguridad social no pagada)",
            ),
            (
                "COTIZACION_SALUD",
                cotizaciones.monto_salud,
                "Cotizacion Salud (seguridad social no pagada)",
            ),
            (
                "COTIZACION_ARL",
                cotizaciones.monto_arl,
                "Cotizacion ARL (seguridad social no pagada)",
            ),
            (
                "COTIZACION_FSP",
                cotizaciones.monto_fsp,
                "Cotizacion FSP (Fondo de Solidaridad Pensional)",
            ),
        ]:
            if monto > Decimal("0.00"):
                eventos.append(
                    Event(
                        date=obligacion.fecha_fin,
                        payload={"amount": monto, "label": etiqueta},
                        event_type=concepto,
                    )
                )

        for evento in obligacion.eventos_laborales:
            if evento.tipo.value == "SUSPENSION":
                eventos.append(
                    Event(
                        date=evento.fecha_fin,
                        payload={
                            "amount": Decimal("0.00"),
                            "label": (
                                f"Suspension ({evento.motivo_suspension.value}) "
                                f"{evento.fecha_inicio}-{evento.fecha_fin}: no causa ARL"
                            ),
                        },
                        event_type="SUSPENSION_INFORMATIVA",
                    )
                )
            else:
                dias_incapacidad = (evento.fecha_fin - evento.fecha_inicio).days
                desglose = IncapacidadCalculator.calcular(
                    tipo=evento.tipo,
                    ibc_mensual=cotizaciones.ibc_mensual,
                    dias_incapacidad=dias_incapacidad,
                    smmlv_mensual=get_smlmv_for_year(evento.fecha_fin.year),
                )
                for tramo in desglose.tramos:
                    es_empleador = tramo.pagador == "EMPLEADOR"
                    eventos.append(
                        Event(
                            date=evento.fecha_fin,
                            payload={
                                "amount": tramo.monto if es_empleador else Decimal("0.00"),
                                "label": (
                                    f"Incapacidad {evento.tipo.value} dias {tramo.dias} - "
                                    f"{tramo.pagador} "
                                    f"({formatear_porcentaje(tramo.porcentaje * 100)}): "
                                    f"{formatear_moneda(tramo.monto)}"
                                ),
                            },
                            event_type="INCAPACIDAD_EMPLEADOR"
                            if es_empleador
                            else "INCAPACIDAD_INFORMATIVA",
                        )
                    )
        return cotizaciones.alertas

    def _eventos_mora_articulo_65(
        self,
        obligacion,
        fecha_corte: date,
        monto_prestaciones: Decimal,
        eventos: list,
        horas_extra_promedio: Decimal = Decimal("0.00"),
    ) -> tuple[bool, str | None]:
        """Indemnizacion moratoria Art. 65 CST -- muta `eventos` y retorna
        `(hay_mora, alerta_mora_no_calculada)`. `hay_mora` es lo que el resto
        de `liquidar()` necesita para la exclusion mutua con la indexacion
        IPC (ver docstring de la clase). `alerta_mora_no_calculada` no es
        None cuando la tabla de usura (parametros_legales) no cubre toda la
        fase 2 hasta `fecha_referencia_mora` (Sprint 110) -- el llamador debe
        agregarlo como alerta no bloqueante al `LiquidationResult` final.

        Sprint 110 (respuesta del despacho, 26/08/2026: "NUNCA extrapolar.
        Opcion (b)"): la indemnizacion SI se liquida -- fase 1 completa y fase
        2 solo hasta el ultimo dia con tasa de usura certificada
        (MoratoryIndemnityCalculator ya corta ahi); el interes posterior queda
        "Pendiente de Certificación Oficial" con alerta. Solo si la tabla
        tiene un vacio interno (un mes intermedio sin cargar, no un simple
        retraso en la certificacion) el calculador sigue lanzando ValueError,
        y entonces se omite el rubro con la alerta de configuracion incompleta.
        """
        if obligacion.fecha_pago_total is not None:
            fecha_referencia_mora = min(obligacion.fecha_pago_total, fecha_corte)
        else:
            fecha_referencia_mora = fecha_corte

        hay_mora = False
        alerta_mora_no_calculada = None
        if fecha_referencia_mora > obligacion.fecha_fin:
            monto_adeudado = monto_prestaciones
            # Sprint 110: defensa en profundidad -- con el corte en el ultimo
            # dia certificado (ver docstring) esto solo lanza si la tabla de
            # usura tiene un vacio interno; nunca debe tumbar la liquidacion
            # completa (mismo patron de app/views/concurrency.py, Sprint 26).
            try:
                mora = MoratoryIndemnityCalculator.calcular(
                    salario_mensual=obligacion.valor + horas_extra_promedio,
                    monto_adeudado=monto_adeudado,
                    fecha_terminacion=obligacion.fecha_fin,
                    fecha_pago_o_corte=fecha_referencia_mora,
                )
            except ValueError as error:
                alerta_mora_no_calculada = (
                    "Indemnización moratoria (Art. 65 CST) no se pudo calcular "
                    f"completamente: {error} Completar la tabla de tasas de usura "
                    "certificadas (Configuración → parámetros legales, "
                    "USURA_CONSUMO_ORDINARIO/IBC_CONSUMO_ORDINARIO)."
                )
            else:
                if mora.ultima_fecha_usura_certificada is not None:
                    alerta_mora_no_calculada = mensaje_pendiente_certificacion_usura(
                        "Indemnización moratoria (Art. 65 CST), fase 2 (intereses a la "
                        f"tasa de usura, {mora.dias_fase2_pendientes_certificacion} días "
                        "sin tasa certificada)",
                        mora.ultima_fecha_usura_certificada,
                    )
                if mora.total > Decimal("0.00"):
                    hay_mora = True
                    eventos.append(
                        Event(
                            date=fecha_referencia_mora,
                            payload={
                                "amount": mora.total,
                                "label": "Indemnizacion moratoria Art. 65 CST",
                            },
                            event_type="SANCION_MORATORIA",
                        )
                    )
        return hay_mora, alerta_mora_no_calculada

    def _eventos_despido_injustificado(
        self, obligacion, eventos: list, horas_extra_promedio: Decimal = Decimal("0.00")
    ) -> None:
        """Indemnizacion por despido injustificado, Art. 64 CST (Sprint 92).
        Muta `eventos` directamente; no-op si `despido_injustificado` no esta
        marcado.
        """
        if obligacion.despido_injustificado:
            indemnizacion_despido = DismissalIndemnityCalculator.calcular(
                tipo_contrato=obligacion.tipo_contrato_laboral,
                salario_mensual=obligacion.valor + horas_extra_promedio,
                fecha_ingreso=obligacion.fecha_inicio,
                fecha_terminacion=obligacion.fecha_fin,
                despido_injustificado=True,
                smlmv_mensual=get_smlmv_for_year(obligacion.fecha_fin.year),
                fecha_fin_pactada=obligacion.fecha_fin_pactada,
            )
            if indemnizacion_despido.total > Decimal("0.00"):
                eventos.append(
                    Event(
                        date=obligacion.fecha_fin,
                        payload={
                            "amount": indemnizacion_despido.total,
                            "label": (
                                "Indemnizacion por despido injustificado Art. 64 CST "
                                f"({indemnizacion_despido.regimen}, "
                                f"{indemnizacion_despido.dias_indemnizacion} dias)"
                            ),
                        },
                        event_type="INDEMNIZACION_DESPIDO",
                    )
                )

    def _eventos_horas_extra(self, obligacion, eventos: list) -> None:
        """Horas extra registradas en el contrato (Sprint 95, conexion a la
        UI, tabla `horas_extra_laborales`). Cada fila genera un evento de
        capital HORAS_EXTRA en su fecha de causacion con
        `horas x valor_hora x factor`, donde el factor lo resuelve
        `liquidar_hora_extra_con_porcentaje_manual` segun la fecha (HED 1,25;
        HEN 1,75; HEFD/HEFN por recargo festivo vigente: 2,00/2,50 hasta el
        30/06/2025 y los tramos de la Ley 2466/2025 despues). Muta `eventos`.
        """
        for hora_extra in sorted(
            obligacion.horas_extra_laborales, key=lambda h: h.fecha_causacion
        ):
            monto, factor = liquidar_hora_extra_con_porcentaje_manual(
                hora_extra.concepto,
                hora_extra.numero_horas,
                hora_extra.valor_hora,
                hora_extra.fecha_causacion,
                hora_extra.porcentaje_manual,
            )
            etiqueta = (
                f"Horas extra {hora_extra.concepto} "
                f"({Decimal(hora_extra.numero_horas).normalize():f} h x valor hora "
                f"{formatear_moneda(hora_extra.valor_hora)} x "
                f"factor {factor.normalize():f}"
            )
            etiqueta += f", causadas el {hora_extra.fecha_causacion:%d/%m/%Y})"
            eventos.append(
                Event(
                    date=hora_extra.fecha_causacion,
                    payload={"amount": monto, "label": etiqueta},
                    event_type="HORAS_EXTRA",
                )
            )

    def _eventos_descuentos_empleador(self, obligacion, eventos: list) -> None:
        """Descuentos del empleador (Sprint 44, punto 3): se inyectan como
        eventos PAYMENT mas -- mismo mecanismo de pagos/allocation que ya
        usan los abonos. `es_legal` es solo metadata descriptiva.
        """
        for descuento in obligacion.descuentos_laborales:
            calificacion = "legal" if descuento.es_legal else "ilegal"
            etiqueta = f"Descuento del empleador ({calificacion})"
            if descuento.motivo:
                etiqueta += f": {descuento.motivo}"
            eventos.append(
                Event(
                    date=descuento.fecha,
                    payload={"amount": descuento.monto, "label": etiqueta},
                    event_type="PAYMENT",
                )
            )

    def _liquidar_salarios_dejados_de_percibir(
        self, obligacion, abonos: list, fecha_corte: date
    ) -> LiquidationResult:
        """Sprint 93. `obligacion` ya paso `_validar_obligacion_laboral` (tipo
        RECURRENTE, fecha_inicio/fecha_fin pobladas, sin despido_injustificado
        ni incluir_seguridad_social) cuando `liquidar()` desvia aqui. Genera
        los eventos de capital (SALARIO_DEJADO_DE_PERCIBIR + las 4
        prestaciones, un bloque por año calendario) via
        `generar_eventos_salarios_dejados_de_percibir` -- ese modulo hace todo
        el trabajo de dominio (bloques anuales, reajuste IPC/SMMLV, divisores
        360/720); esta funcion solo lo conecta con costas procesales/abonos y
        el motor de liquidacion consolidado, igual patron que el resto de
        AreaStrategy.

        Sin rate_provider (igual que el finiquito de arriba): no hay mora del
        Art. 65 CST sobre un periodo sin contrato vigente, asi que la tasa
        diaria generica de UniversalLiquidationService se queda en 0 -- el
        "GRAN TOTAL" es la suma de los eventos de capital, reducida solo por
        los abonos que se hayan registrado.
        """
        eventos = generar_eventos_salarios_dejados_de_percibir(
            salario_inicial=obligacion.valor,
            fecha_inicio=obligacion.fecha_inicio,
            fecha_fin=obligacion.fecha_fin,
            tipo_reajuste=obligacion.tipo_reajuste_anual,
        )

        gran_total = sum((e.payload["amount"] for e in eventos), Decimal("0.00"))
        evento_costas = _evento_costas_procesales(obligacion, pretensiones_reconocidas=gran_total)
        if evento_costas is not None:
            eventos.append(evento_costas)

        pagos = [
            Payment(date=abono.fecha, amount=abono.monto, reference=abono.referencia or "")
            for abono in abonos
        ]
        service = UniversalLiquidationService()
        return service.liquidar(
            eventos_causacion=eventos,
            pagos=pagos,
            fecha_corte=fecha_corte,
        )

    def _validar_obligacion_laboral(self, obligacion) -> None:
        es_salarios_dejados = obligacion.categoria == CATEGORIA_SALARIOS_DEJADOS_DE_PERCIBIR
        if es_salarios_dejados:
            if obligacion.tipo.value != "RECURRENTE":
                raise ValueError(
                    "La categoria 'Salarios y prestaciones dejadas de percibir' debe ser "
                    "RECURRENTE -- representa un periodo entero sin contrato vigente "
                    "(fecha_inicio/fecha_fin del periodo), no un hecho puntual."
                )
            if obligacion.despido_injustificado or obligacion.incluir_seguridad_social:
                raise ValueError(
                    "La categoria 'Salarios y prestaciones dejadas de percibir' no admite "
                    "indemnizacion por despido injustificado ni cotizaciones de seguridad "
                    "social (Sprint 93, fuera de alcance) -- desmarcar esas casillas."
                )
            if obligacion.horas_extra_laborales:
                raise ValueError(
                    "La categoria 'Salarios y prestaciones dejadas de percibir' no admite "
                    "horas extra (no hubo contrato vigente en ese periodo) -- registrelas "
                    "en la obligacion 'Liquidacion de contrato laboral'."
                )
        elif obligacion.tipo.value != "PUNTUAL":
            raise ValueError(
                "El area Laboral solo admite obligaciones de tipo PUNTUAL "
                "(un contrato completo); RECURRENTE no aplica a prestaciones sociales."
            )
        if obligacion.valor is None or obligacion.valor <= Decimal("0.00"):
            raise ValueError("El salario base de la obligacion laboral debe ser mayor que cero.")
        if obligacion.fecha_inicio is None or obligacion.fecha_fin is None:
            raise ValueError(
                "La obligacion laboral necesita 'fecha_inicio' y 'fecha_fin' del contrato."
            )
        if obligacion.fecha_fin <= obligacion.fecha_inicio:
            raise ValueError(
                f"La fecha de terminacion ({obligacion.fecha_fin}) debe ser posterior a la "
                f"fecha de inicio del contrato ({obligacion.fecha_inicio})."
            )
        if es_salarios_dejados:
            # La eleccion del indice de reajuste NO es discrecional del
            # abogado (respuesta del despacho, Sprint 93, 22/08/2026): se
            # deriva del salario base y el año de causacion.
            tipo_esperado = determinar_tipo_reajuste_salarios_dejados_de_percibir(
                salario_base=obligacion.valor,
                anio_causacion=obligacion.fecha_inicio.year,
            )
            if obligacion.tipo_reajuste_anual != tipo_esperado:
                raise ValueError(
                    "El indice de reajuste para 'Salarios y prestaciones dejadas de percibir' "
                    "no es discrecional (respuesta del despacho, Sprint 93): para este salario "
                    f"base y año de causacion corresponde {tipo_esperado.value}, no "
                    f"{obligacion.tipo_reajuste_anual.value}."
                )
        if obligacion.pagada and obligacion.fecha_pago_total is None:
            raise ValueError("Una obligacion marcada como pagada debe tener 'fecha_pago_total'.")
        if obligacion.incluir_seguridad_social and not obligacion.nivel_riesgo_arl:
            raise ValueError(
                "Si se incluyen cotizaciones de seguridad social, 'nivel_riesgo_arl' "
                "(I-V) es obligatorio."
            )
        # despido_injustificado/tipo_contrato_laboral/fecha_fin_pactada (Sprint 92):
        # un contrato a termino fijo/obra-labor con despido injustificado necesita
        # el plazo pactado para que DismissalIndemnityCalculator pueda calcular el
        # tiempo restante -- se valida aqui para dar un mensaje claro antes de
        # llegar al calculador (que tambien lo exige, ver dismissal_indemnity.py).
        if (
            obligacion.despido_injustificado
            and obligacion.tipo_contrato_laboral.value in ("FIJO", "OBRA_LABOR")
            and obligacion.fecha_fin_pactada is None
        ):
            raise ValueError(
                "Un contrato a termino fijo/obra-labor con despido injustificado "
                "necesita 'fecha_fin_pactada' (el plazo originalmente pactado) para "
                "calcular la indemnizacion del Art. 64 CST."
            )
        if obligacion.eventos_laborales and not obligacion.incluir_seguridad_social:
            raise ValueError(
                "Hay eventos contractuales (suspension/incapacidad) registrados, pero "
                "'incluir_seguridad_social' no esta activado. Marca la casilla 'Incluir "
                "cotizaciones de seguridad social no pagadas' para que estos eventos se "
                "reflejen en la liquidacion."
            )

        for evento in obligacion.eventos_laborales:
            if (
                evento.fecha_inicio < obligacion.fecha_inicio
                or evento.fecha_fin > obligacion.fecha_fin
            ):
                raise ValueError(
                    f"El evento contractual del {evento.fecha_inicio} al {evento.fecha_fin} "
                    "cae fuera del rango del contrato "
                    f"({obligacion.fecha_inicio} a {obligacion.fecha_fin})."
                )

        for hora_extra in obligacion.horas_extra_laborales:
            if not obligacion.fecha_inicio <= hora_extra.fecha_causacion <= obligacion.fecha_fin:
                raise ValueError(
                    f"Las horas extra {hora_extra.concepto} causadas el "
                    f"{hora_extra.fecha_causacion:%d/%m/%Y} caen fuera del rango del contrato "
                    f"({obligacion.fecha_inicio:%d/%m/%Y} a {obligacion.fecha_fin:%d/%m/%Y})."
                )

        eventos_ordenados = sorted(obligacion.eventos_laborales, key=lambda e: e.fecha_inicio)
        for anterior, siguiente in zip(eventos_ordenados, eventos_ordenados[1:], strict=False):
            if anterior.fecha_fin > siguiente.fecha_inicio:
                raise ValueError(
                    "Dos eventos contractuales se solapan en el tiempo: "
                    f"{anterior.fecha_inicio}-{anterior.fecha_fin} y "
                    f"{siguiente.fecha_inicio}-{siguiente.fecha_fin}."
                )
