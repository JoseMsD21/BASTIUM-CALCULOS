from datetime import date, timedelta

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import database.session as session_module
from app.core import apariencia, theme_colors, theme_colors_dark
from app.core.constants import AREAS_DERECHO
from app.core.exceptions import ParametroNoDisponibleError
from app.engine.audit.service import historial_de_expedientes
from app.engine.labor.prescripcion_laboral import (
    ACCIONES_LABORALES_POR_VALOR,
    calcular_prescripcion_con_fechas_registradas,
)
from app.engine.tax.prescripcion_tributaria import (
    VALOR_COBRO_COACTIVO,
    calcular_prescripcion_tributaria,
)
from app.engine.temporal.prescripcion import (
    CLAVE_POR_TIPO_ACCION,
    PLAZOS_CADUCIDAD_MESES_CONOCIDOS,
    TipoAccion,
    calcular_caducidad,
    calcular_prescripcion,
)
from app.services.parametro_service import cache_de_liquidacion, precargar_parametro
from app.views.celdas import etiqueta_area
from app.views.estado_vacio import EstadoVacio
from app.views.fecha_widgets import formatear_fecha
from database.models import AuditLog, Expediente

DIAS_ALERTA_VENCIMIENTO = 90
MAX_LIQUIDACIONES_RECIENTES = 10

_VALORES_TIPO_ACCION = {tipo.value for tipo in TipoAccion}


def _ajustar_tabla_compacta(tabla: QTableWidget, *, repartir_ancho: bool = True) -> None:
    """Sprint 125: sin columna de numeracion de filas. Con `repartir_ancho`, las
    columnas se reparten el ancho disponible por igual (las fechas y los nombres
    no salen cortados con "..." y una tabla vacia no deja una sola columna
    gigante); sin el, cada columna mide lo justo para su contenido."""
    tabla.verticalHeader().setVisible(False)
    modo = (
        QHeaderView.ResizeMode.Stretch
        if repartir_ancho
        else QHeaderView.ResizeMode.ResizeToContents
    )
    tabla.horizontalHeader().setSectionResizeMode(modo)
    tabla.horizontalHeader().setStretchLastSection(not repartir_ancho)


def _fecha_limite_obligacion(obligacion, hoy: date | None = None) -> date | None:
    """Resuelve la fecha limite de prescripcion/caducidad de `obligacion` segun
    su tipo_accion_proceso (Sprint 61). Si es None, se asume TipoAccion.EJECUTIVA
    -- mismo comportamiento que antes de este sprint (unico caso conectado).
    Retorna None si el tipo no es reconocido o el parametro no esta configurado
    (mismo criterio que el ParametroNoDisponibleError que ya se ignoraba)."""
    tipo = obligacion.tipo_accion_proceso
    try:
        if tipo is None:
            return calcular_prescripcion(obligacion.fecha_origen, TipoAccion.EJECUTIVA)
        if tipo in _VALORES_TIPO_ACCION:
            return calcular_prescripcion(obligacion.fecha_origen, TipoAccion(tipo))
        if tipo in ACCIONES_LABORALES_POR_VALOR:
            return calcular_prescripcion_con_fechas_registradas(
                obligacion.fecha_origen,
                hoy or date.today(),
                ACCIONES_LABORALES_POR_VALOR[tipo],
                fecha_radicacion_demanda=obligacion.fecha_radicacion_demanda,
                fecha_reclamo_escrito=obligacion.fecha_reclamo_escrito,
                fecha_reconocimiento=obligacion.fecha_reconocimiento,
                dias_suspension=obligacion.dias_suspension_prescripcion or 0,
            )[0].fecha_vencimiento
        if tipo == VALOR_COBRO_COACTIVO:
            return calcular_prescripcion_tributaria(obligacion.fecha_origen).fecha_vencimiento
        if tipo in PLAZOS_CADUCIDAD_MESES_CONOCIDOS:
            return calcular_caducidad(obligacion.fecha_origen, tipo)
        return None
    except ParametroNoDisponibleError:
        return None


