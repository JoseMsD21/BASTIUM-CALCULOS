from decimal import Decimal
from enum import Enum

from app.engine.math.rounding import Rounding

DIAS_MES_COMERCIAL = Decimal("30")
DIAS_SEMANA = Decimal("7")
# Respuesta del despacho (Sprint 96, seguimiento): el auxilio de transporte
# "aplica para salarios de hasta 2 SMMLV".
TOPE_SMMLV_AUXILIO_TRANSPORTE = Decimal("2")

ALERTA_AUXILIO_LECTURA_ALTERNA = (
    "Auxilio calculado con base devengada en el mes. Existe una lectura alternativa por "
    "tiempo completo."
)


class TopeAuxilioBase(Enum):
    """Con que salario se compara el tope de 2 SMMLV del auxilio de transporte
    (Sprint 131, bloque F; respuesta del despacho del 27/11/2026, Sprint 122 P2 a).
    No hay norma ni doctrina oficial que lo fije.

    DEVENGADO_MES (default): el salario realmente devengado en el mes (salario
        proporcional a los dias trabajados). Es la lectura que no le quita al
        trabajador un derecho sin norma.
    TIEMPO_COMPLETO: el salario de tiempo completo (salario diario x 30). Es la
        lectura alternativa; el despacho la acepta como criterio interpretativo.
    """

    DEVENGADO_MES = "DEVENGADO_MES"
    TIEMPO_COMPLETO = "TIEMPO_COMPLETO"


def salario_diario_a_mensual(salario_diario, dias_laborados_semana) -> Decimal:
    """Convierte un salario pactado por dia a su equivalente mensual para efectos
    de prestaciones sociales, segun la formula de la plantilla del despacho
    `L2A.COMPROBANTEDELIQUIDACIONDEPRESTACIONESSOCIALES...EMPLEADADOMESTICA.md`
    (Sprint 96): salario_diario x dias_laborados_semana / 7 x 30.

    La plantilla aclara que, a efectos de prestaciones, el mes se contabiliza
    siempre como de 30 dias (mes comercial), independientemente de los dias
    calendario reales. Sirve tanto para el salario como para el auxilio de
    transporte pactado por dia (misma formula).

    Respuesta del despacho (Sprint 96, 22/08/2026): "no existe diferencia
    algebraica en las formulas de liquidacion tras la Ley 1788" -- confirma
    que las prestaciones se calculan reutilizando `LaborScheduler` (la misma
    clase general) sobre esta base mensual convertida, sin motor nuevo. Ver
    `calcular_ibc_seguridad_social_domestico` para el piso adicional que la
    misma respuesta agrego para la base de seguridad social.
    """
    salario_diario = Decimal(str(salario_diario))
    dias_laborados_semana = Decimal(str(dias_laborados_semana))

    if salario_diario < 0:
        raise ValueError("El salario diario no puede ser negativo.")
    if not (Decimal("1") <= dias_laborados_semana <= DIAS_SEMANA):
        raise ValueError(
            "Los dias laborados en la semana deben estar entre 1 y 7 "
            f"(recibido: {dias_laborados_semana})."
        )

    base_mensual = salario_diario * dias_laborados_semana / DIAS_SEMANA * DIAS_MES_COMERCIAL
    return Rounding.money(base_mensual)


def calcular_ibc_seguridad_social_domestico(salario_proporcional, smmlv_mensual) -> Decimal:
    """IBC (Ingreso Base de Cotizacion) para seguridad social de un contrato
    de trabajo domestico por dias/jornada parcial: nunca puede ser inferior a
    1 SMMLV, aunque el salario proporcional efectivamente devengado (via
    `salario_diario_a_mensual`) sea menor -- respuesta del despacho (Sprint
    96, 22/08/2026): "IBC_Seguridad_Social = max(Salario_Proporcional,
    1_SMMLV)".

    Aplica SOLO a la base de cotizacion de seguridad social (pension/salud/
    ARL) -- las prestaciones sociales (cesantias, prima, vacaciones) se
    siguen liquidando sobre el salario proporcional real, sin este piso."""
    salario_proporcional = Decimal(str(salario_proporcional))
    smmlv_mensual = Decimal(str(smmlv_mensual))

    if salario_proporcional < 0:
        raise ValueError("El salario proporcional no puede ser negativo.")
    if smmlv_mensual <= 0:
        raise ValueError("El SMMLV mensual debe ser mayor que cero.")

    return max(salario_proporcional, smmlv_mensual)


def dias_laborados_mes(dias_laborados_semana) -> Decimal:
    """Dias efectivamente laborados en el mes (comercial de 30 dias) a partir
    de los dias laborados por semana -- la misma conversion de la plantilla
    L2A que usa `salario_diario_a_mensual`: dias_laborados_semana / 7 x 30.
    Sin redondear (puede ser fraccionario, p.ej. 3 dias/semana = 12,857...):
    se redondea solo el monto en pesos que se calcule con ella."""
    dias_laborados_semana = Decimal(str(dias_laborados_semana))
    if not (Decimal("1") <= dias_laborados_semana <= DIAS_SEMANA):
        raise ValueError(
            "Los dias laborados en la semana deben estar entre 1 y 7 "
            f"(recibido: {dias_laborados_semana})."
        )
    return dias_laborados_semana / DIAS_SEMANA * DIAS_MES_COMERCIAL


