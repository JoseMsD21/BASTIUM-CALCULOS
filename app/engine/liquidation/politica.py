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
