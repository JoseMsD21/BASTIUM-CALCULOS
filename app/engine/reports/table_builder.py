from decimal import Decimal

from app.core.formato import formatear_moneda, formatear_porcentaje, formatear_tasa_periodo
from app.engine.liquidation.result import LiquidationResult


class ReportTableBuilder:
    """
    Capa de presentación:
    Transforma el rigor matemático del LiquidationResult en una matriz
    de diccionarios formateados, listos para ser inyectados en PDF, Excel o UI.
    """

    def build_matrix(self, result: LiquidationResult) -> list[dict[str, str]]:
        matrix = []

        for item in result.items:
            concepto = item.concept
            if item.prescrita:
                # Sprint 42: decision del despacho -- la obligacion prescrita se sigue
                # incluyendo en el calculo (no se excluye del total), solo se marca
                # informativamente en el texto para que el abogado la note al leer el
                # reporte. "prescrita" (booleano) tambien queda expuesto aparte para que
                # pdf.py/word.py puedan resaltar la fila sin tener que parsear el texto.
                concepto = f"⚠ {concepto} — Obligación prescrita, no exigible"
            row = {
                "fecha": item.date.strftime("%d/%m/%Y"),
                "concepto": concepto,
                "base_capital": self._format_currency(item.capital_base),
                "tasa": self._format_percent(item.interest_rate),
                # Hallazgo del despacho (01/12/2026): la tasa de la fila es DIARIA (o
                # mensual en tramo a tramo); con dos decimales un 6 % anual se veia
                # "0,02 %". Los documentos usan esta version de seis decimales.
                "tasa_periodo": formatear_tasa_periodo(item.interest_rate),
                "interes": self._format_currency(item.interest_amount),
                "indexacion": self._format_currency(item.indexation_amount),
                "pago": self._format_currency(item.payment_amount),
                # El estado resultante después del evento
                "saldo_capital": self._format_currency(item.balance.debt.principal),
                "saldo_interes": self._format_currency(item.balance.debt.interest),
                "saldo_total": self._format_currency(item.balance.debt.total()),
                "prescrita": item.prescrita,
                # Sprint 46: mismo patron que "prescrita" (Sprint 42) -- siempre
                # presente en la fila, formateada en "$0.00" cuando no aplica.
                # Los consumidores (pdf.py/word.py) deciden si la muestran.
                "saldo_a_favor": self._format_currency(item.saldo_a_favor),
            }
            matrix.append(row)

        return matrix

    def _format_currency(self, value: Decimal) -> str:
        # Sprint 129: formato unico compartido con la pantalla (app/core/formato.py).
        return formatear_moneda(value)

    def _format_percent(self, value: Decimal) -> str:
        return formatear_porcentaje(value)
