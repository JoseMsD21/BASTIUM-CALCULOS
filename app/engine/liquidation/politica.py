"""Politica de causacion de interes de `LiquidationCore`."""

from enum import Enum


class PoliticaCausacion(Enum):
    """Como se acumula y redondea el interes entre dos eventos.

    LEGADA_DIARIA_REDONDEADA (historico, bit a bit; solo para reproducir documentos viejos):
        cada dia se calcula `capital * tasa_diaria` con la tasa cuantizada a 12 decimales
        (`Rate.decimal()`) y el resultado de CADA DIA se redondea a centavos antes de
        sumarse. Medido en la auditoria 2026-11-12 (capital COP 10.000.000, 6 % anual
        lineal, 366 dias): el motor daba 601.645,44 frente a 601.643,84 de la formula
        `capital x 6 % x 366/365` (+1,60); con COP 1.000.000 daba -1,30. El sesgo es de
        pesos, pero hace que la liquidacion no sea reproducible a mano por el juez o la
        contraparte.

    EXACTA_POR_PERIODO (default desde el Sprint 131, bloque B):
        se suma `capital * tasa_diaria` SIN redondear (tasa de precision completa, contexto
        forense de 50 digitos) y se redondea UNA sola vez por tramo entre eventos, a
        centavos con ROUND_HALF_UP. Es lo que reproduce una hoja de calculo o un calculo
        manual de `capital x tasa x dias / base`.
    """

    LEGADA_DIARIA_REDONDEADA = "LEGADA_DIARIA_REDONDEADA"
    EXACTA_POR_PERIODO = "EXACTA_POR_PERIODO"


class PagoAnticipadoModo(Enum):
    """Que se hace con un abono que llega cuando no hay nada exigible que pagar
    (Sprint 131, bloque E; respuesta del despacho del 27/11/2026, Sprint 118 P4;
    Art. 1552 C.C.: lo pagado antes del plazo no esta sujeto a restitucion).

    IMPUTAR (default): el abono se imputa a la(s) cuota(s) que vencen despues, por
        orden de vencimiento, y reduce el capital futuro (y con el, sus intereses).
    SALDO_A_FAVOR: se registra como saldo a favor del deudor y se aplica en la fecha
        de vencimiento de la cuota. Es la alternativa visible del parametro.

    Las dos dejan el mismo capital neto en cada vencimiento; cambia como se rotula en
    la alerta y en el dictamen.
    """

    IMPUTAR = "IMPUTAR"
    SALDO_A_FAVOR = "SALDO_A_FAVOR"


ALERTA_NO_SUMA_INDEXACION_INTERESES = (
    "Indexación e intereses moratorios no se suman sobre el mismo capital"
)

BANNER_VISTAS_NO_SUMABLES = (
    "Indexación e intereses moratorios compensan el mismo fenómeno; no se suman salvo "
    "orden expresa de la providencia."
)


def permitir_suma_indexacion_intereses(
    area: str, *, interes_civil_sobre_indexado: bool, orden_expresa: str | None = None
) -> bool:
    """`permitir_suma_indexacion_intereses` (Sprint 131, bloque M; respuesta del despacho
    del 29/11/2026, repregunta 131 P2 y Sprint 120 P8).

    FALSO para los intereses moratorios laborales (art. 65 CST), pensionales y comerciales
    (art. 884 C.Co.): la indexación y los moratorios no se suman sobre el mismo capital y
    se muestran como vistas separadas. VERDADERO para el interés civil legal del 6 %
    calculado sobre el capital ya indexado (art. 1617 C.C.; Suma Única, Sprint 104), que
    en Comercial es el modo con pacto expreso de indexación. VERDADERO también en
    cualquier área cuando la providencia ordena expresamente ambos conceptos
    (`orden_expresa` con texto). Las demás áreas no cambian.
    """
    if orden_expresa and orden_expresa.strip():
        return True
    if area in ("LABORAL", "PENSIONAL"):
        return False
    if area == "COMERCIAL":
        return interes_civil_sobre_indexado
    return True


def aviso_suma_ordenada(orden_expresa: str | None) -> str | None:
    """Aviso que imprime la orden que justifica sumar indexación e intereses (P8)."""
    if not orden_expresa or not orden_expresa.strip():
        return None
    return (
        "Suma de indexación e intereses moratorios por orden expresa de la providencia: "
        f"{orden_expresa.strip()}"
    )
