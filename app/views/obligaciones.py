from datetime import date
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QDate
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

import database.session as session_module
from app.core.constants import (
    CATEGORIAS_CIVIL_FAMILIA,
    CATEGORIAS_COMERCIAL,
    CATEGORIAS_HONORARIOS,
    CATEGORIAS_LABORAL,
    CATEGORIAS_SANCIONATORIO,
    CATEGORIAS_TRIBUTARIO,
)
from app.engine.civil.fruto_civil import parsear_expensas, parsear_mejoras
from app.engine.indexation.historical_index import get_smlmv_for_year
from app.engine.indexation.smlmv_to_uvt import FECHA_CORTE_SMLMV_A_UVT
from app.engine.labor.prescripcion_laboral import ACCIONES_LABORALES_POR_VALOR
from app.engine.labor.salario_domestico import salario_diario_a_mensual
from app.engine.tax.tope_suspensivo import (
    calcular_fecha_reanudacion_interes,
    calcular_fecha_tope_24m,
    estimar_fecha_ejecutoria,
)
from app.services.areas_parametro import (
    descripcion_termino,
    opciones_tipo_accion_proceso_por_area,
)
from app.services.recurrencia_fechas_fijas import (
    deserializar_fechas_anuales,
    serializar_fechas_anuales,
)
from app.services.vigencia_alimentos import (
    calcular_vigencia_alimentos,
    validar_fecha_corte_beneficiario_obligatoria,
)
from app.views.fecha_widgets import (
    CampoFechaOpcional,
    SelectorFechasAnuales,
    crear_campo_fecha,
    formatear_fecha,
)
from app.views.form_utils import (
    FormDialogBase,
    agregar_ayuda,
    guardar_o_actualizar,
    hacer_redimensionable,
    set_row_visible,
)
from app.views.icons import icon
from database.models import (
    AreaDerecho,
    Beneficiario,
    Expediente,
    Obligacion,
    TipoBeneficiario,
    TipoContratoLaboral,
    TipoObligacion,
    TipoReajusteAnual,
    TipoRecurrencia,
)


