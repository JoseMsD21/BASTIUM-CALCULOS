from datetime import date
from decimal import Decimal, InvalidOperation

from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
)

import database.session as session_module
from app.core.formato import formatear_moneda
from app.engine.labor.horas_extra import (
    ConceptoHoraExtra,
    factor_hora_extra,
    horas_mensuales_ley_2101,
    valor_hora_ordinaria,
)
from app.views.fecha_widgets import crear_campo_fecha
from app.views.form_utils import FormDialogBase, hacer_redimensionable
from app.views.icons import icon
from database.models import HoraExtraLaboral, Obligacion

ETIQUETAS_CONCEPTO_HORA_EXTRA = {
    ConceptoHoraExtra.HED: "Hora extra diurna (HED)",
    ConceptoHoraExtra.HEN: "Hora extra nocturna (HEN)",
    ConceptoHoraExtra.HEFD: "Hora extra dominical/festiva diurna (HEFD)",
    ConceptoHoraExtra.HEFN: "Hora extra dominical/festiva nocturna (HEFN)",
}


def _decimal_positivo(texto: str, nombre: str) -> Decimal:
    try:
        valor = Decimal(texto.strip())
    except InvalidOperation as error:
        raise ValueError(f"{nombre} debe ser un numero valido.") from error
    if not valor.is_finite() or valor <= Decimal("0"):
        raise ValueError(f"{nombre} debe ser mayor que cero.")
    return valor


def _formatear_factor(factor: Decimal) -> str:
    return f"{factor.normalize():f}".replace(".", ",")


_INICIO_LEY_2101 = date(2023, 7, 15)
_MENSAJE_ANTES_LEY_2101 = (
    "Sin valor sugerido: el divisor antes del 15/07/2023 está pendiente de "
    "confirmar con el despacho; digite el valor de la hora"
)


