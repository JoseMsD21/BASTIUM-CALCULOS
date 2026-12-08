from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.engine.math.rounding import Rounding

FECHA_CORTE_JORNADA_NOCTURNA_LEY_2466 = date(2025, 12, 25)
PORCENTAJE_RECARGO_NOCTURNO = Decimal("35")

LIMITE_HORAS_EXTRA_DIARIAS_LEY_2466 = Decimal("2")
LIMITE_HORAS_EXTRA_SEMANALES_LEY_2466 = Decimal("12")

# Fechas de inicio de los tramos de transicion de la Ley 2466 de 2025 para el
# recargo dominical/festivo (respuesta del despacho, Sprint 95, 22/08/2026).
FECHA_INICIO_TRAMO_1_LEY_2466 = date(2025, 7, 1)
FECHA_INICIO_TRAMO_2_LEY_2466 = date(2026, 7, 1)
FECHA_INICIO_TRAMO_3_LEY_2466 = date(2027, 7, 1)

_TRAMOS_RECARGO_DOMINICAL_FESTIVO = (
    (FECHA_INICIO_TRAMO_1_LEY_2466, Decimal("75")),
    (FECHA_INICIO_TRAMO_2_LEY_2466, Decimal("80")),
    (FECHA_INICIO_TRAMO_3_LEY_2466, Decimal("90")),
)
_PORCENTAJE_RECARGO_DOMINICAL_FESTIVO_FINAL = Decimal("100")

# Horas mensuales para el valor de la hora ordinaria (Ley 2101 de 2021, reduccion
# gradual de la jornada; respuesta del despacho del 27/11/2026, Sprint 122): cada
# tramo rige desde su fecha. Antes del 15/07/2023 se usa el divisor de 240.
HORAS_MENSUALES_ANTES_LEY_2101 = Decimal("240")
_TRAMOS_HORAS_MENSUALES_LEY_2101 = (
    (date(2026, 7, 15), Decimal("210")),
    (date(2025, 7, 15), Decimal("220")),
    (date(2024, 7, 15), Decimal("230")),
    (date(2023, 7, 15), Decimal("235")),
)


class ConceptoHoraExtra(StrEnum):
    """Los 4 conceptos "Horas Extras..." de la plantilla del despacho
    `L3.HORASEXTRASYRECARGOS.md`."""

    HED = "HED"  # Hora extra diurna (ordinaria)
    HEN = "HEN"  # Hora extra nocturna (ordinaria)
    HEFD = "HEFD"  # Hora extra festiva/dominical diurna
    HEFN = "HEFN"  # Hora extra festiva/dominical nocturna


# Factores (valor hora x factor) confirmados por el despacho (Sprint 95,
# seguimiento): HED 1.25 y HEN 1.75 sin vigencia por fecha.
_FACTORES_HORA_EXTRA_ORDINARIA = {
    ConceptoHoraExtra.HED: Decimal("1.25"),
    ConceptoHoraExtra.HEN: Decimal("1.75"),
}

# HEFD/HEFN se calculan por recargo (respuesta del despacho del 27/11/2026,
# Sprint 119 P1): HEFD = 1 + recargo festivo + 0,25; HEFN = 1 + recargo festivo + 0,75.
_RECARGO_HORA_EXTRA_DIURNA = Decimal("0.25")
_RECARGO_HORA_EXTRA_NOCTURNA = Decimal("0.75")


class LimiteHorasExtraLey2466Error(ValueError):
    """Las horas extra superan el tope legal de la Ley 2466 de 2025 (2
    horas/dia o 12 horas/semana) -- respuesta del despacho, Sprint 95,
    22/08/2026."""


def hora_inicio_jornada_nocturna(fecha_hecho: date) -> int:
    """Hora (0-23) en que inicia la jornada nocturna. La Ley 2466 de 2025
    adelanta el inicio de las 21:00 a las 19:00 con vigencia inmediata desde
    una sola fecha de corte (a diferencia del recargo dominical/festivo, que
    transiciona progresivamente) -- respuesta del despacho, Sprint 95,
    22/08/2026. El porcentaje del recargo nocturno (35%) no cambia, solo el
    horario -- ver `PORCENTAJE_RECARGO_NOCTURNO`."""
    if fecha_hecho >= FECHA_CORTE_JORNADA_NOCTURNA_LEY_2466:
        return 19
    return 21


