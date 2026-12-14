"""Estrategia de liquidación del área Civil y familia.

Parte de `app/services/area_strategy/` (antes un solo archivo; partido por área el 2026-12-08)."""

from datetime import date
from decimal import Decimal

from app.core.constants import VARIANTES_INDEMNIZACION_PERJUICIOS
from app.core.exceptions import IPCMensualNoDisponibleError
from app.core.formato import formatear_moneda, formatear_porcentaje
from app.engine.civil.fruto_civil import (
    BaseCostasFrutos,
    ModoBuenaFeFrutos,
    calcular_fruto_civil,
    parsear_expensas,
    parsear_mejoras,
)
from app.engine.indexation.historical_index import (
    get_ipc_interpolado_for_date,
    get_ipc_interpolado_mensual_for_date,
)
from app.engine.indexation.ipc import IPCIndexation
from app.engine.indexation.suma_unica_con_abonos import CausacionTramoATramo
from app.engine.interest.provider import MemoryRateProvider
from app.engine.liquidation.allocation import AllocationEngine
from app.engine.liquidation.result import LiquidationResult
from app.engine.temporal.schedulers.base import Event
from app.engine.temporal.schedulers.family import FamilyScheduler
from app.services.area_strategy.comun import (
    CATEGORIA_FRUTO_CIVIL,
    CATEGORIA_INDEMNIZACION_PERJUICIOS,
    AreaStrategy,
    _estrategia_imputacion_por_obligacion,
    _evento_costas_procesales,
    _liquidar_por_obligacion,
)
from app.services.parametro_service import cache_de_liquidacion
from app.services.recurrencia_fechas_fijas import deserializar_fechas_anuales
from app.services.vigencia_alimentos import fecha_fin_efectiva_recurrente

_NOMBRE_BASE_COSTAS = {
    BaseCostasFrutos.DERECHO_DISPUTADO: "el derecho disputado",
    BaseCostasFrutos.DERECHO_DISPUTADO_MAS_FRUTOS: "el derecho disputado más los frutos",
}


_NOMBRE_VARIANTE_INDEMNIZACION = dict(VARIANTES_INDEMNIZACION_PERJUICIOS)