class HoraExtraLaboralFormDialog(FormDialogBase):
    """Horas extra de un contrato Laboral (Sprint 95, conexion a la UI) --
    mismo patron que `DescuentoLaboralFormDialog`: cada fila guardada es un
    `HoraExtraLaboral` hijo de la obligacion, y `LaboralStrategy` la liquida
    como rubro propio con el factor del motor `app/engine/labor/horas_extra.py`
    vigente en la fecha de causacion.

    El valor de la hora ordinaria se puede dejar vacio: entonces se calcula como
    salario del contrato / horas mensuales de la Ley 2101 vigentes en la fecha
    de causacion (235, 230, 220 o 210; respuesta del despacho del 27/11/2026) y
    se guardan todos los decimales. Si se digita, prevalece lo digitado.

    El factor lo fija siempre el motor segun el concepto y la fecha (HEFD/HEFN
    antes del 01/07/2025: 2,00 y 2,50, respuesta del despacho del 27/11/2026);
    el usuario ya no digita ningun porcentaje.
    """

    def __init__(self, obligacion_id: int, parent=None):
        super().__init__(parent)
        hacer_redimensionable(self)
        self.setWindowTitle("Agregar horas extra")
        self._obligacion_id = obligacion_id

        self.combo_concepto = QComboBox()
        for concepto, etiqueta in ETIQUETAS_CONCEPTO_HORA_EXTRA.items():
            self.combo_concepto.addItem(etiqueta, userData=concepto.value)

        self.campo_fecha_causacion = crear_campo_fecha()
        self.campo_fecha_causacion.setCalendarPopup(True)
        self.campo_fecha_causacion.setToolTip(
            "Fecha en que se causaron las horas: define el factor de la Ley 2466 de 2025. "
            "Si un periodo cruza un cambio de tramo (1 de julio), registre una fila por tramo."
        )
        self.campo_horas = QLineEdit()
        self.campo_horas.setToolTip("Cantidad de horas extra de este concepto (ej. 10 o 2.5).")
        self.campo_valor_hora = QLineEdit()
        self.campo_valor_hora.setToolTip(
            "Valor de la hora ordinaria de trabajo, sin recargo (ej. 10000). "
            "Si lo deja vacio se calcula con el salario del contrato y las horas mensuales "
            "de la Ley 2101 vigentes en la fecha de causación."
        )
        self.etiqueta_valor_hora_sugerido = QLabel()
        self.etiqueta_valor_hora_sugerido.setWordWrap(True)
        self.etiqueta_factor = QLabel()
        self.etiqueta_factor.setWordWrap(True)

        self.boton_guardar = QPushButton("Guardar")
        self.boton_guardar.setIcon(icon("save"))
        self.boton_guardar.setProperty("class", "primary")
        self.boton_guardar.setDefault(True)
        self.boton_guardar.clicked.connect(self._guardar_y_cerrar)
        self.atajo_guardar = QShortcut(QKeySequence("Ctrl+S"), self)
        self.atajo_guardar.activated.connect(self._guardar_y_cerrar)

        self._layout_formulario = QFormLayout()
        self._layout_formulario.addRow("Concepto", self.combo_concepto)
        self._layout_formulario.addRow("Fecha de causación", self.campo_fecha_causacion)
        self._layout_formulario.addRow("Cantidad de horas", self.campo_horas)
        self._layout_formulario.addRow("Valor hora ordinaria", self.campo_valor_hora)
        self._layout_formulario.addRow("Hora sugerida", self.etiqueta_valor_hora_sugerido)
        self._layout_formulario.addRow("Factor aplicado", self.etiqueta_factor)
        self._layout_formulario.addRow(self.boton_guardar)
        self.setLayout(self._layout_formulario)

        self.combo_concepto.currentIndexChanged.connect(self._actualizar_factor)
        self.campo_fecha_causacion.dateChanged.connect(self._actualizar_factor)
        self.campo_fecha_causacion.dateChanged.connect(self._actualizar_valor_hora_sugerido)
        self._actualizar_factor()
        self._actualizar_valor_hora_sugerido()

    def _fecha_causacion(self) -> date:
        qdate = self.campo_fecha_causacion.date()
        return date(qdate.year(), qdate.month(), qdate.day())

    def _actualizar_factor(self) -> None:
        factor = factor_hora_extra(self.combo_concepto.currentData(), self._fecha_causacion())
        self.etiqueta_factor.setText(
            f"{_formatear_factor(factor)} (valor hora x {_formatear_factor(factor)})"
        )

    def _salario_del_contrato(self) -> Decimal:
        session = session_module.get_session()
        try:
            obligacion = session.get(Obligacion, self._obligacion_id)
            return obligacion.valor if obligacion is not None else Decimal("0")
        finally:
            session.close()

    def _actualizar_valor_hora_sugerido(self) -> None:
        fecha = self._fecha_causacion()
        if fecha < _INICIO_LEY_2101:
            self.etiqueta_valor_hora_sugerido.setText(_MENSAJE_ANTES_LEY_2101)
            return
        valor = valor_hora_ordinaria(self._salario_del_contrato(), fecha)
        self.etiqueta_valor_hora_sugerido.setText(
            f"{formatear_moneda(valor)} (salario del contrato ÷ "
            f"{horas_mensuales_ley_2101(fecha)} horas mensuales, Ley 2101 de 2021)"
        )

    def _valor_hora(self) -> Decimal:
        if not self.campo_valor_hora.text().strip():
            if self._fecha_causacion() < _INICIO_LEY_2101:
                raise ValueError(
                    "Digite el valor de la hora: el divisor antes del 15/07/2023 está "
                    "pendiente de confirmar con el despacho."
                )
            valor = valor_hora_ordinaria(self._salario_del_contrato(), self._fecha_causacion())
            if valor <= Decimal("0"):
                raise ValueError("El valor de la hora debe ser mayor que cero.")
            return valor
        return _decimal_positivo(self.campo_valor_hora.text(), "El valor de la hora")

    def guardar(self) -> int:
        numero_horas = _decimal_positivo(self.campo_horas.text(), "La cantidad de horas")
        valor_hora = self._valor_hora()

        session = session_module.get_session()
        try:
            hora_extra = HoraExtraLaboral(
                obligacion_id=self._obligacion_id,
                concepto=self.combo_concepto.currentData(),
                fecha_causacion=self._fecha_causacion(),
                numero_horas=numero_horas,
                valor_hora=valor_hora,
            )
            session.add(hora_extra)
            session.commit()
            return hora_extra.id
        finally:
            session.close()