def horas_mensuales_ley_2101(fecha_hecho: date) -> Decimal:
    """Horas mensuales que dividen el salario para obtener el valor de la hora
    ordinaria en `fecha_hecho`, segun la reduccion gradual de la jornada de la
    Ley 2101 de 2021: 235 desde 15/07/2023, 230 desde 15/07/2024, 220 desde
    15/07/2025 y 210 desde 15/07/2026 (240 antes del 15/07/2023)."""
    for fecha_inicio, horas in _TRAMOS_HORAS_MENSUALES_LEY_2101:
        if fecha_hecho >= fecha_inicio:
            return horas
    return HORAS_MENSUALES_ANTES_LEY_2101


def valor_hora_ordinaria(salario_mensual, fecha_hecho: date) -> Decimal:
    """Valor de la hora ordinaria: `salario_mensual / horas_mensuales_ley_2101`.
    No redondea: el despacho pide mostrar la cifra redondeada pero guardar los
    decimales hasta el final del calculo (27/11/2026)."""
    salario_mensual = Decimal(str(salario_mensual))
    if salario_mensual < 0:
        raise ValueError("El salario mensual no puede ser negativo.")
    return salario_mensual / horas_mensuales_ley_2101(fecha_hecho)


def porcentaje_recargo_dominical_festivo(fecha_hecho: date) -> Decimal:
    """Porcentaje del recargo dominical/festivo vigente en `fecha_hecho`,
    segun la tabla de transicion progresiva de la Ley 2466 de 2025 (respuesta
    del despacho, Sprint 95, 22/08/2026): 75% hasta 30/06/2025, 80% desde
    01/07/2025, 90% desde 01/07/2026, 100% desde 01/07/2027 en adelante."""
    for fecha_corte, porcentaje in _TRAMOS_RECARGO_DOMINICAL_FESTIVO:
        if fecha_hecho < fecha_corte:
            return porcentaje
    return _PORCENTAJE_RECARGO_DOMINICAL_FESTIVO_FINAL


def validar_limite_horas_extra_ley_2466(
    horas_extra_diarias: Decimal, horas_extra_semanales: Decimal
) -> None:
    """Los topes nuevos de la Ley 2466 de 2025 (respuesta del despacho,
    Sprint 95, 22/08/2026): maximo 2 horas extra diarias y 12 semanales.
    Lanza `LimiteHorasExtraLey2466Error` en vez de liquidar un exceso no
    permitido legalmente."""
    if (
        horas_extra_diarias > LIMITE_HORAS_EXTRA_DIARIAS_LEY_2466
        or horas_extra_semanales > LIMITE_HORAS_EXTRA_SEMANALES_LEY_2466
    ):
        raise LimiteHorasExtraLey2466Error(
            f"Supera el limite legal de la Ley 2466 de 2025: {horas_extra_diarias} horas "
            f"extra diarias (maximo {LIMITE_HORAS_EXTRA_DIARIAS_LEY_2466}) o "
            f"{horas_extra_semanales} horas extra semanales (maximo "
            f"{LIMITE_HORAS_EXTRA_SEMANALES_LEY_2466})."
        )


def _validar_comunes(numero_horas, valor_hora_ordinaria, porcentaje):
    if numero_horas <= 0:
        raise ValueError("El numero de horas debe ser mayor a cero.")
    if valor_hora_ordinaria < 0:
        raise ValueError("El valor de la hora ordinaria no puede ser negativo.")
    if porcentaje < 0:
        raise ValueError("El porcentaje no puede ser negativo.")


def calcular_hora_extra(numero_horas, valor_hora_ordinaria, porcentaje) -> Decimal:
    """Liquida una hora extra (tiempo trabajado por fuera de la jornada
    ordinaria, no remunerado por ningun otro concepto): se paga la hora
    completa mas el recargo, `horas x valor_hora x (1 + porcentaje/100)`.

    Aplica a los 4 conceptos "Horas Extras..." de la plantilla del despacho
    `L3.HORASEXTRASYRECARGOS.md` (diurnas/nocturnas, ordinarias/festivas).

    Recibe el porcentaje explicito. Para resolver el factor legal vigente
    segun la fecha de causacion (HED/HEN y HEFD/HEFN por tramo de la Ley
    2466/2025 y el 75% anterior) usar `liquidar_hora_extra` /
    `factor_hora_extra`.
    """
    numero_horas = Decimal(str(numero_horas))
    valor_hora_ordinaria = Decimal(str(valor_hora_ordinaria))
    porcentaje = Decimal(str(porcentaje))
    _validar_comunes(numero_horas, valor_hora_ordinaria, porcentaje)

    factor = Decimal("1") + porcentaje / Decimal("100")
    return Rounding.money(numero_horas * valor_hora_ordinaria * factor)