def auxilio_transporte_domestico(
    auxilio_mensual,
    dias_laborados_semana,
    salario_mensual_equivalente,
    smmlv_mensual,
    tope_base: TopeAuxilioBase = TopeAuxilioBase.DEVENGADO_MES,
    salario_tiempo_completo=None,
) -> Decimal:
    """Auxilio de transporte mensual de un contrato de trabajo domestico por
    dias/jornada parcial (Sprint 96, seguimiento). Respuesta del despacho
    (23/08/2026): "Si, es un concepto que debe liquidarse. Aplica para
    salarios de hasta 2 SMMLV. Para trabajo domestico por dias o jornadas
    fraccionadas, se liquida estricta y proporcionalmente a los dias
    efectivamente laborados en el mes (Auxilio_Mensual / 30) * Dias_Trabajados.
    Ademas, este auxilio forma parte obligatoria de la base de liquidacion
    para cesantias y prima de servicios."

    - `auxilio_mensual`: auxilio de transporte mensual vigente (pleno).
    - Dias_Trabajados: se derivan de `dias_laborados_semana` con
      `dias_laborados_mes` (dias/7 x 30, misma conversion de la plantilla
      L2A que ya se usa para el salario) -- supuesto de implementacion: el
      formulario no captura los dias del mes, solo los de la semana.
    - Tope "hasta 2 SMMLV" (inclusive): se compara contra
      `salario_mensual_equivalente`, el salario mensual proporcional que
      produce `salario_diario_a_mensual` (el mismo `valor` sobre el que se
      liquidan las prestaciones). Si lo supera, retorna 0,00.
    - `tope_base` (respuesta del 27/11/2026, Sprint 122 P2 a): con
      `TIEMPO_COMPLETO` el tope se compara contra `salario_tiempo_completo`
      (salario diario x 30) en vez del salario devengado; el monto del auxilio
      sigue siendo proporcional a los dias trabajados. Sin ese salario se usa
      el devengado.
    """
    auxilio_mensual = Decimal(str(auxilio_mensual))
    salario_mensual_equivalente = Decimal(str(salario_mensual_equivalente))
    smmlv_mensual = Decimal(str(smmlv_mensual))

    if auxilio_mensual < 0:
        raise ValueError("El auxilio de transporte mensual no puede ser negativo.")
    if salario_mensual_equivalente < 0:
        raise ValueError("El salario mensual equivalente no puede ser negativo.")
    if smmlv_mensual <= 0:
        raise ValueError("El SMMLV mensual debe ser mayor que cero.")

    salario_tope = salario_mensual_equivalente
    if tope_base is TopeAuxilioBase.TIEMPO_COMPLETO and salario_tiempo_completo is not None:
        salario_tope = Decimal(str(salario_tiempo_completo))
        if salario_tope < 0:
            raise ValueError("El salario de tiempo completo no puede ser negativo.")

    dias_mes = dias_laborados_mes(dias_laborados_semana)
    if salario_tope > TOPE_SMMLV_AUXILIO_TRANSPORTE * smmlv_mensual:
        return Decimal("0.00")
    return Rounding.money(auxilio_mensual / DIAS_MES_COMERCIAL * dias_mes)


def auxilio_transporte_con_alerta(
    auxilio_mensual,
    dias_laborados_semana,
    salario_mensual_equivalente,
    smmlv_mensual,
    salario_tiempo_completo,
    tope_base: TopeAuxilioBase = TopeAuxilioBase.DEVENGADO_MES,
) -> tuple[Decimal, str | None]:
    """Auxilio de transporte con la base de tope elegida y, si las dos lecturas
    (devengado en el mes / tiempo completo) dan un resultado distinto, la alerta
    visible que pide el despacho (27/11/2026, Sprint 122 P2 a). Devuelve
    `(auxilio, alerta)`; la alerta es None si ambas lecturas coinciden."""
    comunes = dict(
        auxilio_mensual=auxilio_mensual,
        dias_laborados_semana=dias_laborados_semana,
        salario_mensual_equivalente=salario_mensual_equivalente,
        smmlv_mensual=smmlv_mensual,
        salario_tiempo_completo=salario_tiempo_completo,
    )
    devengado = auxilio_transporte_domestico(**comunes, tope_base=TopeAuxilioBase.DEVENGADO_MES)
    completo = auxilio_transporte_domestico(**comunes, tope_base=TopeAuxilioBase.TIEMPO_COMPLETO)
    auxilio = devengado if tope_base is TopeAuxilioBase.DEVENGADO_MES else completo
    if devengado == completo:
        return auxilio, None
    if tope_base is TopeAuxilioBase.DEVENGADO_MES:
        return auxilio, ALERTA_AUXILIO_LECTURA_ALTERNA
    return auxilio, (
        "Auxilio calculado con base de tiempo completo. Existe una lectura alternativa por "
        "salario devengado en el mes."
    )