class ObligacionFormDialog(FormDialogBase):
    # Campos condicionales por area que `Obligacion` siempre espera recibir (aunque sea
    # en None) -- cada `_parse_campos_<area>()` solo devuelve las claves que esa area
    # necesita sobreescribir; el resto queda en su valor por defecto de aqui (Sprint 22,
    # deduplicacion de guardar()).
    _CAMPOS_AREA_POR_DEFECTO = {
        "tasa_moratoria_anual": None,
        "fecha_vencimiento": None,
        "ibc_vigente_anual": None,
        "cantidad_smlmv_uvt": None,
        "honorarios_fijos_pactados": None,
        "cuota_litis_pactada_pct": None,
        "beneficio_obtenido": None,
        "costas_pct_manual": None,
        "moneda": "COP",
        "trm_aplicable": None,
        "trm_fecha_referencia": None,
        "anatocismo_demanda_judicial": False,
        "anatocismo_fecha_acuerdo": None,
        "tipo_reajuste_anual": TipoReajusteAnual.NINGUNO,
        "tipo_recurrencia": TipoRecurrencia.MENSUAL,
        "fechas_anuales_fijas": None,
        # pacto_expreso_indexacion (Sprint 43): solo _parse_campos_comercial la
        # sobreescribe; el resto de areas que pasan por guardar() (Civil/Familia,
        # Sancionatorio, Honorarios) la dejan en False -- no tienen el checkbox.
        "pacto_expreso_indexacion": False,
        # fecha_referencia_canon/gasto_conservacion_mensual (Sprint 100): solo
        # los llena guardar() cuando la categoria es FRUTO_CIVIL (Civil/Familia);
        # en cualquier otro caso quedan en None (tambien al cambiar de
        # categoria una obligacion que antes era fruto civil).
        "fecha_referencia_canon": None,
        "gasto_conservacion_mensual": None,
        # Parametros del fruto civil (Sprint 131, bloque J): igual que los dos anteriores,
        # solo los llena guardar() para FRUTO_CIVIL; en el resto quedan en sus valores por defecto.
        "modo_buena_fe_frutos": "MALA_FE",
        "fecha_contestacion_frutos": None,
        "descuento_equidad_frutos": False,
        "base_costas_frutos": "TOTAL_FRUTOS",
        "avaluo_derecho_frutos": None,
        "expensas_frutos": None,
        "mejoras_frutos": None,
        "criterio_mejoras_frutos": "VALOR_OBRAS",
    }

    def __init__(
        self,
        expediente_id: int,
        area: str = "CIVIL_FAMILIA",
        parent=None,
        obligacion_id: int | None = None,
    ):
        super().__init__(parent)
        hacer_redimensionable(self)
        self.setWindowTitle("Editar obligacion" if obligacion_id else "Agregar obligacion")
        self._expediente_id = expediente_id
        self._area = area
        self._obligacion_id = obligacion_id
        self._iconos_advertencia: dict[QLineEdit, QLabel] = {}

        self.combo_tipo = QComboBox()
        self.combo_tipo.setToolTip(
            "Puntual: un solo hecho con fecha de origen (ej. una factura vencida). "
            "Recurrente: pagos periodicos con fecha de inicio y dia de pago fijo "
            "(ej. cuota alimentaria mensual)."
        )
        self.combo_tipo.addItem("Puntual", userData="PUNTUAL")
        if self._area not in ("SANCIONATORIO", "HONORARIOS", "LABORAL", "TRIBUTARIO"):
            # Una multa, un cobro de honorarios o una liquidacion de contrato laboral
            # es siempre un hecho puntual (ver SancionatorioStrategy/HonorariosStrategy/
            # LaboralStrategy en area_strategy/, que rechazan RECURRENTE con ValueError)
            # -- no se ofrece la opcion en estas areas.
            self.combo_tipo.addItem("Recurrente", userData="RECURRENTE")

        self.combo_categoria = QComboBox()
        self.combo_categoria.setToolTip(
            "Categoria de la obligacion dentro del area elegida -- determina que reglas "
            "de liquidacion aplican (ej. 'Daño emergente' en Civil/Familia, 'Sancion por "
            "inexactitud' en Tributario)."
        )
        categorias_por_area = {
            "COMERCIAL": CATEGORIAS_COMERCIAL,
            "SANCIONATORIO": CATEGORIAS_SANCIONATORIO,
            "HONORARIOS": CATEGORIAS_HONORARIOS,
            "LABORAL": CATEGORIAS_LABORAL,
            "TRIBUTARIO": CATEGORIAS_TRIBUTARIO,
        }
        categorias = categorias_por_area.get(self._area, CATEGORIAS_CIVIL_FAMILIA)
        for codigo, etiqueta in categorias:
            self.combo_categoria.addItem(etiqueta, userData=codigo)

        self.campo_concepto = QLineEdit()
        self.campo_concepto.setToolTip(
            "Descripcion corta de la obligacion (ej. 'Cuota alimentaria noviembre 2025')."
        )
        self.campo_valor = QLineEdit()
        self.campo_valor.setToolTip(
            "Monto en pesos (o en la moneda elegida) sobre el que se calculan los intereses."
        )
        self.campo_tasa = QLineEdit("6.00")
        self.campo_tasa.setToolTip(
            "Tasa de interes pactada o aplicable, en porcentaje efectivo anual (%EA)."
        )

        self.campo_fecha_origen = crear_campo_fecha()
        self.campo_fecha_origen.setCalendarPopup(True)
        self.campo_fecha_origen.setToolTip(
            "Fecha en que se causo la obligacion puntual (ej. la fecha de la factura o "
            "del hecho dañoso). Los intereses se calculan desde este dia."
        )

        self.campo_fecha_inicio = crear_campo_fecha()
        self.campo_fecha_inicio.setCalendarPopup(True)
        self.campo_fecha_inicio.setToolTip(
            "Fecha del primer pago periodico. Ejemplo: 05/01/2024 si la primera cuota "
            "alimentaria vence ese dia."
        )
        self.campo_dia_pago = QSpinBox()
        self.campo_dia_pago.setRange(1, 28)
        self.campo_dia_pago.setValue(5)
        self.campo_dia_pago.setToolTip(
            "Dia del mes en que vence cada cuota periodica, entre 1 y 28. Ejemplo: 5 si "
            "la cuota alimentaria vence el dia 5 de cada mes."
        )

        # Reajuste anual (Sprint 41): solo aplica a una obligacion RECURRENTE de
        # Civil/Familia (cuota alimentaria) -- ver _actualizar_campos_visibles.
        # "Ninguno" primero y preseleccionado: mismo comportamiento que antes de
        # este sprint si el usuario no lo toca (default del modelo,
        # TipoReajusteAnual.NINGUNO).
        self.combo_tipo_reajuste_anual = QComboBox()
        self.combo_tipo_reajuste_anual.addItem("Ninguno", userData="NINGUNO")
        self.combo_tipo_reajuste_anual.addItem("SMMLV (Salario Minimo)", userData="SMMLV")
        self.combo_tipo_reajuste_anual.addItem(
            "IPC (Indice de Precios al Consumidor)", userData="IPC"
        )
        self.combo_tipo_reajuste_anual.setToolTip(
            "Civil/Familia: si se activa, el capital de cada cuota mensual se reajusta el "
            "1 de enero de cada año segun el indice elegido -- usar el boton 'Generar "
            "cuotas' del expediente despues de guardar para crear las cuotas mensuales "
            "reales. Laboral (Salarios dejados de percibir): el salario se reajusta el 1 "
            "de enero de cada año dentro del periodo DESDE/HASTA, sin necesidad de "
            "generar cuotas -- el calculo se hace de una sola vez al liquidar."
        )

        # Tipo de accion/proceso (Sprint 61): unifica prescripcion (TipoAccion) y
        # caducidad (PLAZOS_CADUCIDAD_MESES_CONOCIDOS) en un solo combo, filtrado por
        # area -- el area no cambia dentro del ciclo de vida de este dialogo (viene
        # fijo por el area del expediente), asi que se puebla una sola vez aqui, sin
        # necesidad de re-filtrar en _actualizar_campos_visibles como
        # combo_tipo_reajuste_anual (que ademas depende de si el tipo es RECURRENTE).
        # Hallazgo del despacho (01/12/2026): el abogado elige el PROCESO o el TITULO,
        # nunca el termino. La primera opcion (None) es el supuesto de siempre del
        # Dashboard: proceso ejecutivo. "ejecutiva" no se repite como opcion aparte;
        # una obligacion vieja guardada con "ejecutiva" abre en esa primera opcion,
        # que significa lo mismo. El termino aplicable lo muestra
        # `etiqueta_termino_aplicable` debajo del combo.
        self.combo_tipo_accion_proceso = QComboBox()
        self.combo_tipo_accion_proceso.addItem(
            "Proceso ejecutivo (el sistema lo asume si no elige otro)", userData=None
        )
        for valor, etiqueta in opciones_tipo_accion_proceso_por_area(AreaDerecho(self._area)):
            if valor == "ejecutiva":
                continue
            self.combo_tipo_accion_proceso.addItem(etiqueta, userData=valor)
        self.combo_tipo_accion_proceso.setToolTip(
            "Elija el proceso o el título con el que se cobra esta obligación. El sistema "
            "deduce solo el término de prescripción o caducidad y su norma, y con él "
            "calcula la alerta de vencimiento del Dashboard."
        )
        self.etiqueta_termino_aplicable = QLabel()
        self.etiqueta_termino_aplicable.setWordWrap(True)

        # Tipo de recurrencia y fechas anuales fijas (Sprint 73): igual que el
        # reajuste anual de arriba, solo aplica a una obligacion RECURRENTE de
        # Civil/Familia -- ver _actualizar_campos_visibles. "Mensual" primero y
        # preseleccionado: mismo comportamiento que antes de este sprint si el
        # usuario no lo toca (default del modelo, TipoRecurrencia.MENSUAL).
        self.combo_tipo_recurrencia = QComboBox()
        self.combo_tipo_recurrencia.addItem("Mensual (cuota cada mes)", userData="MENSUAL")
        self.combo_tipo_recurrencia.addItem(
            "Fechas anuales fijas (ej. gastos de vestuario)", userData="FECHAS_ANUALES_FIJAS"
        )
        self.combo_tipo_recurrencia.setToolTip(
            "Mensual: una cuota cada mes (cuota alimentaria tipica). Fechas anuales fijas: "
            "solo se causan obligaciones en las fechas (dia/mes) indicadas abajo, no una cuota "
            "mensual -- util para gastos que se repiten cada año en fechas concretas (ej. "
            "gastos de vestuario en junio, diciembre y el cumpleaños del beneficiario)."
        )
        # Sprint 106: widget estructurado Dia/Mes en vez del texto libre "MM-DD"
        # del Sprint 73 (respuesta del despacho: el texto libre es inviable). El
        # formato guardado no cambia -- ver app/views/fecha_widgets.py.
        self.campo_fechas_anuales_fijas = SelectorFechasAnuales()
        self.campo_fechas_anuales_fijas.setToolTip(
            "Fechas fijas de cada año (dia y mes), ej. 15 de junio, 15 de diciembre y el "
            "cumpleaños del beneficiario. Elija dia y mes y pulse 'Agregar'. El 29 de "
            "febrero se acepta: en los años no bisiestos la cuota se causa el 28 de "
            "febrero. El cumpleaños se ingresa aqui a mano -- no se deriva "
            "automaticamente de la fecha de nacimiento del beneficiario."
        )

        # Beneficiario (Sprint 74): captura opcional (grupo_beneficiario mas
        # abajo es checkable, desmarcado por defecto) de fecha de nacimiento,
        # tipo y campos condicionales del arbol de decision pedido por el
        # usuario -- niño / niño con discapacidad / conyuge / padres / otro. Ver
        # database/models.py::Beneficiario para el porque de la entidad propia
        # y app/services/vigencia_alimentos.py para las reglas de vigencia que
        # se calculan a partir de estos campos.
        self.check_es_el_demandante = QCheckBox("El beneficiario es el/la demandante")
        self.check_es_el_demandante.setToolTip(
            "Marca si la persona que recibe los alimentos es la misma parte "
            "demandante del expediente, en vez de una persona distinta (ej. "
            "un hijo menor)."
        )
        self.combo_tipo_beneficiario = QComboBox()
        self.combo_tipo_beneficiario.addItem("Niño (sin discapacidad)", userData="NINO")
        self.combo_tipo_beneficiario.addItem("Niño con discapacidad", userData="NINO_DISCAPACIDAD")
        self.combo_tipo_beneficiario.addItem("Cónyuge", userData="CONYUGE")
        self.combo_tipo_beneficiario.addItem("Padres", userData="PADRES")
        self.combo_tipo_beneficiario.addItem("Otro (donante, abuelos, etc.)", userData="OTRO")
        self.combo_tipo_beneficiario.setToolTip(
            "Determina la regla de vigencia que se calcula automaticamente: niño "
            "sin discapacidad (hasta 18/25 años segun si estudia), niño con "
            "discapacidad permanente (vitalicio). Cónyuge/padres/otro no tienen "
            "un criterio automatico confirmado -- el sistema no calcula una "
            "fecha de fin para estos casos, requieren evaluacion caso a caso."
        )
        self.campo_nombre_beneficiario = QLineEdit()
        self.campo_nombre_beneficiario.setToolTip("Nombre completo de quien recibe los alimentos.")
        self.campo_fecha_nacimiento_beneficiario = crear_campo_fecha()
        self.campo_fecha_nacimiento_beneficiario.setCalendarPopup(True)
        self.campo_fecha_nacimiento_beneficiario.setToolTip(
            "Fecha de nacimiento del beneficiario -- el sistema calcula su edad "
            "y, para un niño sin discapacidad, la fecha en que la obligacion "
            "deja de estar vigente."
        )
        self.check_estudia = QCheckBox(
            "Estudia una carrera profesional/técnica/tecnológica (extiende la vigencia a 25 años)"
        )
        self.check_estudia.setToolTip(
            "Solo aplica a un beneficiario Niño (sin discapacidad): si estudia, "
            "la obligacion sigue vigente hasta los 25 años en vez de los 18."
        )
        self.check_discapacidad_permanente = QCheckBox(
            "La discapacidad es permanente (obligación vitalicia)"
        )
        self.check_discapacidad_permanente.setToolTip(
            "Solo aplica a un beneficiario Niño con discapacidad: si la "
            "discapacidad es permanente, la obligacion es vitalicia (sin fecha "
            "de fin). Si no se marca, el sistema no calcula una fecha de fin "
            "automatica -- requiere evaluacion caso a caso."
        )
        self.campo_relacion_demandante = QLineEdit()
        self.campo_relacion_demandante.setToolTip(
            "Relacion del beneficiario con la parte demandante (ej. 'hijo', "
            "'cónyuge', 'madre'). Opcional, solo descriptivo -- no afecta el "
            "calculo de vigencia."
        )
        self.label_vigencia_beneficiario = QLabel()
        self.label_vigencia_beneficiario.setWordWrap(True)
        self.label_vigencia_beneficiario.setToolTip(
            "Vista previa del calculo de vigencia con la fecha de corte del "
            "expediente como referencia -- el resultado real puede variar segun "
            "la fecha de corte que se use al liquidar."
        )

        # Fecha de corte obligatoria (Sprint 74, respuesta del despacho
        # 22/08/2026): cuando la vigencia del beneficiario NO es determinable
        # automaticamente (Cónyuge/Padres/Otro, o Niño con discapacidad SIN
        # marcar permanente), el despacho exige que el usuario proporcione la
        # fecha de corte el mismo, "porque requiere una fecha de exoneracion
        # dictada por la autoridad" -- nunca se asume por defecto. Visible
        # solo cuando aplica (ver _actualizar_vigencia_beneficiario), gatillado
        # por un checkbox explicito en vez de aceptar en silencio el valor por
        # defecto del QDateEdit (mismo criterio de rigor que el resto de la
        # app: nunca inventar un dato legal sin que el usuario lo confirme).
        self.check_fecha_corte_beneficiario = QCheckBox(
            "La autoridad ya fijó la fecha de corte/exoneración"
        )
        self.check_fecha_corte_beneficiario.setToolTip(
            "Obligatorio cuando la vigencia no es determinable automaticamente "
            "(Cónyuge/Padres/Otro, o Niño con discapacidad no permanente): el "
            "sistema no puede calcular esta fecha por si solo, la debe "
            "proporcionar el usuario segun la decision de la autoridad."
        )
        self.campo_fecha_corte_beneficiario = crear_campo_fecha()
        self.campo_fecha_corte_beneficiario.setCalendarPopup(True)
        self.campo_fecha_corte_beneficiario.setEnabled(False)
        self.campo_fecha_corte_beneficiario.setToolTip(
            "Fecha de corte/exoneración fijada por la autoridad para esta "
            "obligación -- topa la generación de cuotas igual que la vigencia "
            "automática de un Niño beneficiario."
        )
        self.check_fecha_corte_beneficiario.toggled.connect(
            self.campo_fecha_corte_beneficiario.setEnabled
        )

        self.campo_tasa_moratoria = QLineEdit("24.00")
        self.campo_tasa_moratoria.setToolTip(
            "Tasa de interes que se cobra automaticamente despues del vencimiento (mora), "
            "en porcentaje efectivo anual."
        )
        self.campo_fecha_vencimiento = crear_campo_fecha()
        self.campo_fecha_vencimiento.setCalendarPopup(True)
        self.campo_fecha_vencimiento.setToolTip(
            "Fecha pactada de pago de la obligacion comercial; despues de esta fecha se "
            "aplica la tasa moratoria en vez de la tasa efectiva anual pactada."
        )
        self.campo_ibc_vigente = QLineEdit()
        self.campo_ibc_vigente.setToolTip(
            "Interes Bancario Corriente vigente certificado por la Superfinanciera, usado "
            "para el tope de usura (Art. 884 C.Co.)."
        )
        self.check_anatocismo_demanda_judicial = QCheckBox(
            "Demanda judicial (habilita anatocismo, Art. 886 C.Co.)"
        )
        self.check_anatocismo_demanda_judicial.setToolTip(
            "El anatocismo (interes sobre interes) solo aplica en materia comercial si hay "
            "una demanda judicial en curso."
        )
        self.check_anatocismo_acuerdo = QCheckBox("¿Hay acuerdo posterior de capitalización?")
        self.check_anatocismo_acuerdo.setToolTip(
            "Marca si existe un acuerdo posterior a la demanda que autoriza capitalizar "
            "intereses sobre intereses (anatocismo convencional, Art. 886 C.Co.)."
        )
        self.campo_anatocismo_fecha_acuerdo = crear_campo_fecha()
        self.campo_anatocismo_fecha_acuerdo.setCalendarPopup(True)
        self.campo_anatocismo_fecha_acuerdo.setToolTip(
            "Fecha del acuerdo posterior que autoriza el anatocismo; desde esa fecha "
            "empieza a capitalizarse el interes sobre interes."
        )

        self.combo_moneda = QComboBox()
        self.combo_moneda.setToolTip(
            "Moneda en que esta pactada la obligacion. Si elige USD, debe indicar la TRM "
            "aplicable para convertir a pesos."
        )
        self.combo_moneda.addItem("COP (peso colombiano)", userData="COP")
        self.combo_moneda.addItem("USD (dolar)", userData="USD")
        self.campo_trm_aplicable = QLineEdit()
        self.campo_trm_aplicable.setToolTip(
            "Tasa Representativa del Mercado (COP por USD) aplicable en la fecha de referencia."
        )
        self.campo_trm_fecha_referencia = crear_campo_fecha()
        self.campo_trm_fecha_referencia.setCalendarPopup(True)
        self.campo_trm_fecha_referencia.setToolTip(
            "Fecha de la TRM certificada por el Banco de la Republica que se usa para la "
            "conversion. Ejemplo: la fecha de origen de la obligacion."
        )

        self.campo_cantidad_smlmv_uvt = QLineEdit()
        self.campo_cantidad_smlmv_uvt.setToolTip(
            "Cantidad de Salarios Minimos Legales Mensuales Vigentes (SMLMV) o Unidades de "
            "Valor Tributario (UVT) sobre la que se calcula la multa."
        )
        # Indicador de transparencia (Sprint 45): la unidad (SMLMV o UVT) que se aplica
        # depende de la fecha de origen del hecho sancionatorio (Ley 1955/2019 art. 49,
        # corte 2020-01-01) -- ver `resolver_base_sancion` en
        # app/engine/indexation/smlmv_to_uvt.py, que ya resuelve esa regla para el
        # calculo. Aqui solo se muestra el resultado; se reutiliza la constante
        # `FECHA_CORTE_SMLMV_A_UVT` de ese modulo para no duplicar la fecha de corte.
        self.label_unidad_smlmv_uvt = QLabel()
        self.label_unidad_smlmv_uvt.setToolTip(
            "Segun la fecha de origen, la cantidad de arriba se interpreta como SMLMV "
            "(antes del 01/01/2020) o como UVT (desde esa fecha), segun la Ley 1955 de "
            "2019, art. 49."
        )

        self.campo_honorarios_fijos = QLineEdit()
        self.campo_honorarios_fijos.setToolTip(
            "Valor fijo pactado por honorarios, adicional a (o en vez de) la cuota "
            "litis. Ejemplo: $500.000 de anticipo de honorarios."
        )
        self.campo_cuota_litis_pct = QLineEdit()
        self.campo_cuota_litis_pct.setToolTip(
            "Porcentaje del beneficio obtenido por el cliente pactado como honorarios "
            "(cuota litis), entre 0% y 100%."
        )
        self.campo_beneficio_obtenido = QLineEdit()
        self.campo_beneficio_obtenido.setToolTip(
            "Valor del beneficio economico obtenido por el cliente en el proceso, base "
            "para calcular la cuota litis pactada. Ejemplo: $20.000.000 recuperados en "
            "la sentencia."
        )
        self.campo_costas_pct = QLineEdit()
        self.campo_costas_pct.setToolTip(
            "Porcentaje adicional por costas judiciales a cargo de la parte vencida, si se "
            "pacto o decreto."
        )
        self.check_aplica_indexacion_ipc = QCheckBox(
            "Aplica indexación IPC (corrección monetaria)"
        )
        self.check_aplica_indexacion_ipc.setToolTip(
            "Corrige el valor historico de la obligacion con el Indice de Precios al "
            "Consumidor (IPC) antes de calcular intereses."
        )
        self.check_interes_sobre_capital_indexado = QCheckBox(
            "Interés sobre capital ya indexado (algoritmo Suma Única / Ley 80 de 1993)"
        )
        self.check_interes_sobre_capital_indexado.setToolTip(
            "Calcula el interes sobre el capital ya indexado, en vez de sobre el capital "
            "historico (algoritmo de Suma Unica, Ley 80 de 1993)."
        )
        # Sprint 131, bloque E: pagos anticipados (respuesta del despacho del 27/11/2026,
        # Sprint 118 P4, Art. 1552 C.C.). Por defecto el abono anticipado se imputa a la
        # cuota mas proxima; el abogado puede dejarlo como saldo a favor.
        self.combo_pago_anticipado_modo = QComboBox()
        self.combo_pago_anticipado_modo.addItem(
            "Imputar a la cuota más próxima (por defecto)", "IMPUTAR"
        )
        self.combo_pago_anticipado_modo.addItem(
            "Saldo a favor, aplicado en la fecha de vencimiento", "SALDO_A_FAVOR"
        )
        self.combo_pago_anticipado_modo.setToolTip(
            "Qué hacer con un abono hecho antes de que haya algo exigible (Art. 1552 C.C.)."
        )
        self.check_mutuo_con_intereses_pactados = QCheckBox(
            "Mutuo con intereses pactados (alerta de pago anticipado)"
        )
        self.check_mutuo_con_intereses_pactados.setToolTip(
            "Si es un mutuo con intereses remuneratorios, un pago anticipado puede perjudicar "
            "al acreedor (Art. 1554 y 2229 C.C.): se agrega una alerta y usted decide."
        )
        # pacto_expreso_indexacion (Sprint 43, solo Comercial): habilita el modo (b) de
        # la regla XOR del despacho -- capital indexado por IPC + interes civil puro 6%
        # anual, EN VEZ DE la tasa comercial (que ya incorpora inflacion). Sin este
        # pacto, marcar "Aplica indexación IPC" en Comercial se rechaza al liquidar
        # (ver ComercialStrategy._validar_obligacion_comercial).
        self.check_pacto_expreso_indexacion = QCheckBox(
            "Pacto expreso de indexación IPC en el título (Art. 884 C.Co.)"
        )
        self.check_pacto_expreso_indexacion.setToolTip(
            "Solo con este pacto expreso en el titulo es valido reemplazar la tasa "
            "comercial por capital indexado (IPC) + interes civil puro del 6% anual, en "
            "vez de acumular IPC a la tasa comercial (que ya incorpora inflacion)."
        )
        # protegida_inflacion_uvr (Sprint 43, solo Tributario): prohibicion de doble
        # cobro -- si el titulo/tasa de esta obligacion ya incorpora su propia
        # proteccion inflacionaria (ej. UVR), no se puede aplicar ADEMAS la indexacion
        # IPC automatica del Art. 867-1 E.T. sobre el mismo capital.
        self.check_protegida_inflacion_uvr = QCheckBox(
            "El título/tasa ya incorpora protección inflacionaria propia (ej. UVR)"
        )
        self.check_protegida_inflacion_uvr.setToolTip(
            "Si esta obligacion ya esta protegida contra la inflacion por su propia tasa "
            "o unidad (ej. UVR), la liquidacion bloquea con error cualquier intento de "
            "aplicar ADEMAS la indexacion IPC del Art. 867-1 E.T. sobre el mismo capital "
            "(evita doble cobro)."
        )
        # Tope suspensivo por demanda contenciosa (Sprint 84 seguimiento, solo
        # Tributario). El despacho pidio los 4 campos como "obligatorios en el
        # formulario"; se interpretan como obligatorios SOLO cuando hay demanda
        # (esta casilla marcada): una obligacion tributaria sin demanda no tiene
        # fecha de admision ni de sentencia. fecha_tope_24m y
        # fecha_reanudacion_interes se calculan (etiquetas de solo lectura), no
        # se capturan -- ver app/engine/tax/tope_suspensivo.py.
        self.check_demanda_contenciosa = QCheckBox(
            "Hay demanda ante lo contencioso administrativo"
        )
        self.check_demanda_contenciosa.setToolTip(
            "Marca si la obligacion esta en discusion ante lo contencioso "
            "administrativo: desde el dia siguiente al mes 24 de admitida la demanda "
            "el interes moratorio se suspende hasta la ejecutoria de la providencia "
            "que pone fin al proceso (art. 634, par. 2 E.T.)."
        )
        self.campo_fecha_admision_demanda = crear_campo_fecha()
        self.campo_fecha_admision_demanda.setCalendarPopup(True)
        self.campo_fecha_admision_demanda.setToolTip(
            "Fecha del auto que admitio la demanda ante lo contencioso administrativo."
        )
        self.label_fecha_tope_24m = QLabel()
        self.label_fecha_tope_24m.setToolTip(
            "Calculada: fecha de admision de la demanda + 24 meses. Desde el dia "
            "siguiente deja de causarse el interes moratorio."
        )
        self.campo_fecha_notificacion_sentencia = CampoFechaOpcional()
        self.campo_fecha_notificacion_sentencia.setToolTip(
            "Fecha de notificacion de la sentencia que resolvio la demanda. Opcional: "
            "sin sentencia la suspension queda en curso."
        )
        self.campo_fecha_ejecutoria = CampoFechaOpcional()
        self.campo_fecha_ejecutoria.setToolTip(
            "Fecha de ejecutoria de la constancia secretarial. Opcional: si falta y hay "
            "notificacion, se estima (10 dias habiles de apelacion mas un dia habil)."
        )
        self.label_fecha_reanudacion_interes = QLabel()
        self.label_fecha_reanudacion_interes.setToolTip(
            "Calculada: el dia siguiente a la ejecutoria (constancia o estimada). "
            "Desde ese dia el interes moratorio vuelve a causarse."
        )

        self.campo_base_sancion = QLineEdit()
        self.campo_base_sancion.setToolTip(
            "Valor del impuesto a cargo o de la diferencia detectada por la DIAN sobre "
            "el que se calcula la sancion tributaria. Ejemplo: $2.000.000."
        )
        self.campo_meses_extemporaneidad = QSpinBox()
        self.campo_meses_extemporaneidad.setRange(1, 120)
        self.campo_meses_extemporaneidad.setValue(1)
        self.campo_meses_extemporaneidad.setToolTip(
            "Meses o fraccion de mes de atraso en la presentacion de la declaracion "
            "(Estatuto Tributario, art. 641). Ejemplo: 3 si se presento 2 meses y 10 "
            "dias tarde (se cuenta como 3 meses)."
        )
        self.check_sancion_agravada = QCheckBox(
            "Agravada (omision de activos o pasivos inexistentes)"
        )
        self.check_sancion_agravada.setToolTip(
            "Marca si la inexactitud incluyo activos o pasivos inexistentes, lo que "
            "duplica el porcentaje de la sancion (Estatuto Tributario, art. 648, "
            "paragrafo 1)."
        )
        self.campo_ingresos_brutos = QLineEdit()
        self.campo_ingresos_brutos.setToolTip(
            "Ingresos brutos del periodo gravable, antes de devoluciones y "
            "descuentos. Ejemplo: $80.000.000."
        )
        self.campo_devoluciones = QLineEdit()
        self.campo_devoluciones.setToolTip(
            "Devoluciones, rebajas y descuentos sobre los ingresos brutos del "
            "periodo. Ejemplo: $2.000.000."
        )
        self.campo_costos = QLineEdit()
        self.campo_costos.setToolTip(
            "Costos asociados a la actividad generadora de renta. Ejemplo: $30.000.000."
        )
        self.campo_deducciones = QLineEdit()
        self.campo_deducciones.setToolTip(
            "Deducciones fiscales aceptadas del periodo. Ejemplo: $5.000.000."
        )
        self.campo_rentas_exentas = QLineEdit()
        self.campo_rentas_exentas.setToolTip(
            "Rentas exentas del periodo, si aplica. Ejemplo: $1.000.000."
        )

        self.campo_fecha_fin = crear_campo_fecha()
        self.campo_fecha_fin.setCalendarPopup(True)
        self.campo_fecha_fin.setToolTip(
            "Fecha en que termino la relacion laboral; se usa para liquidar "
            "prestaciones sociales hasta ese dia."
        )
        # Fruto civil (Sprint 100, categoria FRUTO_CIVIL de Civil/Familia):
        # beneficio dejado de percibir, Art. 964 C.C., liquidado con
        # app/engine/civil/fruto_civil.py. Reutiliza "Valor" como canon mensual,
        # "Fecha de origen" como inicio del periodo de privacion y
        # campo_fecha_fin como su final -- ver _actualizar_campos_visibles.
        self.campo_fecha_referencia_canon = crear_campo_fecha()
        self.campo_fecha_referencia_canon.setCalendarPopup(True)
        self.campo_fecha_referencia_canon.setToolTip(
            "Fecha a cuyos precios esta expresado el canon mensual (ej. la fecha del "
            "dictamen pericial del canon de arrendamiento de mercado). El canon de cada "
            "mes del periodo se indexa por IPC desde esta fecha."
        )
        self.campo_gasto_conservacion = QLineEdit()
        self.campo_gasto_conservacion.setToolTip(
            "Gasto ordinario de conservacion del activo por mes (Art. 964 C.C.), que se "
            "descuenta del canon de cada mes (prorrateado en meses incompletos). Opcional: "
            "dejar vacio si no hay."
        )
        # Sprint 131, bloque J (respuesta del despacho del 27/11/2026, Sprint 120 P5 y 121 P2):
        # buena o mala fe del poseedor, descuento de equidad y base de las costas.
        self.combo_modo_buena_fe_frutos = QComboBox()
        self.combo_modo_buena_fe_frutos.addItem(
            "Mala fe: frutos desde el inicio de la posesión (por defecto)", "MALA_FE"
        )
        self.combo_modo_buena_fe_frutos.addItem(
            "Buena fe: frutos desde la contestación de la demanda", "BUENA_FE"
        )
        self.combo_modo_buena_fe_frutos.setToolTip(
            "Art. 964 C.C.: el poseedor de buena fe restituye los frutos desde la contestación "
            "de la demanda; el de mala fe, desde que empezó la posesión."
        )
        self.campo_fecha_contestacion_frutos = crear_campo_fecha()
        self.campo_fecha_contestacion_frutos.setCalendarPopup(True)
        self.campo_fecha_contestacion_frutos.setToolTip(
            "Fecha de contestación de la demanda: primer día con frutos en buena fe."
        )
        self.check_descuento_equidad_frutos = QCheckBox(
            "Descontar el 15 % por equidad (no se prueban gastos)"
        )
        self.check_descuento_equidad_frutos.setToolTip(
            "Si no se prueban gastos ordinarios, se descuenta el 15 % del canon de cada mes. "
            "No se puede usar junto con un gasto de conservación."
        )
        self.combo_base_costas_frutos = QComboBox()
        self.combo_base_costas_frutos.addItem("Total de los frutos (por defecto)", "TOTAL_FRUTOS")
        self.combo_base_costas_frutos.addItem("Derecho disputado", "DERECHO_DISPUTADO")
        self.combo_base_costas_frutos.addItem(
            "Derecho disputado más frutos", "DERECHO_DISPUTADO_MAS_FRUTOS"
        )
        self.combo_base_costas_frutos.setToolTip(
            "Base sobre la que se calculan las costas cuando la obligación las trae "
            "configuradas (el art. 26 del CGP toma el valor del derecho disputado)."
        )
        self.campo_avaluo_derecho_frutos = QLineEdit()
        self.campo_avaluo_derecho_frutos.setToolTip(
            "Avalúo del derecho disputado (art. 26 CGP). Obligatorio con las bases de costas "
            "que lo incluyen."
        )
        self.campo_expensas_frutos = QPlainTextEdit()
        self.campo_expensas_frutos.setFixedHeight(60)
        self.campo_expensas_frutos.setPlaceholderText("dd/mm/aaaa; monto; concepto (opcional)")
        self.campo_expensas_frutos.setToolTip(
            "Expensas necesarias (art. 965 C.C.), una por línea. Siempre se abonan al poseedor."
        )
        self.campo_mejoras_frutos = QPlainTextEdit()
        self.campo_mejoras_frutos.setFixedHeight(60)
        self.campo_mejoras_frutos.setPlaceholderText(
            "dd/mm/aaaa; valor de las obras; mayor valor venal (opcional); concepto (opcional)"
        )
        self.campo_mejoras_frutos.setToolTip(
            "Mejoras útiles (art. 966 C.C.), una por línea. Solo se abonan en buena fe y las "
            "hechas antes de contestar la demanda."
        )
        self.combo_criterio_mejoras_frutos = QComboBox()
        self.combo_criterio_mejoras_frutos.addItem(
            "Valor de las obras (por defecto)", "VALOR_OBRAS"
        )
        self.combo_criterio_mejoras_frutos.addItem(
            "Mayor valor venal del bien", "MAYOR_VALOR_VENAL"
        )
        self.label_nota_fruto_civil = QLabel(
            "El fruto civil se liquida mes a mes (canon indexado por IPC menos gastos de "
            "conservación) y se suma sin intereses: el despacho no ha confirmado que genere "
            "intereses después de causado."
        )
        self.label_nota_fruto_civil.setWordWrap(True)
        # es_smmlv (Sprint 44, punto 1): cuando esta marcado, el salario base se
        # resuelve automaticamente desde el SMLMV vigente del año de inicio del
        # contrato (LaboralStrategy.liquidar) -- "Valor" deja de ser editable a
        # mano (ver _actualizar_campos_visibles).
        self.check_es_smmlv = QCheckBox("Salario = SMMLV (resolver automaticamente por año)")
        self.check_es_smmlv.setToolTip(
            "Resuelve el salario base desde el Salario Minimo Legal Mensual Vigente del "
            "año de inicio del contrato, en vez del valor digitado a mano."
        )
        # salario_diario/dias_laborados_semana (Sprint 96, wiring de UI): mismo
        # patron que es_smmlv arriba -- con el checkbox marcado, "Valor" se
        # oculta y el salario base mensual se resuelve via
        # salario_diario_a_mensual (app/engine/labor/salario_domestico.py).
        self.check_salario_diario = QCheckBox(
            "Salario pactado por dia (trabajo domestico por dias/jornada parcial)"
        )
        self.check_salario_diario.setToolTip(
            "Marca si el salario se pacto por dia trabajado (comun en trabajo "
            "domestico por dias o jornada parcial), en vez de un salario mensual "
            "directo."
        )
        self.campo_salario_diario = QLineEdit()
        self.campo_salario_diario.setToolTip("Valor pactado por cada dia trabajado.")
        self.campo_dias_laborados_semana = QSpinBox()
        self.campo_dias_laborados_semana.setRange(1, 7)
        self.campo_dias_laborados_semana.setToolTip("Numero de dias laborados por semana (1 a 7).")
        # tope_auxilio_base (Sprint 131, bloque F; respuesta del despacho del 27/11/2026,
        # Sprint 122 P2 a): con que salario se compara el tope de 2 SMMLV del auxilio de
        # transporte. Por defecto el devengado en el mes; el abogado puede elegir tiempo completo.
        self.combo_tope_auxilio_base = QComboBox()
        self.combo_tope_auxilio_base.addItem(
            "Salario devengado en el mes (por defecto)", "DEVENGADO_MES"
        )
        self.combo_tope_auxilio_base.addItem(
            "Salario de tiempo completo (salario diario × 30)", "TIEMPO_COMPLETO"
        )
        self.combo_tope_auxilio_base.setToolTip(
            "Salario con el que se compara el tope de 2 SMMLV del auxilio de transporte. "
            "No hay norma que lo fije: por defecto se usa lo realmente devengado en el mes."
        )
        # Fechas reales de la prescripcion laboral (Sprint 131, bloque F, Ley 2452): solo se
        # muestran con un tipo de proceso laboral. Sin radicacion registrada, el regimen se
        # elige con la fecha de hoy.
        self.campo_fecha_radicacion_demanda = CampoFechaOpcional()
        self.campo_fecha_radicacion_demanda.setToolTip(
            "Fecha en que se radico (o se radicara) la demanda: define si aplica el CPT "
            "anterior o el nuevo (vigente desde el 06/04/2026). Opcional: sin ella se usa la "
            "fecha de hoy."
        )
        self.campo_fecha_reclamo_escrito = CampoFechaOpcional()
        self.campo_fecha_reclamo_escrito.setToolTip(
            "Reclamo escrito del trabajador al empleador: interrumpe la prescripcion una sola "
            "vez (art. 151 CPT). Opcional."
        )
        self.campo_fecha_reconocimiento = CampoFechaOpcional()
        self.campo_fecha_reconocimiento.setToolTip(
            "Reconocimiento expreso o tacito de la deuda por el empleador: interrumpe la "
            "prescripcion. Opcional."
        )
        self.campo_dias_suspension_prescripcion = QSpinBox()
        self.campo_dias_suspension_prescripcion.setRange(0, 3650)
        self.campo_dias_suspension_prescripcion.setToolTip(
            "Dias de suspension del termino (arts. 321 y 322): se suman al vencimiento."
        )
        self.check_pagada = QCheckBox("Prestaciones pagadas")
        self.check_pagada.setToolTip(
            "Marca si el empleador ya pago las prestaciones sociales liquidadas; "
            "habilita 'Fecha de pago real' para calcular intereses solo hasta esa fecha."
        )
        self.campo_fecha_pago_total = crear_campo_fecha()
        self.campo_fecha_pago_total.setCalendarPopup(True)
        self.campo_fecha_pago_total.setToolTip(
            "Fecha en que el empleador realmente pago las prestaciones sociales "
            "adeudadas (corta el calculo de intereses moratorios en esa fecha)."
        )
        self.check_incluir_seguridad_social = QCheckBox(
            "Incluir cotizaciones de seguridad social no pagadas"
        )
        self.check_incluir_seguridad_social.setToolTip(
            "Incluye el calculo de los aportes a seguridad social (pension, salud, "
            "ARL) que el empleador no pago durante la relacion laboral."
        )
        self.combo_nivel_riesgo_arl = QComboBox()
        for nivel in ("I", "II", "III", "IV", "V"):
            self.combo_nivel_riesgo_arl.addItem(f"Nivel {nivel}", userData=nivel)
        self.combo_nivel_riesgo_arl.setToolTip(
            "Nivel de riesgo laboral asignado por la ARL (I a V), usado para calcular el "
            "aporte de riesgos laborales no pagado."
        )

        # tipo_contrato_laboral/despido_injustificado/fecha_fin_pactada (Sprint 92):
        # captura de datos para la indemnizacion por despido injustificado (Art. 64
        # CST) -- ver DismissalIndemnityCalculator y LaboralStrategy.liquidar.
        self.combo_tipo_contrato_laboral = QComboBox()
        self.combo_tipo_contrato_laboral.addItem("Indefinido", userData="INDEFINIDO")
        self.combo_tipo_contrato_laboral.addItem("Termino fijo", userData="FIJO")
        self.combo_tipo_contrato_laboral.addItem("Obra o labor", userData="OBRA_LABOR")
        self.combo_tipo_contrato_laboral.setToolTip(
            "Tipo de contrato de trabajo -- determina la formula de indemnizacion por "
            "despido injustificado (Art. 64 CST) si se marca la casilla de abajo."
        )
        self.check_despido_injustificado = QCheckBox(
            "Despido sin justa causa (calcular indemnizacion Art. 64 CST)"
        )
        self.check_despido_injustificado.setToolTip(
            "Marca si el contrato termino por decision unilateral del empleador sin "
            "justa causa comprobada -- agrega el evento de indemnizacion por despido "
            "injustificado, independiente de la indemnizacion moratoria (Art. 65 CST)."
        )
        self.campo_fecha_fin_pactada = crear_campo_fecha()
        self.campo_fecha_fin_pactada.setCalendarPopup(True)
        self.campo_fecha_fin_pactada.setToolTip(
            "Solo para contrato a termino fijo/obra-labor: fecha en que se pacto que "
            "terminaria el contrato (puede ser posterior a la fecha real de "
            "terminacion, si hubo despido antes de cumplirse el plazo)."
        )

        self.boton_guardar = QPushButton("Guardar")
        self.boton_guardar.setIcon(icon("save"))
        self.boton_guardar.setProperty("class", "primary")
        # Enter/Return dispara Guardar (Sprint 37): Qt ya trata automaticamente al
        # unico QPushButton de un QDialog como boton por defecto, pero se fija
        # explicitamente para no depender de ese comportamiento implicito si en el
        # futuro se agrega otro boton (ej. "Cancelar").
        self.boton_guardar.setDefault(True)
        self.boton_guardar.clicked.connect(self._guardar_y_cerrar)
        # Ctrl+S = guardar (Sprint 32). Esc = cancelar ya viene gratis de
        # QDialog.keyPressEvent() (reject() por defecto) -- no requiere codigo aqui.
        self.atajo_guardar = QShortcut(QKeySequence("Ctrl+S"), self)
        self.atajo_guardar.activated.connect(self._guardar_y_cerrar)

        # --- Reorganizacion en secciones colapsables (Sprint 34) -- 3 QGroupBox
        # checkeables en vez del unico QFormLayout plano de antes: agrupan los ~15
        # campos por proposito ("Datos basicos" siempre visible; "Tasas e intereses"
        # y "Honorarios y costas" se ocultan por completo si el area no los usa mas
        # abajo). Colapsar un grupo (desmarcar su checkbox de titulo) solo oculta su
        # contenido -- nunca borra lo ya digitado.
        self.grupo_datos_basicos = QGroupBox("Datos básicos")
        self.grupo_datos_basicos.setCheckable(True)
        self.grupo_datos_basicos.setChecked(True)
        contenido_datos_basicos = QWidget()
        self.layout_datos_basicos = QFormLayout(contenido_datos_basicos)
        layout_grupo_datos_basicos = QVBoxLayout(self.grupo_datos_basicos)
        layout_grupo_datos_basicos.addWidget(contenido_datos_basicos)
        self.grupo_datos_basicos.toggled.connect(contenido_datos_basicos.setVisible)

        self.grupo_tasas_intereses = QGroupBox("Tasas e intereses")
        self.grupo_tasas_intereses.setCheckable(True)
        self.grupo_tasas_intereses.setChecked(True)
        contenido_tasas_intereses = QWidget()
        self.layout_tasas_intereses = QFormLayout(contenido_tasas_intereses)
        layout_grupo_tasas_intereses = QVBoxLayout(self.grupo_tasas_intereses)
        layout_grupo_tasas_intereses.addWidget(contenido_tasas_intereses)
        self.grupo_tasas_intereses.toggled.connect(contenido_tasas_intereses.setVisible)

        self.grupo_honorarios_costas = QGroupBox("Honorarios y costas")
        self.grupo_honorarios_costas.setCheckable(True)
        self.grupo_honorarios_costas.setChecked(True)
        contenido_honorarios_costas = QWidget()
        self.layout_honorarios_costas = QFormLayout(contenido_honorarios_costas)
        layout_grupo_honorarios_costas = QVBoxLayout(self.grupo_honorarios_costas)
        layout_grupo_honorarios_costas.addWidget(contenido_honorarios_costas)
        self.grupo_honorarios_costas.toggled.connect(contenido_honorarios_costas.setVisible)

        # Beneficiario (Sprint 74): checkable como los otros 3 grupos -- desmarcado
        # por defecto, doble uso: (a) el checkbox de titulo funciona como el "¿existe
        # informacion de beneficiario para esta obligacion?" que el usuario pidio, y
        # (b) al guardar, si esta desmarcado no se crea (o se elimina, si editando)
        # ningun Beneficiario -- ver _guardar_beneficiario.
        self.grupo_beneficiario = QGroupBox(
            "Beneficiario de la obligación (para calcular vigencia automática)"
        )
        self.grupo_beneficiario.setCheckable(True)
        self.grupo_beneficiario.setChecked(False)
        contenido_beneficiario = QWidget()
        self.layout_beneficiario = QFormLayout(contenido_beneficiario)
        layout_grupo_beneficiario = QVBoxLayout(self.grupo_beneficiario)
        layout_grupo_beneficiario.addWidget(contenido_beneficiario)
        self.grupo_beneficiario.toggled.connect(contenido_beneficiario.setVisible)

        # Concepto/Valor/Tasa se envuelven con un icono de advertencia -- ver
        # _envolver_campo_con_iconos. A partir de aqui, ocultar/mostrar la FILA de
        # Valor/Tasa segun el area debe apuntar al contenedor devuelto, no al
        # QLineEdit interno (que solo controla su propia visibilidad, no la del
        # icono que lo acompaña).
        self._contenedor_campo_concepto = self._envolver_campo_con_iconos(self.campo_concepto)
        self._contenedor_campo_valor = self._envolver_campo_con_iconos(self.campo_valor)
        # Tasa ademas recibe el icono informativo del valor por defecto (Sprint 34),
        # ahora mediante el helper compartido `agregar_ayuda` (Sprint 59) en vez de un
        # parametro propio de _envolver_campo_con_iconos -- agrega tambien la fila al
        # layout, por eso no aparece un addRow("Tasa efectiva anual (%)", ...) separado
        # mas abajo, junto a las demas filas de "Tasas e intereses".
        self._contenedor_campo_tasa = agregar_ayuda(
            self.layout_tasas_intereses,
            "Tasa efectiva anual (%)",
            self._envolver_campo_con_iconos(self.campo_tasa),
            tooltip="Valor por defecto: interés civil legal, Art. 1617 C.C.",
        )

        self.layout_datos_basicos.addRow("Tipo", self.combo_tipo)
        self.layout_datos_basicos.addRow("Categoria", self.combo_categoria)
        self.layout_datos_basicos.addRow("Concepto", self._contenedor_campo_concepto)
        self.layout_datos_basicos.addRow("Valor", self._contenedor_campo_valor)
        self.label_valor = self.layout_datos_basicos.labelForField(self._contenedor_campo_valor)
        self.layout_datos_basicos.addRow(
            "Fecha de referencia del canon", self.campo_fecha_referencia_canon
        )
        self.layout_datos_basicos.addRow(self.check_es_smmlv)
        self.layout_datos_basicos.addRow(self.check_salario_diario)
        self.layout_datos_basicos.addRow("Salario diario", self.campo_salario_diario)
        self.layout_datos_basicos.addRow(
            "Dias laborados por semana", self.campo_dias_laborados_semana
        )
        self.layout_datos_basicos.addRow(
            "Tope del auxilio de transporte", self.combo_tope_auxilio_base
        )
        self.layout_datos_basicos.addRow(
            "Radicación de la demanda", self.campo_fecha_radicacion_demanda
        )
        self.layout_datos_basicos.addRow("Reclamo escrito", self.campo_fecha_reclamo_escrito)
        self.layout_datos_basicos.addRow(
            "Reconocimiento de la deuda", self.campo_fecha_reconocimiento
        )
        self.layout_datos_basicos.addRow(
            "Días de suspensión del término", self.campo_dias_suspension_prescripcion
        )
        self.layout_datos_basicos.addRow("Fecha de origen (Puntual)", self.campo_fecha_origen)
        self.label_fecha_origen = self.layout_datos_basicos.labelForField(self.campo_fecha_origen)
        self.layout_datos_basicos.addRow("Fecha de inicio (Recurrente)", self.campo_fecha_inicio)
        self.layout_datos_basicos.addRow("Dia de pago (Recurrente)", self.campo_dia_pago)
        self.layout_datos_basicos.addRow(
            "Reajuste anual (Recurrente, Civil/Familia)", self.combo_tipo_reajuste_anual
        )
        self.layout_datos_basicos.addRow("Tipo de proceso", self.combo_tipo_accion_proceso)
        self.layout_datos_basicos.addRow(
            "Término que aplica el sistema", self.etiqueta_termino_aplicable
        )
        self.layout_datos_basicos.addRow(
            "Tipo de recurrencia (Recurrente, Civil/Familia)", self.combo_tipo_recurrencia
        )
        self.layout_datos_basicos.addRow(
            "Fechas anuales fijas, día/mes (Fechas anuales fijas)",
            self.campo_fechas_anuales_fijas,
        )
        self.layout_datos_basicos.addRow(
            "Cantidad SMLMV/UVT (Sancionatorio)", self.campo_cantidad_smlmv_uvt
        )
        self.layout_datos_basicos.addRow(
            "Unidad que se aplicara (Sancionatorio)", self.label_unidad_smlmv_uvt
        )
        self.layout_datos_basicos.addRow(
            "Base de la sancion (impuesto a cargo o diferencia)", self.campo_base_sancion
        )
        self.layout_datos_basicos.addRow(
            "Meses o fraccion de atraso (extemporaneidad)", self.campo_meses_extemporaneidad
        )
        self.layout_datos_basicos.addRow(self.check_sancion_agravada)
        self.layout_datos_basicos.addRow(
            "Ingresos brutos (Renta liquida)", self.campo_ingresos_brutos
        )
        self.layout_datos_basicos.addRow(
            "Devoluciones/rebajas/descuentos (Renta liquida)", self.campo_devoluciones
        )
        self.layout_datos_basicos.addRow("Costos (Renta liquida)", self.campo_costos)
        self.layout_datos_basicos.addRow("Deducciones (Renta liquida)", self.campo_deducciones)
        self.layout_datos_basicos.addRow(
            "Rentas exentas (Renta liquida)", self.campo_rentas_exentas
        )
        self.layout_datos_basicos.addRow("Fecha de terminacion de contrato", self.campo_fecha_fin)
        self.label_fecha_fin = self.layout_datos_basicos.labelForField(self.campo_fecha_fin)
        self.layout_datos_basicos.addRow(
            "Gasto de conservación mensual (opcional)", self.campo_gasto_conservacion
        )
        self.layout_datos_basicos.addRow("Posesión", self.combo_modo_buena_fe_frutos)
        self.layout_datos_basicos.addRow(
            "Fecha de contestación de la demanda", self.campo_fecha_contestacion_frutos
        )
        self.layout_datos_basicos.addRow(self.check_descuento_equidad_frutos)
        self.layout_datos_basicos.addRow("Base de las costas", self.combo_base_costas_frutos)
        self.layout_datos_basicos.addRow(
            "Avalúo del derecho disputado", self.campo_avaluo_derecho_frutos
        )
        self.layout_datos_basicos.addRow("Expensas necesarias", self.campo_expensas_frutos)
        self.layout_datos_basicos.addRow("Mejoras útiles", self.campo_mejoras_frutos)
        self.layout_datos_basicos.addRow("Criterio de mejoras", self.combo_criterio_mejoras_frutos)
        self.layout_datos_basicos.addRow(self.label_nota_fruto_civil)
        self.layout_datos_basicos.addRow(self.check_pagada)
        self.layout_datos_basicos.addRow("Fecha de pago real", self.campo_fecha_pago_total)
        self.layout_datos_basicos.addRow(self.check_incluir_seguridad_social)
        self.layout_datos_basicos.addRow("Nivel de riesgo ARL", self.combo_nivel_riesgo_arl)
        self.layout_datos_basicos.addRow("Tipo de contrato", self.combo_tipo_contrato_laboral)
        self.layout_datos_basicos.addRow(self.check_despido_injustificado)
        self.layout_datos_basicos.addRow(
            "Fecha de terminacion pactada (termino fijo/obra-labor)",
            self.campo_fecha_fin_pactada,
        )

        self.layout_tasas_intereses.addRow("Tasa moratoria anual (%)", self.campo_tasa_moratoria)
        self.layout_tasas_intereses.addRow("Fecha de vencimiento", self.campo_fecha_vencimiento)
        self.layout_tasas_intereses.addRow("IBC vigente aplicable (%)", self.campo_ibc_vigente)
        self.layout_tasas_intereses.addRow(self.check_anatocismo_demanda_judicial)
        self.layout_tasas_intereses.addRow(self.check_anatocismo_acuerdo)
        self.layout_tasas_intereses.addRow(
            "Fecha del acuerdo posterior", self.campo_anatocismo_fecha_acuerdo
        )
        self.layout_tasas_intereses.addRow("Moneda", self.combo_moneda)
        self.layout_tasas_intereses.addRow("TRM aplicable (COP por USD)", self.campo_trm_aplicable)
        self.layout_tasas_intereses.addRow(
            "Fecha de referencia de la TRM", self.campo_trm_fecha_referencia
        )
        self.layout_tasas_intereses.addRow(self.check_aplica_indexacion_ipc)
        self.layout_tasas_intereses.addRow(self.check_interes_sobre_capital_indexado)
        self.layout_tasas_intereses.addRow("Pago anticipado", self.combo_pago_anticipado_modo)
        self.layout_tasas_intereses.addRow(self.check_mutuo_con_intereses_pactados)
        self.layout_tasas_intereses.addRow(self.check_pacto_expreso_indexacion)
        # check_protegida_inflacion_uvr va en "Datos basicos", no en "Tasas e
        # intereses": ese grupo completo queda oculto para TRIBUTARIO (ver
        # grupo_tasas_intereses.setVisible mas abajo, "el interes es automatico, E.T.
        # art. 635, nunca se pacta"), asi que un checkbox de Tributario ahi nunca
        # llegaria a mostrarse.
        self.layout_datos_basicos.addRow(self.check_protegida_inflacion_uvr)
        self.layout_datos_basicos.addRow(self.check_demanda_contenciosa)
        self.layout_datos_basicos.addRow(
            "Fecha de admision de la demanda", self.campo_fecha_admision_demanda
        )
        self.layout_datos_basicos.addRow(
            "Fecha tope 24 meses (calculada)", self.label_fecha_tope_24m
        )
        self.layout_datos_basicos.addRow(
            "Fecha de notificacion de la sentencia", self.campo_fecha_notificacion_sentencia
        )
        self.layout_datos_basicos.addRow("Fecha de ejecutoria", self.campo_fecha_ejecutoria)
        self.layout_datos_basicos.addRow(
            "Reanudacion del interes (calculada)", self.label_fecha_reanudacion_interes
        )

        self.layout_honorarios_costas.addRow(
            "Honorarios fijos pactados", self.campo_honorarios_fijos
        )
        self.layout_honorarios_costas.addRow("% Cuota litis pactada", self.campo_cuota_litis_pct)
        self.layout_honorarios_costas.addRow(
            "Beneficio obtenido por el cliente", self.campo_beneficio_obtenido
        )
        self.layout_honorarios_costas.addRow(
            "% Costas judiciales (opcional)", self.campo_costas_pct
        )

        self.layout_beneficiario.addRow(self.check_es_el_demandante)
        self.layout_beneficiario.addRow("Tipo de beneficiario", self.combo_tipo_beneficiario)
        self.layout_beneficiario.addRow("Nombre del beneficiario", self.campo_nombre_beneficiario)
        self.layout_beneficiario.addRow(
            "Fecha de nacimiento", self.campo_fecha_nacimiento_beneficiario
        )
        self.layout_beneficiario.addRow(self.check_estudia)
        self.layout_beneficiario.addRow(self.check_discapacidad_permanente)
        self.layout_beneficiario.addRow(
            "Relación con el demandante (opcional)", self.campo_relacion_demandante
        )
        self.layout_beneficiario.addRow("Vigencia calculada", self.label_vigencia_beneficiario)
        self.layout_beneficiario.addRow(self.check_fecha_corte_beneficiario)
        self.layout_beneficiario.addRow(
            "Fecha de corte/exoneración", self.campo_fecha_corte_beneficiario
        )
        self.label_fecha_corte_beneficiario = self.layout_beneficiario.labelForField(
            self.campo_fecha_corte_beneficiario
        )

        # Grid de 2 columnas en vez de una sola QVBoxLayout apilada (Sprint 72): con las
        # 3 secciones en una sola columna, la ventana crecia tanto en alto que el boton
        # "Guardar" quedaba fuera de la vista en pantallas estandar sin redimensionar a
        # mano. "Tasas e intereses" pasa a la derecha de "Datos basicos" (misma fila 0,
        # columna 1 -- SIN rowSpan: una version anterior la hacia abarcar 2 filas para
        # alinearse con "Honorarios y costas", pero eso reservaba la altura de la fila 1
        # en la columna 0 incluso cuando "Honorarios y costas" esta oculto -- ~300px de
        # hueco vacio en 5 de las 6 areas -- asi que se descarto). "Honorarios y costas"
        # queda debajo de "Datos basicos" en la fila 1, columna 0 -- solo es visible para
        # el area Honorarios (ver grupo_honorarios_costas.setVisible mas abajo), asi que
        # esa fila colapsa a 0 altura y no le resta espacio a las otras 5 areas.
        grid_secciones = QGridLayout()
        grid_secciones.addWidget(self.grupo_datos_basicos, 0, 0)
        grid_secciones.addWidget(self.grupo_tasas_intereses, 0, 1)
        grid_secciones.addWidget(self.grupo_honorarios_costas, 1, 0)
        # Beneficiario (Sprint 74) comparte la fila 1 con "Honorarios y costas":
        # cada uno es visible solo para su area (Honorarios / Civil-Familia
        # respectivamente, ver grupo_beneficiario.setVisible mas abajo), nunca las
        # dos a la vez -- mismo criterio que evita que la columna 0 reserve altura
        # de sobra para areas que no usan ninguna de las dos.
        grid_secciones.addWidget(self.grupo_beneficiario, 1, 1)

        # Contenido del grid dentro de un QScrollArea (Sprint 72, fix tras code review):
        # un QGridLayout de ancho fijo con 2 QGroupBox anchos lado a lado (ej. "Datos
        # basicos" + "Tasas e intereses" en Civil/Familia, la combinacion mas ancha)
        # pide, una vez el dialogo se muestra con `.show()`/`.exec()` y Qt activa el
        # layout, mas de 1600px de ancho minimo -- verificado empiricamente para las 6
        # areas -- porque un QDialog de nivel superior no puede quedar mas angosto que
        # el minimo de su layout. Un simple `self.resize(...)` NO alcanza a evitar eso:
        # Qt lo sobreescribe al mostrar el dialogo. El QScrollArea desacopla el tamaño
        # minimo del contenido del tamaño minimo del dialogo -- el contenido que no
        # quepa en el tamaño fijo elegido mas abajo se desplaza con scrollbars en vez de
        # agrandar la ventana mas alla de una pantalla estandar (1366x768). Ademas
        # "Guardar" queda FUERA del area desplazable (ver mas abajo), asi que sigue
        # siempre visible sin importar la posicion del scroll.
        contenido_grid = QWidget()
        contenido_grid.setLayout(grid_secciones)
        self.area_desplazable_secciones = QScrollArea()
        self.area_desplazable_secciones.setWidget(contenido_grid)
        self.area_desplazable_secciones.setWidgetResizable(True)
        self.area_desplazable_secciones.setFrameShape(QScrollArea.Shape.NoFrame)

        layout_principal = QVBoxLayout()
        layout_principal.addWidget(self.area_desplazable_secciones)
        layout_principal.addWidget(self.boton_guardar)
        self.setLayout(layout_principal)
        # Tamaño inicial fijo, con margen bajo 1366x768 (pantalla estandar objetivo) para
        # que quepa con espacio de sobra para bordes/barra de tareas del sistema
        # operativo -- antes no se fijaba ninguno y el dialogo se abria al tamaño que
        # pidiera el layout apilado verticalmente (Sprint 72). 1300 en vez de 900: reduce
        # cuanto hay que desplazar horizontalmente en las areas mas anchas (Sancionatorio
        # y Honorarios, ~1270-1282px de contenido, caben casi completas) sin arriesgar
        # que el dialogo exceda el ancho de pantalla -- Civil/Familia (~1620px de
        # contenido, la mas ancha por el checkbox largo "Interes sobre capital ya
        # indexado...") sigue necesitando scroll horizontal parcial, verificado
        # empiricamente con QT_QPA_PLATFORM=offscreen + `.show()`. El tamaño se mantiene
        # fijo en 1300x650 tras `.show()`/`.exec()` gracias al QScrollArea de arriba (sin
        # el, quedaria sobreescrito -- ver comentario arriba). hacer_redimensionable() ya
        # permite agrandarlo/maximizarlo si el usuario quiere ver todo sin scroll.
        self.resize(1300, 650)

        es_comercial = self._area == "COMERCIAL"
        es_sancionatorio = self._area == "SANCIONATORIO"
        es_honorarios = self._area == "HONORARIOS"
        es_laboral = self._area == "LABORAL"
        es_tributario = self._area == "TRIBUTARIO"

        # Laboral y Tributario son siempre PUNTUAL y no usan tasa efectiva anual pactada
        # (Tributario: el interes es automatico, E.T. art. 635, nunca se pacta).
        self._aplicar_visibilidad_filas(
            self.layout_datos_basicos,
            {
                self.campo_cantidad_smlmv_uvt: es_sancionatorio,
                self.label_unidad_smlmv_uvt: es_sancionatorio,
                # "Valor" no aplica a Sancionatorio/Honorarios/Tributario (salvo
                # IMPUESTO_A_CARGO, ver _actualizar_campos_tributario): el monto se
                # calcula a partir de otros campos. Se oculta el CONTENEDOR (campo +
                # iconos), no el QLineEdit directamente, para que el icono de
                # advertencia tambien desaparezca junto con la fila.
                self._contenedor_campo_valor: not es_sancionatorio
                and not es_honorarios
                and not es_tributario,
                self.combo_tipo: not es_laboral and not es_tributario,
                self.campo_fecha_fin: es_laboral,
                self.campo_fecha_referencia_canon: False,
                self.campo_gasto_conservacion: False,
                self.combo_modo_buena_fe_frutos: False,
                self.campo_fecha_contestacion_frutos: False,
                self.check_descuento_equidad_frutos: False,
                self.combo_base_costas_frutos: False,
                self.campo_avaluo_derecho_frutos: False,
                self.campo_expensas_frutos: False,
                self.campo_mejoras_frutos: False,
                self.combo_criterio_mejoras_frutos: False,
                self.combo_nivel_riesgo_arl: False,
                self.combo_tipo_contrato_laboral: False,
                self.campo_fecha_fin_pactada: False,
                self.campo_base_sancion: False,
                self.campo_meses_extemporaneidad: False,
                self.campo_ingresos_brutos: False,
                self.campo_devoluciones: False,
                self.campo_costos: False,
                self.campo_deducciones: False,
                self.campo_rentas_exentas: False,
                # Sprint 84 (seguimiento): ocultos por defecto en toda area;
                # _actualizar_campos_tributario los muestra en Tributario.
                self.campo_fecha_admision_demanda: False,
                self.label_fecha_tope_24m: False,
                self.campo_fecha_notificacion_sentencia: False,
                self.campo_fecha_ejecutoria: False,
                self.label_fecha_reanudacion_interes: False,
                self.campo_fecha_radicacion_demanda: False,
                self.campo_fecha_reclamo_escrito: False,
                self.campo_fecha_reconocimiento: False,
                self.campo_dias_suspension_prescripcion: False,
            },
        )
        self._aplicar_visibilidad_filas(
            self.layout_tasas_intereses,
            {
                self.campo_tasa_moratoria: es_comercial,
                self.campo_fecha_vencimiento: es_comercial,
                self.campo_ibc_vigente: es_comercial,
                self.combo_moneda: es_comercial,
                self.combo_pago_anticipado_modo: self._area in ("CIVIL_FAMILIA", "COMERCIAL"),
                self._contenedor_campo_tasa: not es_laboral and not es_tributario,
            },
        )
        self._aplicar_visibilidad_filas(
            self.layout_honorarios_costas,
            {
                self.campo_honorarios_fijos: es_honorarios,
                self.campo_cuota_litis_pct: es_honorarios,
                self.campo_beneficio_obtenido: es_honorarios,
                self.campo_costas_pct: es_honorarios,
            },
        )

        # Estos checkboxes se agregaron con addRow(widget) de un solo argumento (sin
        # etiqueta de texto separada) -- QFormLayout no genera QLabel para ellos, asi
        # que no sufren el bug de fila huerfana y pueden seguir usando setVisible()
        # directo (Sprint 39).
        # Indexacion IPC (Sprint 43): visible en toda area donde el despacho confirmo
        # que aplica via un checkbox manual -- Civil/Familia (Sprint 8), Comercial
        # (XOR con pacto expreso), Laboral (excluyente con moratorios), Sancionatorio
        # (condicional, excepcion "fecha del hecho") y Honorarios (compatible con
        # interes civil). TRIBUTARIO se deja fuera a proposito: ahi IPC es automatico
        # (ligado al trigger de mora del Art. 867-1 E.T.), no una eleccion manual del
        # abogado -- ver TributarioStrategy.
        self.check_aplica_indexacion_ipc.setVisible(
            self._area in ("CIVIL_FAMILIA", "COMERCIAL", "LABORAL", "SANCIONATORIO", "HONORARIOS")
        )
        self.check_interes_sobre_capital_indexado.setVisible(self._area == "CIVIL_FAMILIA")
        pagos_anticipados = self._area in ("CIVIL_FAMILIA", "COMERCIAL")
        self.check_mutuo_con_intereses_pactados.setVisible(pagos_anticipados)
        self.check_pacto_expreso_indexacion.setVisible(es_comercial)
        self.check_protegida_inflacion_uvr.setVisible(es_tributario)
        self.check_demanda_contenciosa.setVisible(es_tributario)
        self.check_es_smmlv.setVisible(es_laboral)
        self.check_salario_diario.setVisible(es_laboral)
        self.check_pagada.setVisible(es_laboral)
        self.check_incluir_seguridad_social.setVisible(es_laboral)
        self.check_despido_injustificado.setVisible(es_laboral)
        self.check_sancion_agravada.setVisible(False)
        self.label_nota_fruto_civil.setVisible(False)

        # Secciones enteras que no aplican al area elegida quedan completamente
        # ocultas (Sprint 34) en vez de mostrar un grupo con todos sus campos
        # individualmente invisibles -- menos ruido visual para un abogado sin
        # conocimiento tecnico. "Datos basicos" siempre aplica, no se oculta nunca.
        # LABORAL (Sprint 43): antes ocultaba el grupo completo ("Tasas e intereses")
        # porque no usa tasa pactada -- ahora SI necesita mostrarlo, unicamente para
        # el checkbox "Aplica indexación IPC" (todos los demas campos del grupo ya
        # quedan individualmente ocultos para esta area por las reglas de arriba, asi
        # que el grupo termina mostrando solo ese checkbox). TRIBUTARIO se mantiene
        # oculto: ahi IPC es automatico, sin checkbox (ver mas arriba).
        self.grupo_tasas_intereses.setVisible(not es_tributario)
        self.grupo_honorarios_costas.setVisible(es_honorarios)
        # Beneficiario (Sprint 74): solo Civil/Familia -- es la unica area que
        # liquida obligaciones alimentarias (cuota alimentaria RECURRENTE).
        self.grupo_beneficiario.setVisible(self._area == "CIVIL_FAMILIA")

        # campo_fecha_origen se reutiliza en Laboral como "fecha de inicio del contrato"
        # (ver _actualizar_campos_visibles) -- se ajusta la etiqueta del formulario para
        # que no diga "(Puntual)" en esa area.
        if self.label_fecha_origen is not None:
            self.label_fecha_origen.setText(
                "Fecha de inicio del contrato" if es_laboral else "Fecha de origen (Puntual)"
            )

        # Los connect() de señales que disparan _actualizar_campos_visibles se hacen aqui,
        # al final de __init__, para garantizar que todos los widgets que ese metodo
        # referencia (incluyendo los de Laboral: check_pagada, campo_fecha_pago_total)
        # ya existen antes de que la señal pueda dispararse.
        self.combo_tipo.currentIndexChanged.connect(self._actualizar_campos_visibles)
        self.combo_tipo.currentIndexChanged.connect(self._actualizar_vigencia_beneficiario)
        self.combo_tipo_recurrencia.currentIndexChanged.connect(self._actualizar_campos_visibles)
        self.check_es_smmlv.stateChanged.connect(self._actualizar_campos_visibles)
        self.check_salario_diario.stateChanged.connect(self._actualizar_campos_visibles)
        self.check_pagada.stateChanged.connect(self._actualizar_campos_visibles)
        self.check_incluir_seguridad_social.stateChanged.connect(self._actualizar_campos_visibles)
        self.check_despido_injustificado.stateChanged.connect(self._actualizar_campos_visibles)
        self.combo_tipo_contrato_laboral.currentIndexChanged.connect(
            self._actualizar_campos_visibles
        )
        self.check_anatocismo_acuerdo.stateChanged.connect(self._actualizar_campos_visibles)
        self.combo_moneda.currentIndexChanged.connect(self._actualizar_visibilidad_trm)
        self.combo_categoria.currentIndexChanged.connect(self._actualizar_campos_tributario)
        self.check_demanda_contenciosa.stateChanged.connect(self._actualizar_campos_tributario)
        self.campo_fecha_admision_demanda.dateChanged.connect(
            self._actualizar_fechas_calculadas_demanda
        )
        for campo_opcional in (
            self.campo_fecha_notificacion_sentencia,
            self.campo_fecha_ejecutoria,
        ):
            campo_opcional.check.toggled.connect(self._actualizar_fechas_calculadas_demanda)
            campo_opcional.campo_fecha.dateChanged.connect(
                self._actualizar_fechas_calculadas_demanda
            )
        # Sprint 93: la categoria SALARIOS_DEJADOS_DE_PERCIBIR (unica categoria
        # de Laboral que muestra el reajuste anual/oculta despido injustificado
        # y seguridad social) se elige con el mismo combo_categoria -- sin este
        # connect, cambiar de categoria dentro del area Laboral no refrescaria
        # esos campos hasta el siguiente evento que si dispare
        # _actualizar_campos_visibles (ej. tocar otro control).
        self.combo_categoria.currentIndexChanged.connect(self._actualizar_campos_visibles)
        self.combo_modo_buena_fe_frutos.currentIndexChanged.connect(
            self._actualizar_campos_visibles
        )
        self.combo_base_costas_frutos.currentIndexChanged.connect(self._actualizar_campos_visibles)
        self.campo_fecha_origen.dateChanged.connect(self._actualizar_indicador_unidad_smlmv_uvt)
        self.campo_fecha_origen.dateChanged.connect(self._actualizar_termino_aplicable)
        self.combo_tipo_accion_proceso.currentIndexChanged.connect(
            self._actualizar_termino_aplicable
        )
        self.combo_tipo_accion_proceso.currentIndexChanged.connect(
            self._actualizar_campos_visibles
        )
        for campo_prescripcion in (
            self.campo_fecha_radicacion_demanda,
            self.campo_fecha_reclamo_escrito,
            self.campo_fecha_reconocimiento,
        ):
            campo_prescripcion.check.toggled.connect(self._actualizar_termino_aplicable)
            campo_prescripcion.campo_fecha.dateChanged.connect(self._actualizar_termino_aplicable)
        self.campo_dias_suspension_prescripcion.valueChanged.connect(
            self._actualizar_termino_aplicable
        )
        self._actualizar_termino_aplicable()
        # Beneficiario (Sprint 74): la fila de estudia/discapacidad_permanente
        # cambia segun el tipo elegido, y la vista previa de vigencia se
        # recalcula en vivo con cualquier campo que la afecte.
        self.combo_tipo_beneficiario.currentIndexChanged.connect(
            self._actualizar_campos_beneficiario
        )
        self.campo_fecha_nacimiento_beneficiario.dateChanged.connect(
            self._actualizar_vigencia_beneficiario
        )
        self.check_estudia.stateChanged.connect(self._actualizar_vigencia_beneficiario)
        self.check_discapacidad_permanente.stateChanged.connect(
            self._actualizar_vigencia_beneficiario
        )
        self.grupo_beneficiario.toggled.connect(self._actualizar_vigencia_beneficiario)

        # Feedback de validacion en tiempo real (Sprint 34): reutiliza los mismos
        # helpers de validacion del Sprint 24 (_validar_concepto_no_vacio,
        # _validar_rango) en vez de duplicar las reglas -- solo cambia que aqui se
        # capturan por campo individual mientras el usuario escribe, en vez de
        # dejar que revienten unicamente al presionar Guardar.
        self.campo_concepto.textChanged.connect(self._validar_concepto_en_tiempo_real)
        self.campo_valor.textChanged.connect(self._validar_valor_en_tiempo_real)
        self.campo_tasa.textChanged.connect(self._validar_tasa_en_tiempo_real)

        self._actualizar_campos_visibles()
        self._actualizar_visibilidad_trm()
        self._actualizar_campos_tributario()
        self._actualizar_indicador_unidad_smlmv_uvt()
        self._actualizar_campos_beneficiario()
        self._fijar_orden_de_tabulacion()

        if obligacion_id is not None:
            self._precargar_desde_obligacion(obligacion_id)
        else:
            self._precargar_fecha_desde_titulo_ejecutivo()

    def _precargar_fecha_desde_titulo_ejecutivo(self) -> None:
        """Sprint 106: la fecha del titulo ejecutivo se captura una sola vez en
        el expediente; una obligacion NUEVA arranca con su fecha de
        exigibilidad como fecha de origen/inicio por defecto (editable), en vez
        de la fecha de hoy. Si el expediente no la tiene, no cambia nada. No se
        aplica al editar una obligacion ya guardada."""
        session = session_module.get_session()
        try:
            expediente = session.get(Expediente, self._expediente_id)
            fecha = expediente.fecha_exigibilidad if expediente is not None else None
        finally:
            session.close()
        if fecha is None:
            return
        qdate = QDate(fecha.year, fecha.month, fecha.day)
        self.campo_fecha_origen.setDate(qdate)
        self.campo_fecha_inicio.setDate(qdate)

    def _precargar_desde_obligacion(self, obligacion_id: int) -> None:
        """Precarga todos los campos del formulario desde una `Obligacion` ya
        guardada (Sprint 44, punto 2) -- espejo, campo por campo, de lo que
        cada `guardar()`/`_guardar_laboral()`/`_guardar_tributario()` ya lee
        del formulario para construir sus kwargs. Se llama una sola vez, al
        final de `__init__`, despues de que la visibilidad de todos los
        campos condicionales del area ya quedo resuelta."""
        session = session_module.get_session()
        try:
            obligacion = session.get(Obligacion, obligacion_id)

            indice_tipo = self.combo_tipo.findData(obligacion.tipo.value)
            if indice_tipo >= 0:
                self.combo_tipo.setCurrentIndex(indice_tipo)
            indice_categoria = self.combo_categoria.findData(obligacion.categoria)
            if indice_categoria >= 0:
                self.combo_categoria.setCurrentIndex(indice_categoria)

            self.campo_concepto.setText(obligacion.concepto)
            self.campo_valor.setText(str(obligacion.valor))
            self.campo_tasa.setText(str(obligacion.tasa_efectiva_anual))

            indice_tipo_accion = self.combo_tipo_accion_proceso.findData(
                obligacion.tipo_accion_proceso
            )
            self.combo_tipo_accion_proceso.setCurrentIndex(max(indice_tipo_accion, 0))

            def _qdate(valor):
                return QDate(valor.year, valor.month, valor.day) if valor else QDate.currentDate()

            if obligacion.tipo == TipoObligacion.RECURRENTE:
                self.campo_fecha_inicio.setDate(_qdate(obligacion.fecha_inicio))
                if obligacion.dia_pago:
                    self.campo_dia_pago.setValue(obligacion.dia_pago)
                # Reajuste anual (Sprint 41): faltaba precargar el combo desde la
                # obligacion guardada -- sin esto, siempre mostraba "Ninguno" (su
                # primer item por defecto) al editar, sin importar el valor real en
                # BD. Ademas de confundir al abogado, re-guardar sin tocar este
                # campo revertia silenciosamente tipo_reajuste_anual a NINGUNO
                # (guardar() siempre lee el valor actual del combo, ver
                # _parse_campos_civil_familia). obligacion.tipo_reajuste_anual
                # puede venir None en filas legacy (mismo criterio tolerante que
                # area_strategy/) -- se trata igual que NINGUNO.
                valor_reajuste = (
                    obligacion.tipo_reajuste_anual.value
                    if obligacion.tipo_reajuste_anual is not None
                    else "NINGUNO"
                )
                indice_reajuste = self.combo_tipo_reajuste_anual.findData(valor_reajuste)
                if indice_reajuste >= 0:
                    self.combo_tipo_reajuste_anual.setCurrentIndex(indice_reajuste)
                # Tipo de recurrencia y fechas anuales fijas (Sprint 73): mismo
                # criterio tolerante que arriba -- obligacion.tipo_recurrencia puede
                # venir None en filas legacy, se trata igual que MENSUAL.
                valor_recurrencia = (
                    obligacion.tipo_recurrencia.value
                    if obligacion.tipo_recurrencia is not None
                    else "MENSUAL"
                )
                indice_recurrencia = self.combo_tipo_recurrencia.findData(valor_recurrencia)
                if indice_recurrencia >= 0:
                    self.combo_tipo_recurrencia.setCurrentIndex(indice_recurrencia)
                if obligacion.fechas_anuales_fijas:
                    self.campo_fechas_anuales_fijas.establecer_fechas_mm_dd(
                        deserializar_fechas_anuales(obligacion.fechas_anuales_fijas)
                    )
            else:
                self.campo_fecha_origen.setDate(_qdate(obligacion.fecha_origen))
                if obligacion.categoria == "FRUTO_CIVIL":
                    self.campo_fecha_fin.setDate(_qdate(obligacion.fecha_fin))
                    self.campo_fecha_referencia_canon.setDate(
                        _qdate(obligacion.fecha_referencia_canon)
                    )
                    if obligacion.gasto_conservacion_mensual is not None:
                        self.campo_gasto_conservacion.setText(
                            str(obligacion.gasto_conservacion_mensual)
                        )
                    self.combo_modo_buena_fe_frutos.setCurrentIndex(
                        max(
                            self.combo_modo_buena_fe_frutos.findData(
                                obligacion.modo_buena_fe_frutos or "MALA_FE"
                            ),
                            0,
                        )
                    )
                    if obligacion.fecha_contestacion_frutos is not None:
                        self.campo_fecha_contestacion_frutos.setDate(
                            _qdate(obligacion.fecha_contestacion_frutos)
                        )
                    self.check_descuento_equidad_frutos.setChecked(
                        bool(obligacion.descuento_equidad_frutos)
                    )
                    self.combo_base_costas_frutos.setCurrentIndex(
                        max(
                            self.combo_base_costas_frutos.findData(
                                obligacion.base_costas_frutos or "TOTAL_FRUTOS"
                            ),
                            0,
                        )
                    )
                    self.campo_expensas_frutos.setPlainText(obligacion.expensas_frutos or "")
                    self.campo_mejoras_frutos.setPlainText(obligacion.mejoras_frutos or "")
                    self.combo_criterio_mejoras_frutos.setCurrentIndex(
                        max(
                            self.combo_criterio_mejoras_frutos.findData(
                                obligacion.criterio_mejoras_frutos or "VALOR_OBRAS"
                            ),
                            0,
                        )
                    )
                    if obligacion.avaluo_derecho_frutos is not None:
                        self.campo_avaluo_derecho_frutos.setText(
                            str(obligacion.avaluo_derecho_frutos)
                        )

            self.check_aplica_indexacion_ipc.setChecked(obligacion.aplica_indexacion_ipc)
            self.check_interes_sobre_capital_indexado.setChecked(
                obligacion.interes_sobre_capital_indexado
            )
            indice_modo = self.combo_pago_anticipado_modo.findData(
                obligacion.pago_anticipado_modo or "IMPUTAR"
            )
            self.combo_pago_anticipado_modo.setCurrentIndex(max(indice_modo, 0))
            self.check_mutuo_con_intereses_pactados.setChecked(
                bool(obligacion.mutuo_con_intereses_pactados)
            )

            if self._area == "COMERCIAL":
                if obligacion.tasa_moratoria_anual is not None:
                    self.campo_tasa_moratoria.setText(str(obligacion.tasa_moratoria_anual))
                if obligacion.fecha_vencimiento is not None:
                    self.campo_fecha_vencimiento.setDate(_qdate(obligacion.fecha_vencimiento))
                if obligacion.ibc_vigente_anual is not None:
                    self.campo_ibc_vigente.setText(str(obligacion.ibc_vigente_anual))
                self.check_anatocismo_demanda_judicial.setChecked(
                    obligacion.anatocismo_demanda_judicial
                )
                if obligacion.anatocismo_fecha_acuerdo is not None:
                    self.check_anatocismo_acuerdo.setChecked(True)
                    self.campo_anatocismo_fecha_acuerdo.setDate(
                        _qdate(obligacion.anatocismo_fecha_acuerdo)
                    )
                indice_moneda = self.combo_moneda.findData(obligacion.moneda)
                if indice_moneda >= 0:
                    self.combo_moneda.setCurrentIndex(indice_moneda)
                if obligacion.trm_aplicable is not None:
                    self.campo_trm_aplicable.setText(str(obligacion.trm_aplicable))
                if obligacion.trm_fecha_referencia is not None:
                    self.campo_trm_fecha_referencia.setDate(
                        _qdate(obligacion.trm_fecha_referencia)
                    )
                self.check_pacto_expreso_indexacion.setChecked(obligacion.pacto_expreso_indexacion)

            elif self._area == "SANCIONATORIO":
                if obligacion.cantidad_smlmv_uvt is not None:
                    self.campo_cantidad_smlmv_uvt.setText(str(obligacion.cantidad_smlmv_uvt))

            elif self._area == "HONORARIOS":
                if obligacion.honorarios_fijos_pactados is not None:
                    self.campo_honorarios_fijos.setText(str(obligacion.honorarios_fijos_pactados))
                if obligacion.cuota_litis_pactada_pct is not None:
                    self.campo_cuota_litis_pct.setText(str(obligacion.cuota_litis_pactada_pct))
                if obligacion.beneficio_obtenido is not None:
                    self.campo_beneficio_obtenido.setText(str(obligacion.beneficio_obtenido))
                if obligacion.costas_pct_manual is not None:
                    self.campo_costas_pct.setText(str(obligacion.costas_pct_manual))

            elif self._area == "LABORAL":
                if obligacion.fecha_fin is not None:
                    self.campo_fecha_fin.setDate(_qdate(obligacion.fecha_fin))
                # tipo_reajuste_anual (Sprint 93): solo relevante para
                # SALARIOS_DEJADOS_DE_PERCIBIR, pero se restaura siempre
                # (default NINGUNO para LIQUIDACION_CONTRATO_LABORAL) --
                # mismo patron que combo_tipo_reajuste_anual ya usa para
                # Civil/Familia mas abajo en este metodo.
                valor_reajuste_laboral = (
                    obligacion.tipo_reajuste_anual.value
                    if obligacion.tipo_reajuste_anual is not None
                    else "NINGUNO"
                )
                indice_reajuste_laboral = self.combo_tipo_reajuste_anual.findData(
                    valor_reajuste_laboral
                )
                if indice_reajuste_laboral >= 0:
                    self.combo_tipo_reajuste_anual.setCurrentIndex(indice_reajuste_laboral)
                self.check_es_smmlv.setChecked(obligacion.es_smmlv)
                if (
                    obligacion.salario_diario is not None
                    and obligacion.dias_laborados_semana is not None
                ):
                    self.check_salario_diario.setChecked(True)
                    self.campo_salario_diario.setText(str(obligacion.salario_diario))
                    self.campo_dias_laborados_semana.setValue(obligacion.dias_laborados_semana)
                indice_tope = self.combo_tope_auxilio_base.findData(
                    obligacion.tope_auxilio_base or "DEVENGADO_MES"
                )
                self.combo_tope_auxilio_base.setCurrentIndex(max(indice_tope, 0))
                self.campo_fecha_radicacion_demanda.establecer_fecha(
                    obligacion.fecha_radicacion_demanda
                )
                self.campo_fecha_reclamo_escrito.establecer_fecha(obligacion.fecha_reclamo_escrito)
                self.campo_fecha_reconocimiento.establecer_fecha(obligacion.fecha_reconocimiento)
                self.campo_dias_suspension_prescripcion.setValue(
                    obligacion.dias_suspension_prescripcion or 0
                )
                self.check_pagada.setChecked(obligacion.pagada)
                if obligacion.fecha_pago_total is not None:
                    self.campo_fecha_pago_total.setDate(_qdate(obligacion.fecha_pago_total))
                self.check_incluir_seguridad_social.setChecked(obligacion.incluir_seguridad_social)
                if obligacion.nivel_riesgo_arl:
                    indice_nivel = self.combo_nivel_riesgo_arl.findData(
                        obligacion.nivel_riesgo_arl
                    )
                    if indice_nivel >= 0:
                        self.combo_nivel_riesgo_arl.setCurrentIndex(indice_nivel)
                if obligacion.tipo_contrato_laboral is not None:
                    indice_contrato = self.combo_tipo_contrato_laboral.findData(
                        obligacion.tipo_contrato_laboral.value
                    )
                    if indice_contrato >= 0:
                        self.combo_tipo_contrato_laboral.setCurrentIndex(indice_contrato)
                self.check_despido_injustificado.setChecked(obligacion.despido_injustificado)
                if obligacion.fecha_fin_pactada is not None:
                    self.campo_fecha_fin_pactada.setDate(_qdate(obligacion.fecha_fin_pactada))

            elif self._area == "TRIBUTARIO":
                if obligacion.base_sancion_tributaria is not None:
                    self.campo_base_sancion.setText(str(obligacion.base_sancion_tributaria))
                if obligacion.meses_extemporaneidad is not None:
                    self.campo_meses_extemporaneidad.setValue(obligacion.meses_extemporaneidad)
                self.check_sancion_agravada.setChecked(obligacion.sancion_agravada)
                if obligacion.ingresos_brutos is not None:
                    self.campo_ingresos_brutos.setText(str(obligacion.ingresos_brutos))
                if obligacion.devoluciones_rebajas_descuentos is not None:
                    self.campo_devoluciones.setText(
                        str(obligacion.devoluciones_rebajas_descuentos)
                    )
                if obligacion.costos is not None:
                    self.campo_costos.setText(str(obligacion.costos))
                if obligacion.deducciones is not None:
                    self.campo_deducciones.setText(str(obligacion.deducciones))
                if obligacion.rentas_exentas is not None:
                    self.campo_rentas_exentas.setText(str(obligacion.rentas_exentas))
                self.check_protegida_inflacion_uvr.setChecked(obligacion.protegida_inflacion_uvr)
                # Sprint 84 (seguimiento): la casilla no se guarda, se deduce de
                # que haya fecha de admision de la demanda.
                if obligacion.fecha_admision_demanda is not None:
                    self.check_demanda_contenciosa.setChecked(True)
                    self.campo_fecha_admision_demanda.setDate(
                        _qdate(obligacion.fecha_admision_demanda)
                    )
                    self.campo_fecha_notificacion_sentencia.establecer_fecha(
                        obligacion.fecha_notificacion_sentencia
                    )
                    self.campo_fecha_ejecutoria.establecer_fecha(obligacion.fecha_ejecutoria)

            # Beneficiario (Sprint 74): precarga si esta obligacion ya tiene uno
            # persistido -- fuera del elif de arriba, aplica a cualquier area
            # (aunque solo Civil/Familia lo muestra, ver
            # grupo_beneficiario.setVisible en _actualizar_campos_visibles).
            if obligacion.beneficiario is not None:
                beneficiario = obligacion.beneficiario
                self.grupo_beneficiario.setChecked(True)
                self.check_es_el_demandante.setChecked(beneficiario.es_el_demandante)
                indice_tipo_beneficiario = self.combo_tipo_beneficiario.findData(
                    beneficiario.tipo.value
                )
                if indice_tipo_beneficiario >= 0:
                    self.combo_tipo_beneficiario.setCurrentIndex(indice_tipo_beneficiario)
                self.campo_nombre_beneficiario.setText(beneficiario.nombre)
                self.campo_fecha_nacimiento_beneficiario.setDate(
                    _qdate(beneficiario.fecha_nacimiento)
                )
                self.check_estudia.setChecked(bool(beneficiario.estudia))
                self.check_discapacidad_permanente.setChecked(
                    bool(beneficiario.discapacidad_permanente)
                )
                self.campo_relacion_demandante.setText(beneficiario.relacion_demandante or "")
                # Fecha de corte obligatoria (Sprint 74, respuesta del despacho
                # 22/08/2026): reutiliza Obligacion.fecha_fin (mismo campo que
                # fecha_fin_efectiva_recurrente ya esperaba como
                # fecha_fin_manual) -- precarga el checkbox+fecha solo si ya
                # habia una fecha guardada.
                if obligacion.fecha_fin is not None:
                    self.check_fecha_corte_beneficiario.setChecked(True)
                    self.campo_fecha_corte_beneficiario.setDate(_qdate(obligacion.fecha_fin))
        finally:
            session.close()

        # Reaplica la visibilidad condicional (checkboxes/combo_categoria ya
        # precargados) para que, por ejemplo, "Fecha de pago real" quede
        # visible de entrada si la obligacion ya estaba marcada como pagada.
        self._actualizar_campos_visibles()
        self._actualizar_visibilidad_trm()
        self._actualizar_campos_tributario()
        self._actualizar_campos_beneficiario()

    def _fijar_orden_de_tabulacion(self) -> None:
        """Encadena el orden de tabulacion explicitamente (Sprint 37) siguiendo el
        orden visual de arriba hacia abajo de cada seccion (mismo orden en que se
        llamo addRow() mas arriba). Sin esto, Tab salta a los QGroupBox colapsables
        (son checkable, por lo tanto focusable) en vez de entrar a "Tasas e intereses"
        u "Honorarios y costas" -- QFormLayout encadena el tab order automaticamente
        entre filas de un mismo layout, pero no hay encadenamiento automatico ENTRE
        los 3 QFormLayout separados de las 3 secciones colapsables (Sprint 34). El
        orden completo se fija una sola vez, incluyendo campos que solo aplican a
        otras areas: al tabular de verdad, Qt salta los widgets ocultos y usa el
        siguiente visible en esta misma secuencia, asi que sirve para cualquier area.
        """
        orden = [
            self.combo_tipo,
            self.combo_categoria,
            self.campo_concepto,
            self.campo_valor,
            self.campo_fecha_referencia_canon,
            self.campo_fecha_origen,
            self.campo_fecha_inicio,
            self.campo_dia_pago,
            self.combo_tipo_reajuste_anual,
            self.combo_tipo_recurrencia,
            # Sprint 106: widget compuesto -- se encadenan sus controles internos.
            *self.campo_fechas_anuales_fijas.widgets_en_orden_de_tabulacion(),
            self.campo_cantidad_smlmv_uvt,
            self.campo_base_sancion,
            self.campo_meses_extemporaneidad,
            self.check_sancion_agravada,
            self.campo_ingresos_brutos,
            self.campo_devoluciones,
            self.campo_costos,
            self.campo_deducciones,
            self.campo_rentas_exentas,
            self.campo_fecha_fin,
            self.campo_gasto_conservacion,
            self.combo_modo_buena_fe_frutos,
            self.campo_fecha_contestacion_frutos,
            self.check_descuento_equidad_frutos,
            self.combo_base_costas_frutos,
            self.campo_avaluo_derecho_frutos,
            self.campo_expensas_frutos,
            self.campo_mejoras_frutos,
            self.combo_criterio_mejoras_frutos,
            self.check_pagada,
            self.campo_fecha_pago_total,
            self.check_incluir_seguridad_social,
            self.combo_nivel_riesgo_arl,
            self.combo_tipo_contrato_laboral,
            self.check_despido_injustificado,
            self.campo_fecha_fin_pactada,
            self.campo_tasa,
            self.campo_tasa_moratoria,
            self.campo_fecha_vencimiento,
            self.campo_ibc_vigente,
            self.check_anatocismo_demanda_judicial,
            self.check_anatocismo_acuerdo,
            self.campo_anatocismo_fecha_acuerdo,
            self.combo_moneda,
            self.campo_trm_aplicable,
            self.campo_trm_fecha_referencia,
            self.check_aplica_indexacion_ipc,
            self.check_interes_sobre_capital_indexado,
            self.combo_pago_anticipado_modo,
            self.check_mutuo_con_intereses_pactados,
            self.check_pacto_expreso_indexacion,
            self.check_protegida_inflacion_uvr,
            self.check_demanda_contenciosa,
            self.campo_fecha_admision_demanda,
            self.campo_fecha_notificacion_sentencia.check,
            self.campo_fecha_notificacion_sentencia.campo_fecha,
            self.campo_fecha_ejecutoria.check,
            self.campo_fecha_ejecutoria.campo_fecha,
            self.campo_fecha_radicacion_demanda.check,
            self.campo_fecha_radicacion_demanda.campo_fecha,
            self.campo_fecha_reclamo_escrito.check,
            self.campo_fecha_reclamo_escrito.campo_fecha,
            self.campo_fecha_reconocimiento.check,
            self.campo_fecha_reconocimiento.campo_fecha,
            self.campo_dias_suspension_prescripcion,
            self.campo_honorarios_fijos,
            self.campo_cuota_litis_pct,
            self.campo_beneficio_obtenido,
            self.campo_costas_pct,
            self.boton_guardar,
        ]
        for anterior, siguiente in zip(orden, orden[1:], strict=False):
            self.setTabOrder(anterior, siguiente)

    def _aplicar_visibilidad_filas(
        self, layout: QFormLayout, visibilidad_por_widget: dict[QWidget, bool]
    ) -> None:
        """Aplica `set_row_visible` a cada par (widget, visible) de `layout` de una
        sola vez (Sprint 39) -- evita repetir `widget.setVisible(...)` suelto por
        cada campo condicional, que es justo el patron que deja etiquetas huerfanas
        (la fila conserva su QLabel de QFormLayout.addRow(str, widget) visible
        aunque el widget se oculte). Centralizar la iteracion aqui tambien evita que
        el bug reaparezca al agregar un campo condicional nuevo."""
        for widget, visible in visibilidad_por_widget.items():
            set_row_visible(layout, widget, visible)

    def _actualizar_visibilidad_trm(self) -> None:
        es_comercial = self._area == "COMERCIAL"
        es_usd = self.combo_moneda.currentData() == "USD"
        self._aplicar_visibilidad_filas(
            self.layout_tasas_intereses,
            {
                self.campo_trm_aplicable: es_comercial and es_usd,
                self.campo_trm_fecha_referencia: es_comercial and es_usd,
            },
        )

    def _actualizar_indicador_unidad_smlmv_uvt(self) -> None:
        """Muestra junto a `campo_cantidad_smlmv_uvt` la unidad (SMLMV o UVT) que se va
        a aplicar segun `campo_fecha_origen` (Sprint 45), reutilizando la misma
        constante de corte (`FECHA_CORTE_SMLMV_A_UVT`) que ya usa
        `resolver_base_sancion` para el calculo real -- evita duplicar la fecha del
        2020-01-01 en la UI. Se conecta a `campo_fecha_origen.dateChanged` para
        actualizarse en vivo sin necesidad de guardar el formulario."""
        qdate_origen = self.campo_fecha_origen.date()
        fecha_origen = date(qdate_origen.year(), qdate_origen.month(), qdate_origen.day())
        unidad = "UVT" if fecha_origen >= FECHA_CORTE_SMLMV_A_UVT else "SMLMV"
        self.label_unidad_smlmv_uvt.setText(f"Se aplicará como: {unidad}")

    def _actualizar_termino_aplicable(self, *_args) -> None:
        """Muestra el término de prescripción o caducidad que el sistema deduce del
        tipo de proceso elegido y de la fecha de origen (exigibilidad)."""
        qdate_origen = self.campo_fecha_origen.date()
        fecha_origen = date(qdate_origen.year(), qdate_origen.month(), qdate_origen.day())
        self.etiqueta_termino_aplicable.setText(
            descripcion_termino(
                self.combo_tipo_accion_proceso.currentData(),
                fecha_origen,
                fecha_radicacion_demanda=self.campo_fecha_radicacion_demanda.fecha(),
                fecha_reclamo_escrito=self.campo_fecha_reclamo_escrito.fecha(),
                fecha_reconocimiento=self.campo_fecha_reconocimiento.fecha(),
                dias_suspension=self.campo_dias_suspension_prescripcion.value(),
            )
        )

    def _actualizar_campos_tributario(self) -> None:
        if self._area != "TRIBUTARIO":
            return
        categoria = self.combo_categoria.currentData()
        es_impuesto = categoria == "IMPUESTO_A_CARGO"
        es_extemporaneidad = categoria == "SANCION_EXTEMPORANEIDAD"
        es_inexactitud = categoria == "SANCION_INEXACTITUD"
        es_error_aritmetico = categoria == "SANCION_ERROR_ARITMETICO"
        es_renta_liquida = categoria == "RENTA_LIQUIDA"
        es_sancion = es_extemporaneidad or es_inexactitud or es_error_aritmetico

        self._aplicar_visibilidad_filas(
            self.layout_datos_basicos,
            {
                self._contenedor_campo_valor: es_impuesto,
                self.campo_base_sancion: es_sancion,
                self.campo_meses_extemporaneidad: es_extemporaneidad,
                self.campo_ingresos_brutos: es_renta_liquida,
                self.campo_devoluciones: es_renta_liquida,
                self.campo_costos: es_renta_liquida,
                self.campo_deducciones: es_renta_liquida,
                self.campo_rentas_exentas: es_renta_liquida,
            },
        )
        # addRow(check_sancion_agravada) es de un solo argumento -- sin etiqueta
        # separada, no sufre el bug de fila huerfana (Sprint 39).
        self.check_sancion_agravada.setVisible(es_inexactitud)

        # Tope suspensivo (Sprint 84 seguimiento): toda obligacion que es deuda
        # (impuesto o sancion) puede estar en demanda; RENTA_LIQUIDA es informativa.
        self.check_demanda_contenciosa.setVisible(not es_renta_liquida)
        con_demanda = not es_renta_liquida and self.check_demanda_contenciosa.isChecked()
        self._aplicar_visibilidad_filas(
            self.layout_datos_basicos,
            {
                self.campo_fecha_admision_demanda: con_demanda,
                self.label_fecha_tope_24m: con_demanda,
                self.campo_fecha_notificacion_sentencia: con_demanda,
                self.campo_fecha_ejecutoria: con_demanda,
                self.label_fecha_reanudacion_interes: con_demanda,
            },
        )
        self._actualizar_fechas_calculadas_demanda()

    @staticmethod
    def _qdate_a_date(qdate: QDate) -> date:
        return date(qdate.year(), qdate.month(), qdate.day())

    def _actualizar_fechas_calculadas_demanda(self) -> None:
        """Muestra en vivo el mes 24 de la admision y la reanudacion del interes (dia
        siguiente a la ejecutoria; estimada si solo hay notificacion) -- art. 634 par.
        2 E.T., Sprint 131 bloque G. Solo lectura: se recalculan siempre en el motor."""
        admision = self._qdate_a_date(self.campo_fecha_admision_demanda.date())
        self.label_fecha_tope_24m.setText(formatear_fecha(calcular_fecha_tope_24m(admision)))
        ejecutoria = self.campo_fecha_ejecutoria.fecha()
        estimada = False
        notificacion = self.campo_fecha_notificacion_sentencia.fecha()
        if ejecutoria is None and notificacion is not None:
            ejecutoria = estimar_fecha_ejecutoria(notificacion)
            estimada = True
        if ejecutoria is None:
            self.label_fecha_reanudacion_interes.setText("Suspension en curso (sin ejecutoria)")
            return
        texto = formatear_fecha(calcular_fecha_reanudacion_interes(ejecutoria))
        self.label_fecha_reanudacion_interes.setText(
            f"{texto} (ejecutoria estimada)" if estimada else texto
        )

    def _actualizar_campos_beneficiario(self) -> None:
        """Muestra/oculta `check_estudia` (solo NINO) y
        `check_discapacidad_permanente` (solo NINO_DISCAPACIDAD) segun el tipo
        elegido -- arbol de decision del Sprint 74. Tambien recalcula la vista
        previa de vigencia, que depende del tipo."""
        tipo = self.combo_tipo_beneficiario.currentData()
        self.check_estudia.setVisible(tipo == "NINO")
        self.check_discapacidad_permanente.setVisible(tipo == "NINO_DISCAPACIDAD")
        self._actualizar_vigencia_beneficiario()

    def _mostrar_fecha_corte_beneficiario(self, mostrar: bool) -> None:
        """Muestra/oculta el checkbox + campo de fecha de corte obligatoria
        (Sprint 74, respuesta del despacho 22/08/2026) -- solo relevante
        cuando la vigencia del beneficiario no es determinable
        automaticamente. Al ocultar, tambien desmarca el checkbox: si el
        abogado cambia de tipo de beneficiario a uno SI determinable (ej.
        Niño), la fecha de corte manual que haya quedado marcada de un tipo
        anterior no debe seguir aplicando en silencio."""
        self.check_fecha_corte_beneficiario.setVisible(mostrar)
        self.campo_fecha_corte_beneficiario.setVisible(mostrar)
        if self.label_fecha_corte_beneficiario is not None:
            self.label_fecha_corte_beneficiario.setVisible(mostrar)
        if not mostrar:
            self.check_fecha_corte_beneficiario.setChecked(False)

    def _actualizar_vigencia_beneficiario(self) -> None:
        """Vista previa en vivo (Sprint 74) de `calcular_vigencia_alimentos` con
        la fecha de hoy como referencia -- no es el calculo real de la
        liquidacion (esa usa la fecha de corte del expediente al liquidar, ver
        CivilFamiliaStrategy), solo feedback inmediato para el abogado
        mientras captura. Para CONYUGE/PADRES/OTRO (o NINO_DISCAPACIDAD sin
        marcar permanente) el `motivo` deja explicito que la vigencia no es
        determinable automaticamente -- nunca queda en blanco ni inventa un
        valor.

        Tambien muestra/oculta la fecha de corte obligatoria (respuesta del
        despacho, 22/08/2026): solo aplica a obligaciones RECURRENTE (la
        vigencia por beneficiario solo tiene sentido para cuotas periodicas,
        no para una obligacion PUNTUAL de un solo evento)."""
        es_recurrente = self.combo_tipo.currentData() == "RECURRENTE"
        if not self.grupo_beneficiario.isChecked():
            self.label_vigencia_beneficiario.setText("")
            self._mostrar_fecha_corte_beneficiario(False)
            return
        tipo = TipoBeneficiario(self.combo_tipo_beneficiario.currentData())
        qdate_nacimiento = self.campo_fecha_nacimiento_beneficiario.date()
        fecha_nacimiento = date(
            qdate_nacimiento.year(), qdate_nacimiento.month(), qdate_nacimiento.day()
        )
        if fecha_nacimiento > date.today():
            self.label_vigencia_beneficiario.setText(
                "La fecha de nacimiento no puede ser posterior a hoy."
            )
            self._mostrar_fecha_corte_beneficiario(False)
            return
        beneficiario_preview = Beneficiario(
            nombre="",
            fecha_nacimiento=fecha_nacimiento,
            tipo=tipo,
            estudia=self.check_estudia.isChecked() if tipo == TipoBeneficiario.NINO else None,
            discapacidad_permanente=(
                self.check_discapacidad_permanente.isChecked()
                if tipo == TipoBeneficiario.NINO_DISCAPACIDAD
                else None
            ),
        )
        resultado = calcular_vigencia_alimentos(beneficiario_preview, date.today())
        self.label_vigencia_beneficiario.setText(resultado.motivo)
        self._mostrar_fecha_corte_beneficiario(
            es_recurrente and not resultado.determinable_automaticamente
        )

    def _actualizar_campos_visibles(self) -> None:
        if self._area == "LABORAL":
            # SALARIOS_DEJADOS_DE_PERCIBIR (Sprint 93): submodo que reconstruye
            # salario + prestaciones para un periodo SIN contrato vigente
            # (reintegro/salarios caidos), con reajuste anual IPC/SMMLV -- ver
            # LaboralStrategy._liquidar_salarios_dejados_de_percibir
            # (area_strategy/). Muestra el reajuste anual (unico campo que
            # esta categoria necesita y LIQUIDACION_CONTRATO_LABORAL no usa) y
            # oculta despido injustificado/seguridad social (LaboralStrategy
            # los rechaza con ValueError para esta categoria, fuera de alcance
            # de este sprint).
            es_salarios_dejados = (
                self.combo_categoria.currentData() == "SALARIOS_DEJADOS_DE_PERCIBIR"
            )
            es_accion_laboral = (
                self.combo_tipo_accion_proceso.currentData() in ACCIONES_LABORALES_POR_VALOR
            )
            self._aplicar_visibilidad_filas(
                self.layout_datos_basicos,
                {
                    # reutilizado como "fecha de inicio del contrato" o "fecha
                    # de inicio del periodo (DESDE)", ver los label_*.setText
                    # mas abajo.
                    self.campo_fecha_origen: True,
                    self.campo_fecha_inicio: False,
                    self.campo_dia_pago: False,
                    # es_smmlv (Sprint 44, punto 1) / salario_diario (Sprint 96): con
                    # cualquiera de los dos checkboxes marcado, "Valor" se oculta -- el
                    # salario base se resuelve automaticamente al liquidar, digitarlo a
                    # mano no serviria de nada.
                    self._contenedor_campo_valor: (
                        not self.check_es_smmlv.isChecked()
                        and not self.check_salario_diario.isChecked()
                    ),
                    self.campo_salario_diario: self.check_salario_diario.isChecked(),
                    self.campo_dias_laborados_semana: self.check_salario_diario.isChecked(),
                    self.combo_tope_auxilio_base: not es_salarios_dejados,
                    self.campo_fecha_radicacion_demanda: es_accion_laboral,
                    self.campo_fecha_reclamo_escrito: es_accion_laboral,
                    self.campo_fecha_reconocimiento: es_accion_laboral,
                    self.campo_dias_suspension_prescripcion: es_accion_laboral,
                    self.combo_tipo_reajuste_anual: es_salarios_dejados,
                    self.combo_tipo_recurrencia: False,
                    self.campo_fechas_anuales_fijas: False,
                    self.campo_fecha_pago_total: self.check_pagada.isChecked(),
                    self.combo_nivel_riesgo_arl: (
                        not es_salarios_dejados and self.check_incluir_seguridad_social.isChecked()
                    ),
                    self.combo_tipo_contrato_laboral: not es_salarios_dejados,
                    # fecha_fin_pactada (Sprint 92) solo aplica a termino fijo/obra-labor
                    # -- se pide siempre que ese tipo de contrato este seleccionado (no
                    # solo si ya se marco despido injustificado), para que el dato quede
                    # capturado desde el principio del contrato, no solo al momento del
                    # despido. No aplica a SALARIOS_DEJADOS_DE_PERCIBIR (sin despido).
                    self.campo_fecha_fin_pactada: (
                        not es_salarios_dejados
                        and self.combo_tipo_contrato_laboral.currentData()
                        in ("FIJO", "OBRA_LABOR")
                    ),
                },
            )
            self.check_despido_injustificado.setVisible(not es_salarios_dejados)
            self.check_incluir_seguridad_social.setVisible(not es_salarios_dejados)
            if self.label_fecha_origen is not None:
                self.label_fecha_origen.setText(
                    "Fecha de inicio del periodo (DESDE)"
                    if es_salarios_dejados
                    else "Fecha de inicio del contrato"
                )
            if self.label_fecha_fin is not None:
                self.label_fecha_fin.setText(
                    "Fecha de fin del periodo (HASTA)"
                    if es_salarios_dejados
                    else "Fecha de terminacion de contrato"
                )
            self.check_anatocismo_demanda_judicial.setVisible(False)
            self.check_anatocismo_acuerdo.setVisible(False)
            set_row_visible(
                self.layout_tasas_intereses, self.campo_anatocismo_fecha_acuerdo, False
            )
            return

        es_civil_familia = self._area == "CIVIL_FAMILIA"
        # Fruto civil (Sprint 100): siempre PUNTUAL -- el periodo de privacion
        # se fija con fecha inicial/final, no con cuotas recurrentes. Forzar el
        # combo vuelve a disparar este metodo (re-entrada inofensiva).
        es_fruto_civil = es_civil_familia and self._es_fruto_civil()
        if es_fruto_civil and self.combo_tipo.currentData() != "PUNTUAL":
            self.combo_tipo.setCurrentIndex(self.combo_tipo.findData("PUNTUAL"))
        es_recurrente = self.combo_tipo.currentData() == "RECURRENTE"
        # Fechas anuales fijas (Sprint 73): mismo alcance que el reajuste anual
        # arriba (solo Civil/Familia) -- gastos de vestuario u otros gastos que
        # se repiten cada año en fechas concretas, no una cuota mensual.
        es_fechas_fijas = self.combo_tipo_recurrencia.currentData() == "FECHAS_ANUALES_FIJAS"
        self._aplicar_visibilidad_filas(
            self.layout_datos_basicos,
            {
                self.campo_fecha_pago_total: False,
                self.campo_fecha_origen: not es_recurrente,
                self.campo_fecha_inicio: es_recurrente,
                # Dia de pago no aplica cuando la recurrencia es de fechas anuales
                # fijas: las fechas de cada cuota vienen de la lista MM-DD, no de un
                # dia fijo del mes.
                self.campo_dia_pago: es_recurrente and not (es_civil_familia and es_fechas_fijas),
                # Reajuste anual (Sprint 41): solo Civil/Familia -- Comercial tambien
                # admite RECURRENTE pero el reajuste SMMLV/IPC es exclusivo de cuotas
                # alimentarias (ver plan del Sprint 41, alcance excluido: Laboral queda
                # para otro sprint, Comercial nunca lo pidio).
                self.combo_tipo_reajuste_anual: es_recurrente and es_civil_familia,
                self.combo_tipo_recurrencia: es_recurrente and es_civil_familia,
                self.campo_fechas_anuales_fijas: es_recurrente
                and es_civil_familia
                and es_fechas_fijas,
                self.combo_tipo: self._area != "TRIBUTARIO" and not es_fruto_civil,
                self.campo_fecha_fin: es_fruto_civil,
                self.campo_fecha_referencia_canon: es_fruto_civil,
                self.campo_gasto_conservacion: es_fruto_civil,
                self.combo_modo_buena_fe_frutos: es_fruto_civil,
                self.campo_fecha_contestacion_frutos: es_fruto_civil
                and self.combo_modo_buena_fe_frutos.currentData() == "BUENA_FE",
                self.check_descuento_equidad_frutos: es_fruto_civil,
                self.combo_base_costas_frutos: es_fruto_civil,
                self.campo_avaluo_derecho_frutos: es_fruto_civil
                and self.combo_base_costas_frutos.currentData() != "TOTAL_FRUTOS",
                self.campo_expensas_frutos: es_fruto_civil,
                self.campo_mejoras_frutos: es_fruto_civil
                and self.combo_modo_buena_fe_frutos.currentData() == "BUENA_FE",
                self.combo_criterio_mejoras_frutos: es_fruto_civil
                and self.combo_modo_buena_fe_frutos.currentData() == "BUENA_FE",
            },
        )
        self.label_nota_fruto_civil.setVisible(es_fruto_civil)
        if es_civil_familia:
            # Sin tasa ni indexacion de la obligacion (el fruto civil no genera
            # interes y ya se indexa mes a mes) ni beneficiario de alimentos.
            self.grupo_tasas_intereses.setVisible(not es_fruto_civil)
            self.grupo_beneficiario.setVisible(not es_fruto_civil)
        if self.label_valor is not None:
            self.label_valor.setText("Canon mensual del activo" if es_fruto_civil else "Valor")
        if self.label_fecha_origen is not None:
            self.label_fecha_origen.setText(
                "Inicio del periodo de privación"
                if es_fruto_civil
                else "Fecha de origen (Puntual)"
            )
        if self.label_fecha_fin is not None:
            self.label_fecha_fin.setText(
                "Fin del periodo de privación"
                if es_fruto_civil
                else "Fecha de terminacion de contrato"
            )

        es_comercial = self._area == "COMERCIAL"
        mostrar_anatocismo = es_comercial and not es_recurrente
        self.check_anatocismo_demanda_judicial.setVisible(mostrar_anatocismo)
        self.check_anatocismo_acuerdo.setVisible(mostrar_anatocismo)
        set_row_visible(
            self.layout_tasas_intereses,
            self.campo_anatocismo_fecha_acuerdo,
            mostrar_anatocismo and self.check_anatocismo_acuerdo.isChecked(),
        )

    def guardar(self) -> int:
        if self._area == "LABORAL":
            return self._guardar_laboral()
        if self._area == "TRIBUTARIO":
            return self._guardar_tributario()

        es_sancionatorio = self._area == "SANCIONATORIO"
        es_honorarios = self._area == "HONORARIOS"

        try:
            tasa = Decimal(self.campo_tasa.text())
            if es_sancionatorio or es_honorarios:
                # No se usa: el motor calcula el monto desde cantidad_smlmv_uvt o
                # honorarios_fijos_pactados/cuota_litis_pactada_pct/beneficio_obtenido.
                valor = Decimal("0.00")
            else:
                valor = Decimal(self.campo_valor.text())
        except InvalidOperation as error:
            raise ValueError("Valor y tasa deben ser numeros validos.") from error

        if not es_sancionatorio and not es_honorarios and valor <= Decimal("0"):
            raise ValueError("El valor de la obligacion debe ser mayor que cero.")

        # Sprint 100: el fruto civil no genera interes -- se guarda tasa 0 (la
        # fila de tasa esta oculta) y nunca beneficiario de alimentos.
        es_fruto_civil = self._area == "CIVIL_FAMILIA" and self._es_fruto_civil()
        if es_fruto_civil:
            tasa = Decimal("0.00")
            self.grupo_beneficiario.setChecked(False)

        self._validar_rango(tasa, Decimal("0"), Decimal("1000"), "La tasa efectiva anual")
        self._validar_concepto_no_vacio()
        if self._area == "CIVIL_FAMILIA" and not es_fruto_civil:
            self._validar_beneficiario()

        fecha_fin_beneficiario = self._fecha_corte_beneficiario_manual()

        parseo_por_area = {
            "SANCIONATORIO": self._parse_campos_sancionatorio,
            "HONORARIOS": self._parse_campos_honorarios,
            "COMERCIAL": self._parse_campos_comercial,
        }.get(self._area, self._parse_campos_civil_familia)
        campos_area = {**self._CAMPOS_AREA_POR_DEFECTO, **parseo_por_area()}

        tipo = TipoObligacion(self.combo_tipo.currentData())
        qdate_origen = self.campo_fecha_origen.date()
        fecha_origen = date(qdate_origen.year(), qdate_origen.month(), qdate_origen.day())
        qdate_inicio = self.campo_fecha_inicio.date()
        fecha_inicio = date(qdate_inicio.year(), qdate_inicio.month(), qdate_inicio.day())

        fecha_relevante = fecha_origen if tipo == TipoObligacion.PUNTUAL else fecha_inicio
        self._validar_fecha_no_posterior_a_corte(fecha_relevante)

        fecha_fin = fecha_fin_beneficiario if tipo == TipoObligacion.RECURRENTE else None
        if es_fruto_civil:
            fecha_fin = self._qdate_a_date(self.campo_fecha_fin.date())
            if fecha_fin < fecha_origen:
                raise ValueError(
                    "La fecha final del periodo de privación no puede ser anterior a la inicial."
                )
            campos_area["fecha_referencia_canon"] = self._qdate_a_date(
                self.campo_fecha_referencia_canon.date()
            )
            campos_area["gasto_conservacion_mensual"] = self._parse_gasto_conservacion()
            campos_area.update(self._parse_parametros_fruto_civil(campos_area))

        session = session_module.get_session()
        obligacion_id = guardar_o_actualizar(
            session,
            Obligacion,
            self._obligacion_id,
            expediente_id=self._expediente_id,
            tipo=tipo,
            concepto=self.campo_concepto.text().strip(),
            categoria=self.combo_categoria.currentData(),
            fecha_origen=fecha_origen if tipo == TipoObligacion.PUNTUAL else fecha_inicio,
            valor=valor,
            tasa_efectiva_anual=tasa,
            aplica_indexacion_ipc=self.check_aplica_indexacion_ipc.isChecked()
            and not es_fruto_civil,
            interes_sobre_capital_indexado=self.check_interes_sobre_capital_indexado.isChecked()
            and not es_fruto_civil,
            pago_anticipado_modo=self.combo_pago_anticipado_modo.currentData() or "IMPUTAR",
            mutuo_con_intereses_pactados=self.check_mutuo_con_intereses_pactados.isChecked(),
            dia_pago=self.campo_dia_pago.value() if tipo == TipoObligacion.RECURRENTE else None,
            fecha_inicio=fecha_inicio if tipo == TipoObligacion.RECURRENTE else None,
            fecha_fin=fecha_fin,
            tipo_accion_proceso=self.combo_tipo_accion_proceso.currentData(),
            **campos_area,
        )
        self._guardar_beneficiario(session, obligacion_id)
        session.close()
        return obligacion_id

    def _es_fruto_civil(self) -> bool:
        return self.combo_categoria.currentData() == "FRUTO_CIVIL"

    def _parse_parametros_fruto_civil(self, campos_area: dict) -> dict:
        """Buena fe, descuento de equidad y base de costas del fruto civil (Sprint 131,
        bloque J). Lo que no aplica se guarda en su valor por defecto."""
        es_buena_fe = self.combo_modo_buena_fe_frutos.currentData() == "BUENA_FE"
        equidad = self.check_descuento_equidad_frutos.isChecked()
        if equidad and campos_area.get("gasto_conservacion_mensual"):
            raise ValueError(
                "El descuento de equidad del 15 % solo aplica cuando no se prueban gastos: "
                "deje vacío el gasto de conservación o desmarque el descuento."
            )
        base_costas = self.combo_base_costas_frutos.currentData() or "TOTAL_FRUTOS"
        avaluo = None
        if base_costas != "TOTAL_FRUTOS":
            texto = self.campo_avaluo_derecho_frutos.text().strip()
            try:
                avaluo = Decimal(texto)
            except InvalidOperation as error:
                raise ValueError(
                    "Esta base de costas exige el avalúo del derecho disputado, como un "
                    "número válido."
                ) from error
            if avaluo < Decimal("0"):
                raise ValueError("El avalúo del derecho disputado no puede ser negativo.")
        expensas = self.campo_expensas_frutos.toPlainText().strip()
        mejoras = self.campo_mejoras_frutos.toPlainText().strip() if es_buena_fe else ""
        parsear_expensas(expensas)  # valida el formato antes de guardar
        parsear_mejoras(mejoras)
        return {
            "expensas_frutos": expensas or None,
            "mejoras_frutos": mejoras or None,
            "criterio_mejoras_frutos": (
                self.combo_criterio_mejoras_frutos.currentData() or "VALOR_OBRAS"
            ),
            "modo_buena_fe_frutos": "BUENA_FE" if es_buena_fe else "MALA_FE",
            "fecha_contestacion_frutos": (
                self._qdate_a_date(self.campo_fecha_contestacion_frutos.date())
                if es_buena_fe
                else None
            ),
            "descuento_equidad_frutos": equidad,
            "base_costas_frutos": base_costas,
            "avaluo_derecho_frutos": avaluo,
        }

    def _parse_gasto_conservacion(self) -> Decimal | None:
        """Gasto ordinario de conservacion mensual del fruto civil (Sprint 100):
        opcional -- vacio = None (sin gasto)."""
        texto = self.campo_gasto_conservacion.text().strip()
        if not texto:
            return None
        try:
            gasto = Decimal(texto)
        except InvalidOperation as error:
            raise ValueError(
                "El gasto de conservación mensual debe ser un número válido."
            ) from error
        if gasto < Decimal("0"):
            raise ValueError("El gasto de conservación mensual no puede ser negativo.")
        return gasto

    def _fecha_corte_beneficiario_manual(self) -> date | None:
        """Fecha de corte manual (Sprint 74, respuesta del despacho
        22/08/2026) si el abogado la proporciono -- None si no aplica (grupo
        de beneficiario desmarcado, area distinta de Civil/Familia, o
        checkbox de fecha de corte sin marcar)."""
        if self._area != "CIVIL_FAMILIA" or not self.grupo_beneficiario.isChecked():
            return None
        if not self.check_fecha_corte_beneficiario.isChecked():
            return None
        qdate = self.campo_fecha_corte_beneficiario.date()
        return date(qdate.year(), qdate.month(), qdate.day())

    def _validar_beneficiario(self) -> None:
        """Valida los campos de `grupo_beneficiario` ANTES de persistir nada
        (mismo momento que el resto de validaciones de `guardar()`) -- si
        `_guardar_beneficiario` fuera quien validara, un nombre vacio dejaria
        la `Obligacion` ya guardada sin su `Beneficiario` correspondiente."""
        if not self.grupo_beneficiario.isChecked():
            return
        if not self.campo_nombre_beneficiario.text().strip():
            raise ValueError(
                "El nombre del beneficiario es obligatorio si se captura su información."
            )
        qdate_nacimiento = self.campo_fecha_nacimiento_beneficiario.date()
        fecha_nacimiento = date(
            qdate_nacimiento.year(), qdate_nacimiento.month(), qdate_nacimiento.day()
        )
        if fecha_nacimiento > date.today():
            raise ValueError("La fecha de nacimiento del beneficiario no puede ser futura.")

        # Fecha de corte obligatoria (Sprint 74, respuesta del despacho
        # 22/08/2026): solo aplica a RECURRENTE -- una obligacion PUNTUAL no
        # tiene "vigencia" en el sentido de cuotas periodicas que topar.
        if TipoObligacion(self.combo_tipo.currentData()) == TipoObligacion.RECURRENTE:
            tipo_beneficiario = TipoBeneficiario(self.combo_tipo_beneficiario.currentData())
            beneficiario_preview = Beneficiario(
                nombre="",
                fecha_nacimiento=fecha_nacimiento,
                tipo=tipo_beneficiario,
                estudia=(
                    self.check_estudia.isChecked()
                    if tipo_beneficiario == TipoBeneficiario.NINO
                    else None
                ),
                discapacidad_permanente=(
                    self.check_discapacidad_permanente.isChecked()
                    if tipo_beneficiario == TipoBeneficiario.NINO_DISCAPACIDAD
                    else None
                ),
            )
            validar_fecha_corte_beneficiario_obligatoria(
                beneficiario_preview,
                self._fecha_corte_beneficiario_manual(),
                date.today(),
            )

    def _guardar_beneficiario(self, session, obligacion_id: int) -> None:
        """Crea/actualiza/elimina el `Beneficiario` 1:1 de esta obligacion
        (Sprint 74) -- ya validado por `_validar_beneficiario`. Solo aplica a
        Civil/Familia (unica area donde `grupo_beneficiario` es visible). Si
        el grupo esta desmarcado se elimina cualquier `Beneficiario`
        existente en vez de dejar una fila huerfana con datos que el abogado
        ya no confirma."""
        if self._area != "CIVIL_FAMILIA":
            return
        existente = session.query(Beneficiario).filter_by(obligacion_id=obligacion_id).first()
        if not self.grupo_beneficiario.isChecked():
            if existente is not None:
                session.delete(existente)
                session.commit()
            return

        tipo = TipoBeneficiario(self.combo_tipo_beneficiario.currentData())
        qdate_nacimiento = self.campo_fecha_nacimiento_beneficiario.date()
        fecha_nacimiento = date(
            qdate_nacimiento.year(), qdate_nacimiento.month(), qdate_nacimiento.day()
        )
        campos = dict(
            obligacion_id=obligacion_id,
            nombre=self.campo_nombre_beneficiario.text().strip(),
            fecha_nacimiento=fecha_nacimiento,
            tipo=tipo,
            es_el_demandante=self.check_es_el_demandante.isChecked(),
            estudia=self.check_estudia.isChecked() if tipo == TipoBeneficiario.NINO else None,
            discapacidad_permanente=(
                self.check_discapacidad_permanente.isChecked()
                if tipo == TipoBeneficiario.NINO_DISCAPACIDAD
                else None
            ),
            relacion_demandante=self.campo_relacion_demandante.text().strip() or None,
        )
        if existente is not None:
            for campo, valor_campo in campos.items():
                setattr(existente, campo, valor_campo)
        else:
            session.add(Beneficiario(**campos))
        session.commit()

    def _parse_decimales(self, campos: list[QLineEdit], mensaje_error: str) -> list[Decimal]:
        """Parsea 1+ QLineEdit a Decimal bajo un solo mensaje de error compartido --
        replica el try/except conjunto que ya usaban los bloques por area de guardar()
        (ej. tasa moratoria + IBC bajo un mismo mensaje)."""
        try:
            return [Decimal(campo.text()) for campo in campos]
        except InvalidOperation as error:
            raise ValueError(mensaje_error) from error

    def _validar_rango(
        self, valor: Decimal, minimo: Decimal, maximo: Decimal, nombre_campo: str
    ) -> None:
        """Rechaza valores fuera de un rango de sentido comun (Sprint 24) -- no es la
        validacion de usura (esa sigue viviendo en usury_validator.py y corre solo al
        liquidar), es solo para atajar errores de tecleo al guardar (ej. una tasa
        pactada de 99999%)."""
        if valor < minimo or valor > maximo:
            raise ValueError(f"{nombre_campo} debe estar entre {minimo} y {maximo}.")

    def _validar_concepto_no_vacio(self) -> None:
        if not self.campo_concepto.text().strip():
            raise ValueError("El concepto es obligatorio.")

    def _validar_fecha_no_posterior_a_corte(
        self, fecha: date, nombre_fecha: str = "La fecha de origen/inicio"
    ) -> None:
        """La fecha de origen/inicio de una obligacion no puede quedar despues de la
        fecha de corte del expediente (Sprint 24): de lo contrario la liquidacion no
        tendria ningun dia que acumular intereses, y el dato casi siempre es un error
        de captura (ano equivocado, dia/mes invertido)."""
        session = session_module.get_session()
        try:
            expediente = session.get(Expediente, self._expediente_id)
        finally:
            session.close()
        if fecha > expediente.fecha_corte_default:
            raise ValueError(
                f"{nombre_fecha} no puede ser posterior a la fecha de corte "
                f"del expediente ({formatear_fecha(expediente.fecha_corte_default)})."
            )

    def _envolver_campo_con_iconos(self, campo: QLineEdit) -> QWidget:
        """Envuelve `campo` en un contenedor horizontal con un icono de
        advertencia oculto por defecto que `_marcar_campo_invalido` muestra
        cuando la validacion en tiempo real detecta un error. QFormLayout no
        admite dos widgets de "campo" en la misma fila sin este contenedor
        intermedio -- por eso las llamadas que antes ocultaban `campo`
        directamente (para ocultar/mostrar toda la fila segun el area) ahora
        deben apuntar al contenedor devuelto por este metodo, no al QLineEdit
        interno (ver __init__).

        El icono informativo de un valor por defecto (Sprint 34, antes tambien
        construido aqui via `icono_info=`) se extrajo al helper compartido
        `agregar_ayuda` (app/views/form_utils.py, Sprint 59) -- ver el call
        site de "Tasa efectiva anual" en __init__, que envuelve el contenedor
        que devuelve este metodo con `agregar_ayuda` para agregar ese icono
        y la fila al layout.
        """
        contenedor = QWidget()
        layout_fila = QHBoxLayout(contenedor)
        layout_fila.setContentsMargins(0, 0, 0, 0)
        layout_fila.addWidget(campo)
        etiqueta_advertencia = QLabel()
        etiqueta_advertencia.setPixmap(icon("warning").pixmap(16, 16))
        etiqueta_advertencia.setVisible(False)
        layout_fila.addWidget(etiqueta_advertencia)
        self._iconos_advertencia[campo] = etiqueta_advertencia
        return contenedor

    def _marcar_campo_invalido(self, campo: QLineEdit, mensaje: str) -> None:
        campo.setProperty("class", "invalid")
        campo.setToolTip(mensaje)
        campo.style().unpolish(campo)
        campo.style().polish(campo)
        icono_advertencia = self._iconos_advertencia.get(campo)
        if icono_advertencia is not None:
            icono_advertencia.setToolTip(mensaje)
            icono_advertencia.setVisible(True)

    def _marcar_campo_valido(self, campo: QLineEdit, tooltip_original: str = "") -> None:
        campo.setProperty("class", "")
        campo.setToolTip(tooltip_original)
        campo.style().unpolish(campo)
        campo.style().polish(campo)
        icono_advertencia = self._iconos_advertencia.get(campo)
        if icono_advertencia is not None:
            icono_advertencia.setVisible(False)

    def _validar_concepto_en_tiempo_real(self) -> None:
        tooltip_original = (
            "Descripcion corta de la obligacion (ej. 'Cuota alimentaria noviembre 2025')."
        )
        try:
            self._validar_concepto_no_vacio()
        except ValueError as error:
            self._marcar_campo_invalido(self.campo_concepto, str(error))
        else:
            self._marcar_campo_valido(self.campo_concepto, tooltip_original)

    def _validar_valor_en_tiempo_real(self) -> None:
        tooltip_original = (
            "Monto en pesos (o en la moneda elegida) sobre el que se calculan los intereses."
        )
        texto = self.campo_valor.text().strip()
        if not texto:
            self._marcar_campo_valido(self.campo_valor, tooltip_original)
            return
        try:
            valor = Decimal(texto)
        except InvalidOperation:
            self._marcar_campo_invalido(self.campo_valor, "El valor debe ser un numero valido.")
            return
        if valor <= Decimal("0"):
            self._marcar_campo_invalido(
                self.campo_valor, "El valor de la obligacion debe ser mayor que cero."
            )
            return
        self._marcar_campo_valido(self.campo_valor, tooltip_original)

    def _validar_tasa_en_tiempo_real(self) -> None:
        tooltip_original = (
            "Tasa de interes pactada o aplicable, en porcentaje efectivo anual (%EA)."
        )
        texto = self.campo_tasa.text().strip()
        if not texto:
            self._marcar_campo_valido(self.campo_tasa, tooltip_original)
            return
        try:
            tasa = Decimal(texto)
        except InvalidOperation:
            self._marcar_campo_invalido(
                self.campo_tasa, "La tasa efectiva anual debe ser un numero valido."
            )
            return
        try:
            self._validar_rango(tasa, Decimal("0"), Decimal("1000"), "La tasa efectiva anual")
        except ValueError as error:
            self._marcar_campo_invalido(self.campo_tasa, str(error))
        else:
            self._marcar_campo_valido(self.campo_tasa, tooltip_original)

    def _parse_campos_civil_familia(self) -> dict:
        if self.combo_tipo.currentData() != "RECURRENTE":
            return {}
        tipo_recurrencia = TipoRecurrencia(self.combo_tipo_recurrencia.currentData())
        campos = {
            "tipo_reajuste_anual": TipoReajusteAnual(self.combo_tipo_reajuste_anual.currentData()),
            "tipo_recurrencia": tipo_recurrencia,
            "fechas_anuales_fijas": None,
        }
        if tipo_recurrencia == TipoRecurrencia.FECHAS_ANUALES_FIJAS:
            fechas = self.campo_fechas_anuales_fijas.fechas_mm_dd()
            # serializar_fechas_anuales valida formato/lista vacia y lanza
            # ValueError -- _guardar_y_cerrar ya lo captura y lo muestra como
            # "Datos invalidos" (mismo patron que el resto de validaciones de
            # este dialogo).
            campos["fechas_anuales_fijas"] = serializar_fechas_anuales(fechas)
        return campos

    def _parse_campos_sancionatorio(self) -> dict:
        (cantidad_smlmv_uvt,) = self._parse_decimales(
            [self.campo_cantidad_smlmv_uvt], "Cantidad SMLMV/UVT debe ser un numero valido."
        )
        if cantidad_smlmv_uvt <= Decimal("0"):
            raise ValueError("La cantidad de SMLMV/UVT debe ser mayor que cero.")
        return {"cantidad_smlmv_uvt": cantidad_smlmv_uvt}

    def _parse_campos_honorarios(self) -> dict:
        honorarios_fijos, cuota_litis_pct, beneficio_obtenido = self._parse_decimales(
            [
                self.campo_honorarios_fijos,
                self.campo_cuota_litis_pct,
                self.campo_beneficio_obtenido,
            ],
            "Honorarios fijos, % cuota litis y beneficio obtenido deben ser numeros validos.",
        )
        self._validar_rango(
            cuota_litis_pct, Decimal("0"), Decimal("100"), "El % de cuota litis pactada"
        )
        costas_pct = None
        texto_costas = self.campo_costas_pct.text().strip()
        if texto_costas:
            (costas_pct,) = self._parse_decimales(
                [self.campo_costas_pct], "% Costas judiciales debe ser un numero valido."
            )
            self._validar_rango(
                costas_pct, Decimal("0"), Decimal("100"), "El % de costas judiciales"
            )
        return {
            "honorarios_fijos_pactados": honorarios_fijos,
            "cuota_litis_pactada_pct": cuota_litis_pct,
            "beneficio_obtenido": beneficio_obtenido,
            "costas_pct_manual": costas_pct,
        }

    def _parse_campos_comercial(self) -> dict:
        tasa_moratoria, ibc_vigente = self._parse_decimales(
            [self.campo_tasa_moratoria, self.campo_ibc_vigente],
            "Tasa moratoria e IBC vigente deben ser numeros validos.",
        )
        self._validar_rango(
            tasa_moratoria, Decimal("0"), Decimal("1000"), "La tasa moratoria anual"
        )
        self._validar_rango(ibc_vigente, Decimal("0"), Decimal("1000"), "El IBC vigente anual")
        qdate_vencimiento = self.campo_fecha_vencimiento.date()
        fecha_vencimiento = date(
            qdate_vencimiento.year(), qdate_vencimiento.month(), qdate_vencimiento.day()
        )

        moneda = self.combo_moneda.currentData()
        trm_aplicable = None
        trm_fecha_referencia = None
        if moneda == "USD":
            (trm_aplicable,) = self._parse_decimales(
                [self.campo_trm_aplicable], "La TRM aplicable debe ser un numero valido."
            )
            qdate_trm = self.campo_trm_fecha_referencia.date()
            trm_fecha_referencia = date(qdate_trm.year(), qdate_trm.month(), qdate_trm.day())

        anatocismo_demanda_judicial = self.check_anatocismo_demanda_judicial.isChecked()
        anatocismo_fecha_acuerdo = None
        if self.check_anatocismo_acuerdo.isChecked():
            qdate_acuerdo = self.campo_anatocismo_fecha_acuerdo.date()
            anatocismo_fecha_acuerdo = date(
                qdate_acuerdo.year(), qdate_acuerdo.month(), qdate_acuerdo.day()
            )

        return {
            "tasa_moratoria_anual": tasa_moratoria,
            "fecha_vencimiento": fecha_vencimiento,
            "ibc_vigente_anual": ibc_vigente,
            "moneda": moneda,
            "trm_aplicable": trm_aplicable,
            "trm_fecha_referencia": trm_fecha_referencia,
            "anatocismo_demanda_judicial": anatocismo_demanda_judicial,
            "anatocismo_fecha_acuerdo": anatocismo_fecha_acuerdo,
            # pacto_expreso_indexacion (Sprint 43): habilita el modo (b) de la regla
            # XOR de indexacion IPC -- ver ComercialStrategy._validar_obligacion_comercial.
            "pacto_expreso_indexacion": self.check_pacto_expreso_indexacion.isChecked(),
        }

    def _guardar_laboral(self) -> int:
        categoria = self.combo_categoria.currentData()
        # SALARIOS_DEJADOS_DE_PERCIBIR (Sprint 93): unica categoria de Laboral
        # que es RECURRENTE (representa un periodo entero DESDE/HASTA sin
        # contrato vigente, no un hecho puntual) -- ver LaboralStrategy.
        # _validar_obligacion_laboral (area_strategy/), que exige
        # exactamente esta combinacion (RECURRENTE solo para esta categoria,
        # PUNTUAL para el resto). El usuario nunca elige "Tipo" directamente
        # en Laboral (combo_tipo permanece oculto, igual que antes de este
        # sprint) -- se infiere 1:1 de la categoria.
        es_salarios_dejados = categoria == "SALARIOS_DEJADOS_DE_PERCIBIR"
        tipo = TipoObligacion.RECURRENTE if es_salarios_dejados else TipoObligacion.PUNTUAL
        tipo_reajuste_anual = (
            TipoReajusteAnual(self.combo_tipo_reajuste_anual.currentData())
            if es_salarios_dejados
            else TipoReajusteAnual.NINGUNO
        )

        es_smmlv = self.check_es_smmlv.isChecked()
        salario_diario = None
        dias_laborados_semana = None
        qdate_inicio = self.campo_fecha_origen.date()
        fecha_inicio = date(qdate_inicio.year(), qdate_inicio.month(), qdate_inicio.day())

        if es_smmlv:
            # El salario se resuelve aqui mismo (no solo en LaboralStrategy)
            # para que la columna `valor` de la tabla de obligaciones muestre
            # de inmediato un numero con sentido -- LaboralStrategy lo vuelve a
            # resolver en cada liquidacion desde parametros_legales, asi que
            # esto es solo una foto inicial, no la fuente de verdad.
            valor = get_smlmv_for_year(fecha_inicio.year)
        elif self.check_salario_diario.isChecked():
            # salario_diario/dias_laborados_semana (Sprint 96, wiring de UI):
            # mismo criterio que es_smmlv arriba -- se resuelve aqui tambien
            # como foto inicial de `valor`; LaboralStrategy.liquidar() vuelve a
            # resolverlo desde estas 2 columnas en cada liquidacion via
            # salario_diario_a_mensual, que ya valida los mismos 2 rangos.
            try:
                salario_diario = Decimal(self.campo_salario_diario.text())
            except InvalidOperation as error:
                raise ValueError("El salario diario debe ser un numero valido.") from error
            if salario_diario < Decimal("0"):
                raise ValueError("El salario diario no puede ser negativo.")
            dias_laborados_semana = self.campo_dias_laborados_semana.value()
            valor = salario_diario_a_mensual(salario_diario, dias_laborados_semana)
        else:
            try:
                valor = Decimal(self.campo_valor.text())
            except InvalidOperation as error:
                raise ValueError("El valor (salario base) debe ser un numero valido.") from error
            if valor <= Decimal("0"):
                raise ValueError("El valor de la obligacion debe ser mayor que cero.")
        self._validar_concepto_no_vacio()

        self._validar_fecha_no_posterior_a_corte(fecha_inicio)
        qdate_fin = self.campo_fecha_fin.date()
        fecha_fin = date(qdate_fin.year(), qdate_fin.month(), qdate_fin.day())

        fecha_pago_total = None
        pagada = False
        if self.check_pagada.isChecked():
            qdate_pago = self.campo_fecha_pago_total.date()
            fecha_pago_total = date(qdate_pago.year(), qdate_pago.month(), qdate_pago.day())
            pagada = True

        # incluir_seguridad_social/despido_injustificado (Sprint 93): forzados a
        # False/None para SALARIOS_DEJADOS_DE_PERCIBIR sin importar el estado
        # interno de los checkboxes (ocultos para esta categoria, ver
        # _actualizar_campos_visibles) -- si el usuario los marco mientras
        # tenia LIQUIDACION_CONTRATO_LABORAL elegida y despues cambio de
        # categoria sin destildarlos, esto evita que LaboralStrategy rechace
        # el guardado con ValueError por un estado que la UI ya no deja ver.
        incluir_seguridad_social = (
            not es_salarios_dejados and self.check_incluir_seguridad_social.isChecked()
        )
        nivel_riesgo_arl = (
            self.combo_nivel_riesgo_arl.currentData() if incluir_seguridad_social else None
        )

        # tipo_contrato_laboral/despido_injustificado/fecha_fin_pactada (Sprint 92):
        # indemnizacion por despido injustificado (Art. 64 CST) -- ver
        # DismissalIndemnityCalculator. fecha_fin_pactada solo se guarda para
        # termino fijo/obra-labor (None para INDEFINIDO, donde no aplica).
        # No aplica a SALARIOS_DEJADOS_DE_PERCIBIR -- ver comentario arriba.
        tipo_contrato_laboral = TipoContratoLaboral(self.combo_tipo_contrato_laboral.currentData())
        despido_injustificado = (
            not es_salarios_dejados and self.check_despido_injustificado.isChecked()
        )
        fecha_fin_pactada = None
        if not es_salarios_dejados and tipo_contrato_laboral in (
            TipoContratoLaboral.FIJO,
            TipoContratoLaboral.OBRA_LABOR,
        ):
            qdate_fin_pactada = self.campo_fecha_fin_pactada.date()
            fecha_fin_pactada = date(
                qdate_fin_pactada.year(), qdate_fin_pactada.month(), qdate_fin_pactada.day()
            )
            # Sprint 111 (regresion del Sprint 24): DismissalIndemnityCalculator
            # (dismissal_indemnity.py) ya rechaza fecha_fin_pactada <=
            # fecha_terminacion, pero solo se disparaba al liquidar -- un error
            # de captura (ej. año de vencimiento mal digitado) se guardaba sin
            # aviso y solo aparecia semanas despues, al liquidar la
            # indemnizacion por despido injustificado.
            if fecha_fin_pactada <= fecha_fin:
                raise ValueError(
                    "La fecha de fin pactada debe ser posterior a la fecha de fin/"
                    "terminacion del contrato."
                )

        session = session_module.get_session()
        obligacion_id = guardar_o_actualizar(
            session,
            Obligacion,
            self._obligacion_id,
            expediente_id=self._expediente_id,
            tipo=tipo,
            concepto=self.campo_concepto.text().strip(),
            categoria=categoria,
            fecha_origen=fecha_inicio,
            valor=valor,
            tasa_efectiva_anual=Decimal("0.00"),
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            pagada=pagada,
            fecha_pago_total=fecha_pago_total,
            incluir_seguridad_social=incluir_seguridad_social,
            nivel_riesgo_arl=nivel_riesgo_arl,
            es_smmlv=es_smmlv,
            salario_diario=salario_diario,
            dias_laborados_semana=dias_laborados_semana,
            tope_auxilio_base=self.combo_tope_auxilio_base.currentData() or "DEVENGADO_MES",
            fecha_radicacion_demanda=self.campo_fecha_radicacion_demanda.fecha(),
            fecha_reclamo_escrito=self.campo_fecha_reclamo_escrito.fecha(),
            fecha_reconocimiento=self.campo_fecha_reconocimiento.fecha(),
            dias_suspension_prescripcion=self.campo_dias_suspension_prescripcion.value(),
            tipo_contrato_laboral=tipo_contrato_laboral,
            despido_injustificado=despido_injustificado,
            fecha_fin_pactada=fecha_fin_pactada,
            tipo_accion_proceso=self.combo_tipo_accion_proceso.currentData(),
            # aplica_indexacion_ipc (Sprint 43): antes de este sprint, _guardar_laboral
            # nunca lo pasaba (el checkbox estaba oculto para LABORAL) -- ahora es
            # visible, ver LaboralStrategy.
            aplica_indexacion_ipc=self.check_aplica_indexacion_ipc.isChecked(),
            # tipo_reajuste_anual (Sprint 93): NINGUNO para LIQUIDACION_CONTRATO_LABORAL
            # (no aplica), el indice elegido para SALARIOS_DEJADOS_DE_PERCIBIR -- ver
            # generar_eventos_salarios_dejados_de_percibir.
            tipo_reajuste_anual=tipo_reajuste_anual,
        )
        session.close()
        return obligacion_id

    def _guardar_tributario(self) -> int:
        categoria = self.combo_categoria.currentData()
        self._validar_concepto_no_vacio()

        qdate_origen = self.campo_fecha_origen.date()
        fecha_origen = date(qdate_origen.year(), qdate_origen.month(), qdate_origen.day())
        self._validar_fecha_no_posterior_a_corte(fecha_origen)

        valor = Decimal("0.00")
        base_sancion = None
        meses_extemporaneidad = None
        sancion_agravada = False
        ingresos_brutos = None
        devoluciones = None
        costos = None
        deducciones = None
        rentas_exentas = None

        # Sprint 111 (regresion del Sprint 24): a diferencia de Civil/Familia,
        # Sancionatorio, Honorarios y Comercial, este metodo no validaba
        # signo/rango de ningun campo numerico -- un valor/base_sancion con
        # el signo invertido (error de captura comun) se guardaba sin aviso
        # y solo se manifestaba como un resultado absurdo en el PDF final.
        if categoria == "IMPUESTO_A_CARGO":
            try:
                valor = Decimal(self.campo_valor.text())
            except InvalidOperation as error:
                raise ValueError(
                    "El valor del impuesto a cargo debe ser un numero valido."
                ) from error
            if valor <= Decimal("0"):
                raise ValueError("El valor del impuesto a cargo debe ser mayor que cero.")

        elif categoria == "SANCION_EXTEMPORANEIDAD":
            try:
                base_sancion = Decimal(self.campo_base_sancion.text())
            except InvalidOperation as error:
                raise ValueError("La base de la sancion debe ser un numero valido.") from error
            if base_sancion <= Decimal("0"):
                raise ValueError("La base de la sancion debe ser mayor que cero.")
            meses_extemporaneidad = self.campo_meses_extemporaneidad.value()

        elif categoria in ("SANCION_INEXACTITUD", "SANCION_ERROR_ARITMETICO"):
            try:
                base_sancion = Decimal(self.campo_base_sancion.text())
            except InvalidOperation as error:
                raise ValueError("La base de la sancion debe ser un numero valido.") from error
            if base_sancion <= Decimal("0"):
                raise ValueError("La base de la sancion debe ser mayor que cero.")
            if categoria == "SANCION_INEXACTITUD":
                sancion_agravada = self.check_sancion_agravada.isChecked()

        elif categoria == "RENTA_LIQUIDA":
            try:
                ingresos_brutos = Decimal(self.campo_ingresos_brutos.text())
                devoluciones = Decimal(self.campo_devoluciones.text())
                costos = Decimal(self.campo_costos.text())
                deducciones = Decimal(self.campo_deducciones.text())
                rentas_exentas = Decimal(self.campo_rentas_exentas.text())
            except InvalidOperation as error:
                raise ValueError(
                    "Los 5 campos de renta liquida gravable deben ser numeros validos."
                ) from error
            # Cada uno puede ser cero (ej. sin devoluciones ese periodo) pero
            # nunca negativo -- son magnitudes contables, no diferencias.
            for campo_valor, nombre_campo in (
                (ingresos_brutos, "Ingresos brutos"),
                (devoluciones, "Devoluciones, rebajas y descuentos"),
                (costos, "Costos"),
                (deducciones, "Deducciones"),
                (rentas_exentas, "Rentas exentas"),
            ):
                if campo_valor < Decimal("0"):
                    raise ValueError(f"{nombre_campo} no puede ser negativo.")

        # Suspension art. 634 par. 2 E.T. (Sprint 131, bloque G): con demanda
        # contenciosa (casilla marcada) la admision es obligatoria; notificacion y
        # ejecutoria son opcionales. Sin demanda se guardan nulas. RENTA_LIQUIDA
        # nunca las lleva (no es una deuda).
        fecha_admision_demanda = None
        fecha_notificacion_sentencia = None
        fecha_ejecutoria = None
        if categoria != "RENTA_LIQUIDA" and self.check_demanda_contenciosa.isChecked():
            fecha_admision_demanda = self._qdate_a_date(self.campo_fecha_admision_demanda.date())
            fecha_notificacion_sentencia = self.campo_fecha_notificacion_sentencia.fecha()
            fecha_ejecutoria = self.campo_fecha_ejecutoria.fecha()
            if (
                fecha_notificacion_sentencia is not None
                and fecha_notificacion_sentencia < fecha_admision_demanda
            ):
                raise ValueError(
                    "La fecha de notificacion de la sentencia no puede ser anterior a la "
                    "fecha de admision de la demanda."
                )
            if fecha_ejecutoria is not None and fecha_ejecutoria < (
                fecha_notificacion_sentencia or fecha_admision_demanda
            ):
                raise ValueError(
                    "La fecha de ejecutoria no puede ser anterior a la de notificacion de "
                    "la sentencia ni a la de admision de la demanda."
                )
            self._validar_fecha_no_posterior_a_corte(
                fecha_admision_demanda, "La fecha de admision de la demanda"
            )
            if fecha_notificacion_sentencia is not None:
                self._validar_fecha_no_posterior_a_corte(
                    fecha_notificacion_sentencia, "La fecha de notificacion de la sentencia"
                )
            if fecha_ejecutoria is not None:
                self._validar_fecha_no_posterior_a_corte(
                    fecha_ejecutoria, "La fecha de ejecutoria"
                )

        session = session_module.get_session()
        obligacion_id = guardar_o_actualizar(
            session,
            Obligacion,
            self._obligacion_id,
            expediente_id=self._expediente_id,
            tipo=TipoObligacion.PUNTUAL,
            concepto=self.campo_concepto.text().strip(),
            categoria=categoria,
            fecha_origen=fecha_origen,
            valor=valor,
            tasa_efectiva_anual=Decimal("0.00"),
            base_sancion_tributaria=base_sancion,
            meses_extemporaneidad=meses_extemporaneidad,
            sancion_agravada=sancion_agravada,
            ingresos_brutos=ingresos_brutos,
            devoluciones_rebajas_descuentos=devoluciones,
            costos=costos,
            deducciones=deducciones,
            rentas_exentas=rentas_exentas,
            tipo_accion_proceso=self.combo_tipo_accion_proceso.currentData(),
            # protegida_inflacion_uvr (Sprint 43): prohibicion de doble cobro -- ver
            # TributarioStrategy.liquidar().
            protegida_inflacion_uvr=self.check_protegida_inflacion_uvr.isChecked(),
            fecha_admision_demanda=fecha_admision_demanda,
            fecha_notificacion_sentencia=fecha_notificacion_sentencia,
            fecha_ejecutoria=fecha_ejecutoria,
        )
        session.close()
        return obligacion_id