def calcular_recargo(numero_horas, valor_hora_ordinaria, porcentaje) -> Decimal:
    """Liquida un recargo (horas dentro de la jornada ordinaria que ya se
    remuneraron como salario base, pero en un horario/dia que exige un pago
    adicional): solo el porcentaje adicional, `horas x valor_hora x
    (porcentaje/100)`, sin sumar de nuevo el valor de la hora base.

    Aplica a los 3 conceptos "Recargo..." de la misma plantilla `L3`
    (nocturno, festivo diurno, festivo nocturno). A diferencia de
    `calcular_hora_extra`, estos 3 porcentajes SI estan confirmados por el
    despacho (Sprint 95, 22/08/2026): recargo nocturno constante
    (`PORCENTAJE_RECARGO_NOCTURNO`) y recargo festivo diurno/nocturno con
    vigencia por fecha (`porcentaje_recargo_dominical_festivo`) -- el
    llamador debe resolver el porcentaje vigente antes de invocar esta
    funcion, que sigue sin cablear a `parametro_service` ni `LaboralStrategy`.
    """
    numero_horas = Decimal(str(numero_horas))
    valor_hora_ordinaria = Decimal(str(valor_hora_ordinaria))
    porcentaje = Decimal(str(porcentaje))
    _validar_comunes(numero_horas, valor_hora_ordinaria, porcentaje)

    return Rounding.money(numero_horas * valor_hora_ordinaria * porcentaje / Decimal("100"))


def factor_hora_extra(concepto, fecha_causacion: date) -> Decimal:
    """Factor (valor hora x factor) del concepto de hora extra vigente en
    `fecha_causacion`, segun la respuesta del despacho (Sprint 95,
    seguimiento): las horas extra festivas SI incorporan la tabla progresiva
    del recargo dominical/festivo de la Ley 2466/2025.

    - HED: 1.25 (25%) y HEN: 1.75 (75%), en cualquier fecha.
    - HEFD / HEFN: `1 + recargo festivo + 0.25` y `1 + recargo festivo + 0.75`,
      con el recargo festivo vigente en la fecha
      (`porcentaje_recargo_dominical_festivo`):
      hasta 30/06/2025 (75%): 2.00 / 2.50; Tramo 1 (80%): 2.05 / 2.55;
      Tramo 2 (90%): 2.15 / 2.65; Tramo 3 (100%): 2.25 / 2.75.

    Acepta el concepto como `ConceptoHoraExtra` o como su codigo en texto
    ("HEFD").
    """
    try:
        concepto = ConceptoHoraExtra(concepto)
    except ValueError as exc:
        raise ValueError(f"Concepto de hora extra desconocido: {concepto!r}.") from exc

    if concepto in _FACTORES_HORA_EXTRA_ORDINARIA:
        return _FACTORES_HORA_EXTRA_ORDINARIA[concepto]

    recargo_festivo = porcentaje_recargo_dominical_festivo(fecha_causacion) / Decimal("100")
    if concepto is ConceptoHoraExtra.HEFD:
        return Decimal("1") + recargo_festivo + _RECARGO_HORA_EXTRA_DIURNA
    return Decimal("1") + recargo_festivo + _RECARGO_HORA_EXTRA_NOCTURNA


def liquidar_hora_extra(
    concepto, numero_horas, valor_hora_ordinaria, fecha_causacion: date
) -> Decimal:
    """Liquida horas extra con el factor legal vigente en `fecha_causacion`:
    `horas x valor_hora x factor_hora_extra(concepto, fecha_causacion)`,
    redondeado a centavos. Ver `factor_hora_extra` para la tabla de factores
    y el tratamiento de HEFD/HEFN anteriores al 01/07/2025."""
    numero_horas = Decimal(str(numero_horas))
    valor_hora_ordinaria = Decimal(str(valor_hora_ordinaria))
    factor = factor_hora_extra(concepto, fecha_causacion)
    _validar_comunes(numero_horas, valor_hora_ordinaria, factor)

    return Rounding.money(numero_horas * valor_hora_ordinaria * factor)


def liquidar_hora_extra_con_porcentaje_manual(
    concepto,
    numero_horas,
    valor_hora_ordinaria,
    fecha_causacion: date,
    porcentaje_manual=None,
) -> tuple[Decimal, Decimal]:
    """Liquida una fila de horas extra registrada en una liquidacion Laboral
    y retorna `(monto, factor_aplicado)`.

    Desde el 27/11/2026 el factor siempre lo resuelve el motor segun el
    concepto y la fecha (`factor_hora_extra`), tambien antes del 01/07/2025.
    `porcentaje_manual` se conserva solo por compatibilidad con filas guardadas
    antes de ese cambio y se ignora.
    """
    factor = factor_hora_extra(concepto, fecha_causacion)
    monto = liquidar_hora_extra(concepto, numero_horas, valor_hora_ordinaria, fecha_causacion)
    return monto, factor