class DashboardView(QWidget):
    """Pantalla de inicio (Sprint 33): resumen agregado de todos los expedientes,
    en vez de abrir directo al listado plano de expedientes
    (`app/views/expedientes.py`, que sigue existiendo como pantalla "expedientes",
    alcanzable desde aquí con el botón "Ver todos los expedientes").

    Carga sus datos de forma síncrona -- sin `TareaEnHilo`/`QThreadPool` (Sprint
    26) -- porque son consultas SQL livianas más aritmética de fechas sobre, como
    mucho, unas pocas centenas de expedientes/obligaciones: no es la clase de
    operación pesada (`liquidar()`, exportar PDF/Word) que el Sprint 26 sacó del
    hilo de UI. Ver la sección Architecture del plan de este sprint para el
    detalle completo de esta decisión.
    """

    def __init__(self, on_expediente_abierto=None, on_ver_expedientes=None):
        super().__init__()
        self._on_expediente_abierto = on_expediente_abierto
        self._on_ver_expedientes = on_ver_expedientes

        self.boton_ver_expedientes = QPushButton("Ver todos los expedientes")
        self.boton_ver_expedientes.setProperty("class", "primary")
        self.boton_ver_expedientes.clicked.connect(self._emitir_ver_expedientes)

        self.etiqueta_total_expedientes = QLabel()

        self.tabla_por_area = QTableWidget(len(AREAS_DERECHO), 2)
        self.tabla_por_area.setHorizontalHeaderLabels(["Área", "Expedientes"])
        # Sprint 55 (hallazgo 3): sin esto, doble clic entraba en modo edicion
        # sin persistir el cambio en ningun lado -- solo confunde. Mismo patron
        # que configuracion.py y expediente_detalle.py.
        self.tabla_por_area.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        # Sprint 125: tabla compacta -- muestra sus 6 filas sin desplazamiento y no
        # se estira a lo ancho; el espacio libre es para la grafica.
        _ajustar_tabla_compacta(self.tabla_por_area, repartir_ancho=False)
        self.tabla_por_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tabla_por_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        # Grafica de expedientes por area (Sprint 50, Tarea 3): complementa la tabla
        # tabular de arriba, no la reemplaza -- matplotlib estaba en requirements.txt
        # sin uso real en el codigo (Sprint 27) hasta este sprint. Se usa el backend
        # oficial de matplotlib para Qt6/PySide6 (backend_qtagg, no el backend_qt5agg
        # mas viejo). Los colores se resuelven en _refrescar_grafica_por_area() segun
        # el modo de tema persistido (claro/oscuro, Sprint 50), no fijos aqui.
        self.figura_por_area = Figure(figsize=(4, 2.5))
        self.canvas_por_area = FigureCanvasQTAgg(self.figura_por_area)
        self._ejes_por_area = self.figura_por_area.add_subplot(111)
        # Sprint 55 (hallazgo 2): tight_layout() solo se aplicaba una vez, al
        # poblar la grafica con datos nuevos (_refrescar_grafica_por_area) -- sin
        # un manejador de resize, las etiquetas del eje X quedaban apretadas o
        # superpuestas al redimensionar la ventana, porque el ancho disponible
        # para acomodarlas cambio pero nadie volvia a llamar tight_layout(). Se
        # usa el hook nativo de matplotlib (mpl_connect("resize_event", ...)) en
        # vez de un QEvent.Type.Resize interceptado con installEventFilter: Qt
        # despacha los event filters ANTES de que el evento llegue al
        # resizeEvent() propio del widget observado, y es justo ese
        # resizeEvent() nativo de FigureCanvasQTAgg quien llama
        # figure.set_size_inches() con el tamano NUEVO -- un eventFilter corre
        # entonces con el tamano de figura todavia VIEJO y tight_layout()
        # calcularia margenes para una geometria que ya no aplica (mas notorio
        # en saltos grandes, ej. maximizar la ventana). matplotlib emite su
        # propio "resize_event" DESPUES de sincronizar el tamano de la figura,
        # asi que engancharse ahi con mpl_connect da el tamano correcto. No hay
        # riesgo de bucle: tight_layout() solo reacomoda los margenes de la
        # figura ya redimensionada (no cambia el tamano del widget QWidget), y
        # draw_idle() solo agenda un repintado, no dispara un nuevo resize.
        self.canvas_por_area.mpl_connect(
            "resize_event",
            lambda _event: (self.figura_por_area.tight_layout(), self.canvas_por_area.draw_idle()),
        )

        layout_resumen_contenido = QHBoxLayout()
        layout_resumen_contenido.addWidget(self.tabla_por_area, 0, Qt.AlignmentFlag.AlignTop)
        layout_resumen_contenido.addWidget(self.canvas_por_area, 1)

        grupo_resumen = QGroupBox("Expedientes por área")
        layout_resumen = QVBoxLayout()
        layout_resumen.addWidget(self.etiqueta_total_expedientes)
        layout_resumen.addLayout(layout_resumen_contenido)
        grupo_resumen.setLayout(layout_resumen)

        self.tabla_alertas = QTableWidget(0, 4)
        self.tabla_alertas.setHorizontalHeaderLabels(
            ["Radicado", "Concepto", "Fecha límite", "Estado"]
        )
        self.tabla_alertas.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla_alertas.cellDoubleClicked.connect(self._abrir_expediente_de_alerta)
        _ajustar_tabla_compacta(self.tabla_alertas)
        self._expediente_ids_por_fila_alerta: list[int] = []

        # Sprint 128: sin plazos por vencer, la mascota y un mensaje en vez de
        # una tabla en blanco.
        self.estado_vacio_alertas = EstadoVacio(
            f"No hay plazos de prescripción o caducidad por vencer en los próximos "
            f"{DIAS_ALERTA_VENCIMIENTO} días."
        )
        grupo_alertas = QGroupBox("Plazos próximos a vencer")
        layout_alertas = QVBoxLayout()
        layout_alertas.addWidget(self.tabla_alertas)
        layout_alertas.addWidget(self.estado_vacio_alertas)
        grupo_alertas.setLayout(layout_alertas)

        self.tabla_actividad = QTableWidget(0, 3)
        self.tabla_actividad.setHorizontalHeaderLabels(["Fecha", "Radicado", "Área"])
        self.tabla_actividad.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        _ajustar_tabla_compacta(self.tabla_actividad)

        self.estado_vacio_actividad = EstadoVacio(
            "Todavía no se ha liquidado ningún expediente. Las liquidaciones que hagas "
            "aparecerán aquí."
        )
        grupo_actividad = QGroupBox("Actividad reciente")
        layout_actividad = QVBoxLayout()
        layout_actividad.addWidget(self.tabla_actividad)
        layout_actividad.addWidget(self.estado_vacio_actividad)
        grupo_actividad.setLayout(layout_actividad)

        layout_cta = QHBoxLayout()
        layout_cta.addStretch()
        layout_cta.addWidget(self.boton_ver_expedientes)

        layout_principal = QVBoxLayout()
        layout_principal.addLayout(layout_cta)
        layout_principal.addWidget(grupo_resumen)
        layout_principal.addWidget(grupo_alertas)
        layout_principal.addWidget(grupo_actividad)
        self.setLayout(layout_principal)

        self.refrescar()

    @staticmethod
    def _mostrar_estado_vacio(tabla: QTableWidget, estado_vacio: EstadoVacio) -> None:
        """Sprint 128: tabla si tiene filas; si no, la mascota con su mensaje."""
        hay_filas = tabla.rowCount() > 0
        tabla.setVisible(hay_filas)
        estado_vacio.setVisible(not hay_filas)

    def _emitir_ver_expedientes(self) -> None:
        if self._on_ver_expedientes:
            self._on_ver_expedientes()

    def _abrir_expediente_de_alerta(self, fila: int, _columna: int) -> None:
        if self._on_expediente_abierto:
            self._on_expediente_abierto(self._expediente_ids_por_fila_alerta[fila])

    def refrescar(self, hoy: date | None = None) -> None:
        hoy = hoy or date.today()
        session = session_module.get_session()
        expedientes = session.query(Expediente).all()

        self._refrescar_conteo_por_area(expedientes)
        self._refrescar_grafica_por_area(expedientes)
        self._refrescar_alertas_vencimiento(expedientes, hoy)
        self._refrescar_actividad_reciente(session, expedientes)
        self._mostrar_estado_vacio(self.tabla_alertas, self.estado_vacio_alertas)
        self._mostrar_estado_vacio(self.tabla_actividad, self.estado_vacio_actividad)

        session.close()

    def _refrescar_conteo_por_area(self, expedientes: list[Expediente]) -> None:
        self.etiqueta_total_expedientes.setText(f"Total de expedientes: {len(expedientes)}")

        conteo_por_area = dict.fromkeys((codigo for codigo, _et, _hab in AREAS_DERECHO), 0)
        for expediente in expedientes:
            conteo_por_area[expediente.area_derecho.value] += 1

        for fila, (codigo, etiqueta, _habilitada) in enumerate(AREAS_DERECHO):
            self.tabla_por_area.setItem(fila, 0, QTableWidgetItem(etiqueta))
            self.tabla_por_area.setItem(fila, 1, QTableWidgetItem(str(conteo_por_area[codigo])))
        self._fijar_tamano_tabla_por_area()

    def _fijar_tamano_tabla_por_area(self) -> None:
        """Fija el alto y ancho de la tabla por area a su contenido exacto (6
        filas + encabezado), para que no muestre barra de desplazamiento ni
        espacio vacio a la derecha."""
        tabla = self.tabla_por_area
        tabla.resizeColumnsToContents()
        marco = 2 * tabla.frameWidth()
        alto = tabla.horizontalHeader().height() + marco
        alto += sum(tabla.rowHeight(fila) for fila in range(tabla.rowCount()))
        ancho = marco + sum(tabla.columnWidth(col) for col in range(tabla.columnCount()))
        tabla.setFixedHeight(alto)
        tabla.setFixedWidth(max(ancho, 240))

    def _refrescar_grafica_por_area(self, expedientes: list[Expediente]) -> None:
        """Puebla `figura_por_area` con un grafico de barras de expedientes por
        area (Sprint 50) -- mismos datos que `_refrescar_conteo_por_area`, sin
        volver a consultar la sesion. Los colores se resuelven segun el modo de
        tema persistido (`apariencia.cargar_modo_tema()`) para que la grafica
        combine con el tema claro u oscuro activo."""
        modo = apariencia.cargar_modo_tema()
        colores = theme_colors_dark if modo == apariencia.MODO_OSCURO else theme_colors

        conteo_por_area = dict.fromkeys((codigo for codigo, _et, _hab in AREAS_DERECHO), 0)
        for expediente in expedientes:
            conteo_por_area[expediente.area_derecho.value] += 1

        etiquetas = [etiqueta for _codigo, etiqueta, _habilitada in AREAS_DERECHO]
        conteos = [conteo_por_area[codigo] for codigo, _et, _hab in AREAS_DERECHO]

        # Sprint 125: barras HORIZONTALES. Con barras verticales los nombres
        # largos ("Honorarios / Litigio", "Sancionatorio") se montaban en el eje X;
        # en el eje Y cada nombre tiene su propia linea. El eje de conteo solo
        # muestra enteros y cada barra lleva su valor escrito al final.
        ejes = self._ejes_por_area
        ejes.clear()
        barras = ejes.barh(etiquetas, conteos, color=colores.PRIMARIO, height=0.6)
        ejes.invert_yaxis()  # la primera area (Civil / Familia) arriba, como en la tabla
        ejes.bar_label(barras, padding=3, color=colores.TEXTO_PRIMARIO, fontsize=8)
        ejes.xaxis.set_major_locator(MaxNLocator(integer=True))
        ejes.set_xlim(0, max(max(conteos, default=0), 1) * 1.15)
        ejes.set_facecolor(colores.SUPERFICIE)
        self.figura_por_area.set_facecolor(colores.FONDO)
        ejes.tick_params(colors=colores.TEXTO_PRIMARIO, labelsize=8)
        ejes.grid(axis="x", color=colores.SECUNDARIO_BORDE, linewidth=0.5)
        ejes.set_axisbelow(True)
        for nombre, spine in ejes.spines.items():
            spine.set_color(colores.SECUNDARIO_BORDE)
            spine.set_visible(nombre in ("left", "bottom"))
        self.figura_por_area.tight_layout()
        self.canvas_por_area.draw_idle()

    def _refrescar_alertas_vencimiento(self, expedientes: list[Expediente], hoy: date) -> None:
        """Alerta si la prescripcion/caducidad aplicable (segun
        `obligacion.tipo_accion_proceso`, o `TipoAccion.EJECUTIVA` por defecto si
        es None -- Sprint 61 generaliza lo que antes solo cubria EJECUTIVA) de
        alguna obligación no pagada cae dentro de los próximos
        `DIAS_ALERTA_VENCIMIENTO` días, o ya venció.

        Sprint 53: envuelve el bucle en `cache_de_liquidacion()` y precarga las
        claves de parametro que realmente se van a necesitar con
        `precargar_parametro` (ambos en `app/services/parametro_service.py`)
        antes de iterar. La cache sola (mismo patrón que ya usan las
        `AreaStrategy` en `app/services/area_strategy/`) solo evita reabrir
        sesión cuando dos obligaciones comparten la misma `fecha_origen` exacta
        -- en datos reales cada obligación suele tener una fecha distinta, así
        que sin la precarga cada fecha distinta seguiría abriendo su propia
        sesión SQLAlchemy (`_resolver_fila`). `precargar_parametro` trae todas
        las filas de la clave en una sola consulta y deja que `get_parametro`
        resuelva cualquier fecha en memoria contra ellas."""
        limite = hoy + timedelta(days=DIAS_ALERTA_VENCIMIENTO)
        alertas = []
        with cache_de_liquidacion():
            claves_necesarias = {CLAVE_POR_TIPO_ACCION[TipoAccion.EJECUTIVA]}
            for expediente in expedientes:
                for obligacion in expediente.obligaciones:
                    tipo = obligacion.tipo_accion_proceso
                    if tipo in _VALORES_TIPO_ACCION:
                        claves_necesarias.add(CLAVE_POR_TIPO_ACCION[TipoAccion(tipo)])
                    elif tipo in PLAZOS_CADUCIDAD_MESES_CONOCIDOS:
                        claves_necesarias.add(f"CADUCIDAD_{tipo}_MESES")
            for clave in claves_necesarias:
                precargar_parametro(clave)

            for expediente in expedientes:
                for obligacion in expediente.obligaciones:
                    if obligacion.pagada:
                        continue
                    # Sin PRESCRIPCION_EJECUTIVA_MESES (u otra clave aplicable)
                    # configurada en Parametros no se puede calcular la fecha
                    # limite de esta obligacion -- se omite de las alertas en vez
                    # de tumbar todo el dashboard (ParametroNoDisponibleError ya
                    # se captura dentro de _fecha_limite_obligacion).
                    fecha_limite = _fecha_limite_obligacion(obligacion, hoy)
                    if fecha_limite is None or fecha_limite > limite:
                        continue
                    dias_restantes = (fecha_limite - hoy).days
                    if dias_restantes < 0:
                        estado = "Vencido"
                    else:
                        estado = f"Vence en {dias_restantes} días"
                    alertas.append((expediente, obligacion, fecha_limite, estado))

        alertas.sort(key=lambda item: item[2])

        self.tabla_alertas.setRowCount(len(alertas))
        self._expediente_ids_por_fila_alerta = []
        for fila, (expediente, obligacion, fecha_limite, estado) in enumerate(alertas):
            self.tabla_alertas.setItem(fila, 0, QTableWidgetItem(expediente.radicado))
            self.tabla_alertas.setItem(fila, 1, QTableWidgetItem(obligacion.concepto))
            self.tabla_alertas.setItem(fila, 2, QTableWidgetItem(formatear_fecha(fecha_limite)))
            self.tabla_alertas.setItem(fila, 3, QTableWidgetItem(estado))
            self._expediente_ids_por_fila_alerta.append(expediente.id)

    def _refrescar_actividad_reciente(self, session, expedientes: list[Expediente]) -> None:
        """Últimas liquidaciones ejecutadas en cualquier expediente, más recientes
        primero -- usa `historial_de_expedientes` (Sprint 53,
        `app/engine/audit/service.py`) para traer los `AuditLog` de todos los
        expedientes en una sola consulta (`expediente_id.in_(...)`) en vez de un
        round-trip a SQLite por expediente (antes de este sprint: una llamada a
        `historial_de_expediente` por expediente)."""
        expediente_ids = [expediente.id for expediente in expedientes]
        registros: list[AuditLog] = historial_de_expedientes(session, expediente_ids)
        registros.sort(key=lambda log: log.fecha_ejecucion, reverse=True)
        registros = registros[:MAX_LIQUIDACIONES_RECIENTES]

        self.tabla_actividad.setRowCount(len(registros))
        for fila, registro in enumerate(registros):
            self.tabla_actividad.setItem(
                fila,
                0,
                QTableWidgetItem(registro.fecha_ejecucion.strftime("%d/%m/%Y %H:%M")),
            )
            self.tabla_actividad.setItem(fila, 1, QTableWidgetItem(registro.expediente.radicado))
            self.tabla_actividad.setItem(
                fila,
                2,
                QTableWidgetItem(etiqueta_area(registro.area_derecho)),
            )