class CivilFamiliaStrategy(AreaStrategy):
    """
    Unica area operable en el MVP original; ahora tambien soporta indexacion IPC
    opcional por obligacion (Sprint 8). Interes fijo por obligacion (tasa
    efectiva anual pactada/legal, Art. 1617 C.C.), convertido a tasa diaria con la
    formula lineal simple `tasa / 365` desde el Sprint 76 (credito ordinario simple,
    sin anatocismo -- ver `EffectiveRateConverter.annual_simple_to_daily`).
    Indexacion (Art. corrección monetaria, PDF pag. 20-22): solo se activa por
    obligacion via `aplica_indexacion_ipc` -- es un juicio legal del abogado, no
    una regla automatica por categoria. La regla "no doble indexacion" del PDF
    (incompatible con SMMLV ya actualizado) no requiere un guard en tiempo de
    ejecucion: ningun campo de Obligacion usado por Civil/Familia representa un
    valor ya anclado a SMMLV (eso es exclusivo de Sancionatorio, que ya tiene
    soporta_indexacion_ipc=False), asi que la combinacion que la regla prohibe
    no es alcanzable con el modelo de datos actual.
    """

    @cache_de_liquidacion()
    def liquidar(self, obligaciones: list, abonos: list, fecha_corte: date) -> LiquidationResult:
        if not obligaciones:
            raise ValueError("Un expediente necesita al menos una obligacion para liquidar.")

        # Sprint 41: ids de obligaciones RECURRENTE que ya tienen al menos una cuota
        # hija persistida (generar_cuotas_mensuales, app/services/reajuste_anual.py --
        # Obligacion PUNTUAL con obligacion_padre_id apuntando a ellas). `obligaciones`
        # ya trae esas cuotas como filas independientes (el mismo expediente), asi que
        # basta con leer obligacion_padre_id de cada una -- no requiere una consulta
        # aparte.
        ids_con_cuotas_generadas = {
            obligacion.obligacion_padre_id
            for obligacion in obligaciones
            if obligacion.obligacion_padre_id is not None
        }

        # Sprint 104: obligaciones que liquidan tramo a tramo (Suma Unica + abonos).
        ids_tramo_a_tramo = {
            obligacion.id
            for obligacion in obligaciones
            if self._usa_tramo_a_tramo(obligacion, abonos, fecha_corte)
        }

        resultado = _liquidar_por_obligacion(
            obligaciones=obligaciones,
            abonos=abonos,
            fecha_corte=fecha_corte,
            eventos_fn=lambda obligacion: self._eventos_de_obligacion(
                obligacion,
                fecha_corte,
                ids_con_cuotas_generadas,
                tramo_a_tramo=obligacion.id in ids_tramo_a_tramo,
            ),
            rate_provider_fn=self._construir_rate_provider_obligacion,
            usar_suma_unica_fn=self._resolver_suma_unica,
            estrategia_imputacion_fn=lambda obligacion: (
                AllocationEngine.allocate_intereses_primero
                if obligacion.id in ids_tramo_a_tramo
                else _estrategia_imputacion_por_obligacion(obligacion)
            ),
            causacion_tramo_fn=lambda obligacion: (
                CausacionTramoATramo(indexacion_fn=self._monto_indexacion)
                if obligacion.id in ids_tramo_a_tramo
                else None
            ),
        )

        # La tasa legal solo se necesita para avisar sobre obligaciones tramo a tramo:
        # consultarla siempre haria fallar cualquier liquidacion Civil/Familia sin el
        # parametro CIVIL_ANNUAL_RATE configurado, aunque no use Suma Unica.
        tasa_legal = self._tasa_civil_anual_pct(fecha_corte) if ids_tramo_a_tramo else None
        for obligacion in obligaciones:
            tasa_pactada = obligacion.tasa_efectiva_anual
            if obligacion.id in ids_tramo_a_tramo and tasa_pactada and tasa_pactada != tasa_legal:
                resultado = self._agregar_alerta(
                    resultado,
                    f"'{obligacion.concepto}': Suma Única con abonos se liquida tramo a tramo "
                    f"con la tasa pura mensual 0,48676 % (6 % EA) que fijó el despacho; la tasa "
                    f"pactada de {formatear_porcentaje(tasa_pactada)} EA NO se aplicó. "
                    "Verifique si corresponde.",
                )
        # Sprint 100: aviso no bloqueante cuando el periodo de privacion de un
        # fruto civil va mas alla de la fecha de corte (solo se liquida hasta
        # el corte, ver _eventos_fruto_civil).
        for obligacion in obligaciones:
            if (
                obligacion.categoria == CATEGORIA_FRUTO_CIVIL
                and obligacion.fecha_fin is not None
                and obligacion.fecha_fin > fecha_corte
            ):
                resultado = self._agregar_alerta(
                    resultado,
                    f"Fruto civil '{obligacion.concepto}': el periodo de privacion termina el "
                    f"{obligacion.fecha_fin.strftime('%d/%m/%Y')}, despues de la fecha de corte "
                    f"({fecha_corte.strftime('%d/%m/%Y')}); solo se liquidan los frutos "
                    "hasta la fecha de corte.",
                )
        # Sprint 97: la indemnizacion de perjuicios queda bloqueada hasta que exista el motor
        # de su variante; no liquida nada.
        for obligacion in obligaciones:
            if obligacion.categoria == CATEGORIA_INDEMNIZACION_PERJUICIOS:
                resultado = self._agregar_alerta(
                    resultado, self._aviso_indemnizacion_bloqueada(obligacion)
                )
        for obligacion in obligaciones:
            if obligacion.categoria != CATEGORIA_FRUTO_CIVIL:
                continue
            fruto = self._calcular_fruto_civil(obligacion, fecha_corte)
            if fruto is None:
                continue
            for mensaje in self._alertas_fruto_civil(obligacion, fruto):
                resultado = self._agregar_alerta(resultado, mensaje)
        return resultado

    def _usa_tramo_a_tramo(self, obligacion, abonos: list, fecha_corte: date) -> bool:
        """Sprint 104 -- respuesta del despacho (22/08/2026, Respondidas "Sprint
        102"): "La indexacion global restando abonos al final es un error
        matematico y juridico ... El Articulo 1653 del Codigo Civil obliga a
        imputar el pago primero a intereses y luego a capital. Por lo tanto, debe
        liquidarse tramo por tramo"; y (seguimiento, Respondidas "Sprint 104"):
        la tasa pura mensual 0,0048676 es la de "algoritmos de suma unica con
        abonos".

        Aplica a una obligacion PUNTUAL de cantidad unica (no a cuotas-hija de
        recurrencia, que conservan la cascada capital-primero del Sprint 75) con
        Suma Unica activa y al menos un abono propio hasta `fecha_corte`. Sin
        abonos, o sin Suma Unica, el comportamiento no cambia."""
        if obligacion.tipo.value != "PUNTUAL" or obligacion.obligacion_padre_id is not None:
            return False
        if not self._resolver_suma_unica(obligacion):
            return False
        return any(
            abono.obligacion_id == obligacion.id and abono.fecha <= fecha_corte for abono in abonos
        )

    def _resolver_suma_unica(self, obligacion) -> bool:
        """Determina si esta obligacion liquida con el algoritmo "Suma Única"
        (interes sobre capital ya indexado, PDF pag. 21-22, incluye la variante
        Ley 80/1993 para contratos estatales -- misma mecanica, sin campo
        propio) en vez del legado (interes solo sobre capital historico).
        Desde el Sprint 21, cada obligacion corre en su propio LiquidationCore
        (PendingDebt independiente, ver _liquidar_por_obligacion) -- ya no hay
        un unico saldo compartido a nivel de expediente, asi que el criterio
        puede variar libremente obligacion por obligacion sin ambiguedad; no
        hace falta validar consistencia entre obligaciones (a diferencia de la
        version original de este metodo, escrita antes del Sprint 21)."""
        return bool(obligacion.aplica_indexacion_ipc) and bool(
            obligacion.interes_sobre_capital_indexado
        )

    def _eventos_de_obligacion(
        self,
        obligacion,
        fecha_corte: date,
        ids_con_cuotas_generadas: set[int] | None = None,
        tramo_a_tramo: bool = False,
    ) -> list[Event]:
        """`tramo_a_tramo` (Sprint 104): la indexacion no se emite como un evento
        unico hasta el corte global -- la causa `LiquidationCore` tramo por tramo
        (ver `_usa_tramo_a_tramo`)."""
        if obligacion.categoria == CATEGORIA_FRUTO_CIVIL:
            return self._eventos_fruto_civil(obligacion, fecha_corte)
        if obligacion.categoria == CATEGORIA_INDEMNIZACION_PERJUICIOS:
            return [
                Event(
                    date=obligacion.fecha_origen,
                    payload={
                        "amount": Decimal("0.00"),
                        "label": self._aviso_indemnizacion_bloqueada(obligacion),
                    },
                    event_type="INDEMNIZACION_PERJUICIOS_INFORMATIVO",
                )
            ]
        if obligacion.tipo.value == "PUNTUAL":
            eventos = [
                Event(
                    date=obligacion.fecha_origen,
                    payload={"amount": obligacion.valor, "label": obligacion.concepto},
                    event_type=obligacion.categoria,
                )
            ]
            if obligacion.aplica_indexacion_ipc and not tramo_a_tramo:
                eventos.append(
                    self._evento_indexacion(
                        fecha_causacion=obligacion.fecha_origen,
                        capital=obligacion.valor,
                        concepto=obligacion.concepto,
                        fecha_corte=fecha_corte,
                    )
                )
            evento_costas = _evento_costas_procesales(
                obligacion, pretensiones_reconocidas=obligacion.valor
            )
            if evento_costas is not None:
                eventos.append(evento_costas)
            return eventos

        # RECURRENTE
        # Sprint 41/75 -- si esta obligacion ya tiene cuotas mensuales reales
        # generadas y persistidas (Obligacion PUNTUAL hijas, ver
        # app/services/reajuste_anual.py::generar_cuotas_mensuales), esas cuotas ya
        # vienen incluidas en `obligaciones` como filas independientes -- cada una se
        # procesa con su propio capital (reajustado o no, ver Sprint 75 Task 1) y su
        # propia fecha, exactamente como cualquier obligacion PUNTUAL normal (branch
        # de arriba). Esta obligacion RECURRENTE padre NO debe generar NINGUN evento
        # de capital propio en ese caso: hacerlo duplicaria el capital (una vez via
        # la expansion efimera de RecurringScheduler de abajo, otra vez via cada
        # cuota hija real). Ver Architecture punto 5 del plan del Sprint 41 y la
        # verificacion matematica de la Task 3
        # (tests/casos/test_interes_autonomo_por_cuota.py), que confirma que dejar
        # que el motor consolidado procese las cuotas como obligaciones
        # independientes ya produce el interes de mora correcto por cuota. Si
        # todavia no se han generado cuotas (obligacion.id no aparece en
        # ids_con_cuotas_generadas), se preserva el comportamiento anterior a este
        # sprint (expansion efimera, capital constante, sin reajuste) -- el reajuste
        # solo aplica una vez que el usuario genera las cuotas explicitamente.
        # Cualquier obligacion RECURRENTE con cuotas hijas reales ya persistidas
        # (obligacion_padre_id apuntando a ella, sin importar si las genero
        # generar_cuotas_mensuales -- reajuste SMMLV/IPC/NINGUNO, Sprints 41/75 -- o
        # generar_cuotas_fechas_fijas -- fechas anuales fijas, Sprint 73) se procesa
        # exclusivamente a traves de esas cuotas. El criterio de skip es
        # unicamente la membresia en ids_con_cuotas_generadas -- ya NO depende de
        # tipo_reajuste_anual: hasta el Sprint 75 solo SMMLV/IPC podian tener cuotas
        # hijas reales generadas, asi que exigir reajuste activo ademas de la
        # membresia era redundante-pero-inofensivo; desde que generar_cuotas_mensuales
        # (Sprint 75 Task 1) tambien soporta NINGUNO, esa condicion extra volvio el
        # guard incorrecto -- una obligacion NINGUNO con cuotas ya generadas dejaba
        # de saltarse la expansion efimera y duplicaba el capital (bug encontrado en
        # revision de codigo, ver test
        # test_civil_familia_recurrente_sin_reajuste_y_cuotas_generadas_no_duplica_capital).
        # Igual de valido para la generalizacion del Sprint 73 (fechas anuales fijas):
        # ids_con_cuotas_generadas solo puede contener el id de esta obligacion si
        # alguno de los dos generadores ya corrio y persistio cuotas reales, asi que
        # basta con la pertenencia al set, sin repetir ninguna condicion de tipo de
        # recurrencia/reajuste.
        if obligacion.id in (ids_con_cuotas_generadas or set()):
            return []

        # tipo_recurrencia puede venir en None en un objeto Obligacion transitorio
        # nunca pasado por session.commit() (el default de columna 'MENSUAL' solo
        # lo aplica SQLAlchemy al hacer flush/insert) -- se trata igual que
        # MENSUAL, mismo criterio tolerante que tipo_reajuste_anual/None de abajo.
        es_fechas_fijas = (
            obligacion.tipo_recurrencia is not None
            and obligacion.tipo_recurrencia.value == "FECHAS_ANUALES_FIJAS"
        )

        scheduler = FamilyScheduler()
        if es_fechas_fijas:
            # Expansion efimera (sin cuotas hijas generadas todavia) para una
            # obligacion de fechas anuales fijas (ej. gastos de vestuario en
            # junio/diciembre/cumpleanos) -- reutiliza
            # FamilyScheduler.add_yearly_obligation, ya existente y probado
            # (tests/engine/temporal/test_schedulers.py), una vez por cada fecha MM-DD
            # configurada, en vez de add_monthly_obligation. Sin este branch, una
            # obligacion de este tipo liquidada antes de presionar "Generar
            # cuotas" caeria en el fallback mensual de abajo (12 cuotas en vez de
            # las fechas puntuales pactadas) -- exactamente el bug que reporto el
            # usuario en el Sprint 73.
            for fecha_mm_dd in deserializar_fechas_anuales(obligacion.fechas_anuales_fijas):
                mes, dia = (int(parte) for parte in fecha_mm_dd.split("-"))
                scheduler.add_yearly_obligation(
                    amount=obligacion.valor,
                    concept=obligacion.concepto,
                    month=mes,
                    day=dia,
                    category=obligacion.categoria,
                )
        else:
            scheduler.add_monthly_obligation(
                amount=obligacion.valor,
                concept=obligacion.concepto,
                due_day=obligacion.dia_pago,
                category=obligacion.categoria,
            )
        # Vigencia por tipo de beneficiario (Sprint 74): si esta obligacion tiene un
        # Beneficiario capturado (getattr por compatibilidad con Obligacion
        # transitorias que nunca pasaron por la relationship, ej. algunos tests
        # legados que no la referencian), topa la generacion de cuotas con el
        # minimo entre `fecha_fin` manual y la fecha de fin de vigencia
        # automatica calculada (NINO: 18/25 anos segun si estudia). NINO_DISCAPACIDAD
        # permanente (vitalicio) y CONYUGE/PADRES/OTRO (sin criterio confirmado, ver
        # docstring de vigencia_alimentos.py) NUNCA aportan una fecha aqui -- para
        # esos casos el comportamiento es identico al de antes de este sprint (topado
        # solo por fecha_fin manual o fecha_corte).
        fin = fecha_fin_efectiva_recurrente(
            obligacion.fecha_fin, getattr(obligacion, "beneficiario", None), fecha_corte
        )
        fin = fin or fecha_corte
        eventos_capital = scheduler.generate(start=obligacion.fecha_inicio, end=fin)

        if not obligacion.aplica_indexacion_ipc:
            return eventos_capital

        eventos = list(eventos_capital)
        for cuota in eventos_capital:
            eventos.append(
                self._evento_indexacion(
                    fecha_causacion=cuota.date,
                    capital=cuota.payload["amount"],
                    concepto=obligacion.concepto,
                    fecha_corte=fecha_corte,
                )
            )
        return eventos

    @staticmethod
    def _validar_fruto_civil(obligacion) -> None:
        if obligacion.tipo.value != "PUNTUAL":
            raise ValueError(
                "Una obligacion 'Fruto civil' debe ser de tipo Puntual: el periodo de "
                "privacion se fija con su fecha inicial y final."
            )
        if obligacion.fecha_fin is None:
            raise ValueError(
                f"Fruto civil '{obligacion.concepto}': falta la fecha final del periodo de "
                "privacion."
            )
        if obligacion.fecha_referencia_canon is None:
            raise ValueError(
                f"Fruto civil '{obligacion.concepto}': falta la fecha de referencia del canon."
            )
        if (
            obligacion.modo_buena_fe_frutos == "BUENA_FE"
            and obligacion.fecha_contestacion_frutos is None
        ):
            raise ValueError(
                f"Fruto civil '{obligacion.concepto}': en buena fe falta la fecha de "
                "contestación de la demanda."
            )
        if obligacion.fecha_fin < obligacion.fecha_origen:
            raise ValueError(
                f"Fruto civil '{obligacion.concepto}': la fecha final del periodo de privacion "
                "no puede ser anterior a la inicial."
            )

    def _eventos_fruto_civil(self, obligacion, fecha_corte: date) -> list[Event]:
        """Sprint 100 (wiring): obligacion Civil/Familia de categoria
        FRUTO_CIVIL -- beneficio dejado de percibir como fruto civil (Art. 964
        C.C.), liquidado con `calcular_fruto_civil`
        (app/engine/civil/fruto_civil.py, ver sus convenciones de indexacion,
        prorrateo y redondeo).

        Mapeo de campos de `Obligacion`: `valor` = canon mensual del activo;
        `fecha_referencia_canon` = fecha a cuyos precios esta el canon;
        `fecha_origen`/`fecha_fin` = periodo de privacion (ambas inclusive);
        `gasto_conservacion_mensual` = gasto ordinario de conservacion fijo por
        mes (opcional).

        Emite UN evento de capital FRUTO_CIVIL por mes del periodo, fechado el
        ultimo dia privado de ese mes, con el fruto neto del mes (detalle
        mensual visible en la tabla de resultados/PDF/Word). El periodo se topa
        en `fecha_corte` (liquidar() agrega una alerta si se topo): no se
        liquidan frutos aun no causados a la fecha de corte.

        Sin intereses: el despacho NO ha confirmado que el fruto civil genere el
        interes civil del 6 % despues de su causacion, asi que se suma "en
        seco" (tasa 0, ver _construir_rate_provider_obligacion). Tampoco aplica
        la indexacion IPC de la obligacion a la fecha de corte: el canon ya se
        indexa mes a mes y el despacho no confirmo una segunda actualizacion, asi
        que `aplica_indexacion_ipc` se ignora en esta categoria (el formulario
        siempre la guarda en False; la vista de sensibilidad "con indexacion"
        del Sprint 107 la fuerza en True para todo el expediente y debe seguir
        funcionando, por eso no se rechaza con error). Buena o mala fe
        (frutos desde la contestacion o desde la posesion), descuento de equidad y base de las
        costas vienen de la obligacion (Sprint 131, bloque J). Costas: si la obligacion trae costas
        configuradas, la base es el total del fruto civil liquidado."""
        resultado = self._calcular_fruto_civil(obligacion, fecha_corte)
        if resultado is None:
            return []
        eventos = []
        for mes in resultado.meses:
            etiqueta = (
                f"Fruto civil {mes.mes:02d}/{mes.anio} ({mes.dias}/{mes.dias_mes} días): "
                f"canon {formatear_moneda(mes.canon_periodo)} - conservación "
                f"{formatear_moneda(mes.gastos_conservacion)} — {obligacion.concepto}"
            )
            eventos.append(
                Event(
                    date=mes.hasta,
                    payload={"amount": mes.fruto_neto, "label": etiqueta},
                    event_type=CATEGORIA_FRUTO_CIVIL,
                )
            )
        # Sprint 131, bloque J: filas informativas (importe 0, no suman) con el saldo neto de
        # los frutos y la base de las costas; el valor va en la descripcion de la fila.
        fecha_filas = (
            resultado.meses[-1].hasta
            if resultado.meses
            else min(obligacion.fecha_fin, fecha_corte)
        )
        if resultado.total_expensas_necesarias or resultado.total_mejoras_utiles:
            eventos.append(
                self._fila_informativa_fruto(
                    fecha_filas,
                    f"Saldo neto de los frutos (frutos - expensas - mejoras): "
                    f"{formatear_moneda(resultado.saldo_neto_frutos)} — {obligacion.concepto}",
                )
            )
        if resultado.base_costas_frutos != BaseCostasFrutos.TOTAL_FRUTOS:
            eventos.append(
                self._fila_informativa_fruto(
                    fecha_filas,
                    f"Base de las costas ({_NOMBRE_BASE_COSTAS[resultado.base_costas_frutos]}): "
                    f"{formatear_moneda(resultado.base_costas)} — {obligacion.concepto}",
                )
            )
        evento_costas = _evento_costas_procesales(
            obligacion, pretensiones_reconocidas=resultado.base_costas
        )
        if evento_costas is not None:
            eventos.append(evento_costas)
        return eventos

    @staticmethod
    def _aviso_indemnizacion_bloqueada(obligacion) -> str:
        """Sprint 97: aviso de una indemnizacion de perjuicios sin motor para su variante."""
        variante = _NOMBRE_VARIANTE_INDEMNIZACION.get(
            getattr(obligacion, "variante_indemnizacion", None), "variante sin elegir"
        )
        return (
            f"Indemnización de perjuicios '{obligacion.concepto}' ({variante}): el cálculo de "
            "esta variante aún no está disponible; no se liquidó ningún valor."
        )

    @staticmethod
    def _fila_informativa_fruto(fecha: date, etiqueta: str) -> Event:
        return Event(
            date=fecha,
            payload={"amount": Decimal("0.00"), "label": etiqueta},
            event_type="FRUTO_CIVIL_INFORMATIVO",
        )

    def _calcular_fruto_civil(self, obligacion, fecha_corte: date):
        """Resultado del motor del fruto civil con los parametros de la obligacion, o `None`
        si el periodo de privacion empieza despues de la fecha de corte."""
        self._validar_fruto_civil(obligacion)
        fecha_final = min(obligacion.fecha_fin, fecha_corte)
        if fecha_final < obligacion.fecha_origen:
            return None
        return calcular_fruto_civil(
            canon_mensual=obligacion.valor,
            fecha_referencia=obligacion.fecha_referencia_canon,
            fecha_inicial=obligacion.fecha_origen,
            fecha_final=fecha_final,
            gasto_conservacion_mensual=obligacion.gasto_conservacion_mensual or Decimal("0"),
            # Sprint 131, bloque J: los None son una obligacion aun no guardada (sin los
            # valores por defecto de la BD) y equivalen al comportamiento anterior.
            modo_buena_fe_frutos=ModoBuenaFeFrutos(obligacion.modo_buena_fe_frutos or "MALA_FE"),
            fecha_buena_fe_hasta=obligacion.fecha_contestacion_frutos,
            descuento_equidad_sin_gastos=bool(obligacion.descuento_equidad_frutos),
            base_costas_frutos=BaseCostasFrutos(obligacion.base_costas_frutos or "TOTAL_FRUTOS"),
            avaluo_derecho=obligacion.avaluo_derecho_frutos,
            expensas_necesarias=parsear_expensas(obligacion.expensas_frutos),
            mejoras_utiles=parsear_mejoras(obligacion.mejoras_frutos),
            criterio_mejoras=obligacion.criterio_mejoras_frutos or "VALOR_OBRAS",
        )

    @staticmethod
    def _alertas_fruto_civil(obligacion, resultado) -> list[str]:
        """Avisos informativos de como se liquido el fruto civil (fe, equidad, base de costas).
        Con los valores por defecto no hay ninguno."""
        prefijo = f"Fruto civil '{obligacion.concepto}':"
        alertas = []
        if resultado.modo_buena_fe_frutos == ModoBuenaFeFrutos.BUENA_FE:
            desde = resultado.fecha_inicio_frutos
            texto = (
                f"{prefijo} liquidado como poseedor de buena fe; los frutos se cuentan desde la "
                f"contestación de la demanda ({desde.strftime('%d/%m/%Y')})."
            )
            alertas.append(texto)
        if resultado.descuento_equidad_aplicado:
            alertas.append(
                f"{prefijo} se aplicó el descuento de equidad del 15 % sobre el canon (no se "
                f"probaron gastos): {formatear_moneda(resultado.total_gastos_conservacion)}."
            )
        if resultado.total_expensas_necesarias or resultado.total_mejoras_utiles:
            alertas.append(
                f"{prefijo} expensas necesarias "
                f"{formatear_moneda(resultado.total_expensas_necesarias)} y mejoras útiles "
                f"{formatear_moneda(resultado.total_mejoras_utiles)}; saldo neto de los frutos "
                f"{formatear_moneda(resultado.saldo_neto_frutos)} (informativo: no se descuenta "
                "del total liquidado)."
            )
        if resultado.base_costas_frutos != BaseCostasFrutos.TOTAL_FRUTOS:
            alertas.append(
                f"{prefijo} la base de las costas es "
                f"{_NOMBRE_BASE_COSTAS[resultado.base_costas_frutos]} "
                f"({formatear_moneda(resultado.base_costas)}) y no el total de los frutos."
            )
        return alertas

    @staticmethod
    def _evento_indexacion(
        fecha_causacion: date, capital: Decimal, concepto: str, fecha_corte: date
    ) -> Event:
        """Evento de indexacion IPC de Civil/Familia (Sprint 8; conectado al indice
        MENSUAL real del DANE en el Sprint 80). Hasta el Sprint 80 este metodo era un
        simple alias de `AreaStrategy._evento_indexacion_ipc` (el helper generico que
        Honorarios/Sancionatorio/Laboral/Comercial siguen usando tal cual, con la
        interpolacion ANUAL) -- ahora tiene su propia implementacion, exclusiva de
        Civil/Familia, que usa `get_ipc_interpolado_mensual_for_date` (interpolacion
        lineal por dias DENTRO del mes, la formula que el despacho exigio como la
        unica juridicamente valida -- ver Sprint 8 en
        docs/despacho/Preguntas-Para-Abogado-Respondidas.md) en vez de la interpolacion anual
        generica, siempre que la tabla `_IPC_MENSUAL` (historical_index.py) cubra
        AMBAS fechas (causacion y corte).

        Si CUALQUIERA de las dos fechas es ANTERIOR a enero de 2003 (primer mes
        cargado en `_IPC_MENSUAL`), `get_ipc_interpolado_mensual_for_date` lanza
        `IPCMensualNoDisponibleError` -- en ese caso se hace *fallback* COMPLETO
        a la interpolacion anual (`get_ipc_interpolado_for_date`) para AMBAS fechas,
        nunca solo para la que fallo: el indice mensual (base Diciembre-2018 = 100) y
        el indice anual acumulado (ancla implicita en 1966 = 100, ver
        `_construir_indice_ipc_acumulado`) son series con bases distintas, y
        `IPCIndexation.calculate` solo mira la razon `final_index / initial_index` --
        mezclar un indice de una serie con el de la otra arruinaria esa razon y daria
        un monto de indexacion sin sentido. Este fallback es intencional, decidido en
        el Sprint 80 para blindar con el indice mensual real la gran mayoria de los
        casos (todo lo posterior a 2003) sin dejar fuera silenciosamente los casos
        historicos anteriores -- que siguen recibiendo exactamente la misma
        interpolacion anual que usaban TODAS las obligaciones antes de este sprint.

        Una `fecha_corte` posterior al ultimo mes que el DANE haya certificado
        YA NO cae en este fallback (Sprint 8, respuesta del despacho 22/08/2026):
        `get_ipc_mensual_for_month` estima ese mes con la formula de "Estimacion
        Futura" que exigio el despacho en vez de lanzar la excepcion -- ver
        docstring de esa funcion en `historical_index.py`.

        `IPCIndexation.calculate` ya redondea y ya devuelve 0 si hay deflacion o si el
        capital es 0/negativo -- ver docstring de esa funcion."""
        monto = CivilFamiliaStrategy._monto_indexacion(capital, fecha_causacion, fecha_corte)
        return Event(
            date=fecha_causacion,
            payload={"amount": monto, "label": f"Indexación IPC — {concepto}"},
            event_type="INDEXATION",
        )

    @staticmethod
    def _monto_indexacion(capital: Decimal, fecha_inicio: date, fecha_fin: date) -> Decimal:
        """Monto de indexacion IPC de `capital` entre dos fechas con la serie de
        Civil/Familia (mensual DANE, fallback anual para AMBAS fechas -- ver
        `_evento_indexacion`). Sprint 104: extraido para que la causacion tramo a
        tramo reindexe cada tramo con exactamente la misma serie y la misma regla
        de deflacion (`IPCIndexation.calculate` devuelve 0 si el IPC baja)."""
        try:
            initial_index = get_ipc_interpolado_mensual_for_date(fecha_inicio)
            final_index = get_ipc_interpolado_mensual_for_date(fecha_fin)
        except IPCMensualNoDisponibleError:
            initial_index = get_ipc_interpolado_for_date(fecha_inicio)
            final_index = get_ipc_interpolado_for_date(fecha_fin)

        return IPCIndexation.calculate(
            capital=capital,
            initial_index=initial_index,
            final_index=final_index,
        )

    def _construir_rate_provider_obligacion(
        self, obligacion, fecha_corte: date
    ) -> MemoryRateProvider:
        fecha_inicio = (
            obligacion.fecha_origen
            if obligacion.tipo.value == "PUNTUAL"
            else obligacion.fecha_inicio
        )
        if obligacion.categoria == CATEGORIA_INDEMNIZACION_PERJUICIOS:
            # Sprint 97: no liquida nada; tasa 0 explicita para no exigir CIVIL_ANNUAL_RATE.
            return self._rate_provider_tasa_plana(
                fecha_inicio,
                fecha_corte,
                Decimal("0"),
                source="Indemnización de perjuicios: sin cálculo disponible",
                lineal_simple=True,
            )
        if obligacion.categoria == CATEGORIA_FRUTO_CIVIL:
            # Sprint 100: el fruto civil se suma en seco, sin interes -- ver
            # _eventos_fruto_civil. Tasa 0 explicita (no el fallback del 6 %
            # que se aplica abajo a una tasa 0 capturada).
            return self._rate_provider_tasa_plana(
                fecha_inicio,
                fecha_corte,
                Decimal("0"),
                source="Fruto civil: sin intereses (no confirmado por el despacho)",
                lineal_simple=True,
            )
        # Sprint 61: fallback silencioso a CIVIL_ANNUAL_RATE cuando la obligacion
        # no trae tasa propia (0.00 -- mismo patron legitimo que ya usan
        # Sancionatorio/Honorarios para "el campo de tasa no aplica", confirmado
        # en el Sprint 24). Sin UI nueva: el campo de tasa del formulario ya
        # acepta guardar 0 explicitamente hoy. Reutiliza _tasa_civil_anual_pct
        # (Sprint 43, AreaStrategy) en vez de leer get_parametro directo: esa
        # clave se guarda como fraccion (0.06, ver
        # database/migraciones/migrate_parametros_legales.py)
        # y _tasa_civil_anual_pct ya hace la conversion x100 a forma porcentual
        # que espera _rate_provider_tasa_plana -- llamar get_parametro aqui
        # directo habria sido un error de unidades de 100x (bug real encontrado
        # al fusionar con el Sprint 43, corregido antes del merge a main).
        tasa = obligacion.tasa_efectiva_anual
        source = "Tasa pactada en la obligación (Art. 1617 C.C.)"
        if not tasa:
            tasa = self._tasa_civil_anual_pct(fecha_corte)
            source = "Tasa legal civil por defecto (CIVIL_ANNUAL_RATE, Art. 1617 C.C.)"
        # Sprint 76: credito ordinario simple (Art. 1617/2232 C.C.) -- tanto la tasa
        # pactada sin capitalizacion como el fallback legal del 6 % se convierten
        # con la formula lineal simple (tasa / 365), respuesta del despacho del
        # 16/11/2026. Civil/Familia no modela anatocismo pactado.
        return self._rate_provider_tasa_plana(
            fecha_inicio,
            fecha_corte,
            tasa,
            source=source,
            lineal_simple=True,
        )
