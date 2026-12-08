from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QLabel,
    QMainWindow,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

import database.session as session_module
from app.assets.logos import LEMA, MONOGRAMA
from app.core.settings import crear_settings
from app.views.configuraciones import ConfiguracionesView
from app.views.dashboard import DashboardView
from app.views.expediente_detalle import ExpedienteDetallePage
from app.views.expedientes import ExpedientesListView
from app.views.icons import icon, icono_aplicacion
from app.views.liquidaciones import ResultadoLiquidacionView
from database.models import Expediente

_CLAVE_GEOMETRIA = "ventana/geometria"
# Tamaño que main.py fijaba incondicionalmente con window.resize(1000, 700) antes del
# Sprint 37 -- ahora es solo el fallback para el primer arranque (sin QSettings previo).
ANCHO_POR_DEFECTO = 1000
ALTO_POR_DEFECTO = 700
ALTO_LOGO_SIDEBAR = 56


class MainWindow(QMainWindow):
    """Ventana principal: aloja las pantallas del flujo y la navegacion entre ellas."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("BASTIUM - Ecosistema de Liquidacion Forense")
        self.setWindowIcon(icono_aplicacion())

        self.stacked_widget = QStackedWidget()

        self.dashboard_page = DashboardView(
            on_expediente_abierto=self._abrir_detalle,
            on_ver_expedientes=self._ir_a_expedientes,
        )
        self.expedientes_page = ExpedientesListView(on_expediente_abierto=self._abrir_detalle)
        self.detalle_page = ExpedienteDetallePage(on_liquidado=self._mostrar_resultado)
        self.resultado_page = ResultadoLiquidacionView()
        self.configuraciones_page = ConfiguracionesView()

        self.stacked_widget.addWidget(self.dashboard_page)
        self.stacked_widget.addWidget(self.expedientes_page)
        self.stacked_widget.addWidget(self.detalle_page)
        self.stacked_widget.addWidget(self.resultado_page)
        self.stacked_widget.addWidget(self.configuraciones_page)

        self._pages = {
            "dashboard": self.dashboard_page,
            "expedientes": self.expedientes_page,
            "detalle": self.detalle_page,
            "resultado": self.resultado_page,
            "configuraciones": self.configuraciones_page,
        }

        self._history: list[str] = []
        self._current_page_name = "dashboard"
        self._radicado_actual: str | None = None

        self._crear_barra_navegacion()
        self._crear_atajos_teclado()
        self._restaurar_geometria()
        self.show_page("dashboard")

    def _crear_settings(self) -> QSettings:
        """QSettings con formato Ini explicito (no el nativo por plataforma, ej. el
        Registro de Windows): asi `QSettings.setPath()` puede redirigir por completo
        donde se lee/escribe en los tests (ver tests/conftest.py::_qsettings_aislado),
        cosa que no es posible con el Registro de Windows. Delega en
        `app.core.settings.crear_settings()` (Sprint 50), que extrae este mismo patron
        para que la persistencia del modo oscuro/claro (`app/core/apariencia.py`) lo
        reutilice en vez de duplicarlo."""
        return crear_settings()

    def _restaurar_geometria(self) -> None:
        """Restaura tamaño/posicion/estado maximizado de la sesion anterior (Sprint 37).
        Si no hay geometria guardada (primer arranque, o QSettings vacio en tests) o
        `restoreGeometry()` la rechaza (formato invalido/corrupto), cae al tamaño por
        defecto 1000x700 que antes fijaba main.py incondicionalmente."""
        settings = self._crear_settings()
        geometria = settings.value(_CLAVE_GEOMETRIA)
        restaurada = geometria is not None and self.restoreGeometry(geometria)
        if not restaurada:
            self.resize(ANCHO_POR_DEFECTO, ALTO_POR_DEFECTO)

    def closeEvent(self, event) -> None:
        settings = self._crear_settings()
        settings.setValue(_CLAVE_GEOMETRIA, self.saveGeometry())
        super().closeEvent(event)

    def _crear_atajos_teclado(self) -> None:
        # Contexto por defecto de QShortcut (Qt.ShortcutContext.WindowShortcut): solo se
        # dispara si `self` (MainWindow) es la ventana activa. Cuando un dialogo modal
        # (ej. ExpedienteFormDialog) esta abierto, ese dialogo es la ventana activa y
        # MainWindow no lo es -- por eso Backspace no interfiere con la edicion de texto
        # dentro de los formularios (que viven en dialogos separados, no en las 4
        # pantallas alojadas directamente por MainWindow).
        self.atajo_volver_alt_izquierda = QShortcut(QKeySequence("Alt+Left"), self)
        self.atajo_volver_alt_izquierda.activated.connect(self._volver)

        self.atajo_volver_backspace = QShortcut(QKeySequence(Qt.Key.Key_Backspace), self)
        self.atajo_volver_backspace.activated.connect(self._volver)

        self.atajo_inicio = QShortcut(QKeySequence("Ctrl+Home"), self)
        self.atajo_inicio.activated.connect(self._ir_inicio)

    def _crear_barra_navegacion(self) -> None:
        """Sidebar de navegacion (Sprint 50): reemplaza el QToolBar superior del
        Sprint 32 (y su variante QAction del Sprint 49, ver `showEvent()` abajo)
        por un panel lateral dentro de un QSplitter horizontal junto al
        QStackedWidget de paginas -- mismos 3 botones + breadcrumb, mismos nombres
        de atributo (`boton_volver`, `boton_inicio`, `boton_configuraciones`,
        `etiqueta_breadcrumb`) para no romper los tests existentes de
        tests/views/test_main_window.py. `_actualizar_botones_navegacion()`/
        `_actualizar_breadcrumb()`/`_actualizar_estado_activo_navegacion()` no
        cambian: son independientes de si estos widgets viven en un QToolBar o
        en un sidebar.
        """
        self.boton_inicio = QPushButton(" Inicio")
        self.boton_inicio.setIcon(icon("home"))
        self.boton_inicio.setProperty("class", "secondary")
        self.boton_inicio.clicked.connect(self._ir_inicio)

        self.boton_volver = QPushButton(" Volver")
        self.boton_volver.setIcon(icon("back"))
        self.boton_volver.setProperty("class", "secondary")
        self.boton_volver.clicked.connect(self._volver)

        self.boton_configuraciones = QPushButton(" Configuraciones")
        self.boton_configuraciones.setIcon(icon("settings"))
        self.boton_configuraciones.setProperty("class", "secondary")
        self.boton_configuraciones.clicked.connect(self._ir_a_configuraciones)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar_navegacion")
        layout_sidebar = QVBoxLayout(sidebar)
        # Sprint 122: monograma oficial "B." arriba del panel lateral (guia de
        # identidad, docs/identidad/GUIA_DE_IDENTIDAD.md). Lleva su propio
        # fondo blanco para verse igual en modo claro y oscuro.
        self.logo_sidebar = QLabel()
        self.logo_sidebar.setObjectName("logo_sidebar")
        self.logo_sidebar.setPixmap(
            QPixmap(str(MONOGRAMA)).scaledToHeight(
                ALTO_LOGO_SIDEBAR, Qt.TransformationMode.SmoothTransformation
            )
        )
        self.logo_sidebar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_sidebar.setToolTip(f"BASTIUM · {LEMA}")
        layout_sidebar.addWidget(self.logo_sidebar)
        layout_sidebar.addWidget(self.boton_inicio)
        layout_sidebar.addWidget(self.boton_volver)
        layout_sidebar.addWidget(self.boton_configuraciones)
        layout_sidebar.addStretch()

        self.etiqueta_breadcrumb = QLabel()
        self.etiqueta_breadcrumb.setObjectName("etiqueta_breadcrumb")

        contenedor_contenido = QWidget()
        layout_contenido = QVBoxLayout(contenedor_contenido)
        layout_contenido.setContentsMargins(0, 0, 0, 0)
        layout_contenido.addWidget(self.etiqueta_breadcrumb)
        layout_contenido.addWidget(self.stacked_widget)

        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.addWidget(sidebar)
        self._splitter.addWidget(contenedor_contenido)
        # El sidebar mantiene un ancho fijo compacto; el contenido se lleva todo
        # el espacio que sobra al redimensionar la ventana.
        self._splitter.setStretchFactor(0, 0)
        self._splitter.setStretchFactor(1, 1)
        self._splitter.setSizes([180, ANCHO_POR_DEFECTO - 180])
        self.setCentralWidget(self._splitter)

        self._actualizar_botones_navegacion()
        self.configuraciones_page.seccion_cambiada.connect(
            lambda _seccion: self._actualizar_breadcrumb()
        )

    def show_page(self, name: str, add_to_history: bool = True) -> None:
        if add_to_history and self._current_page_name != name:
            self._history.append(self._current_page_name)
        if name == "expedientes":
            self._radicado_actual = None
        self.stacked_widget.setCurrentWidget(self._pages[name])
        self._current_page_name = name
        self._actualizar_botones_navegacion()
        self._actualizar_breadcrumb()
        self._actualizar_estado_activo_navegacion()

    def _actualizar_botones_navegacion(self) -> None:
        self.boton_volver.setVisible(bool(self._history))
        self.boton_inicio.setVisible(self._current_page_name != "dashboard")

    def _actualizar_breadcrumb(self) -> None:
        self.etiqueta_breadcrumb.setText(self._texto_breadcrumb())

    def _texto_breadcrumb(self) -> str:
        if self._current_page_name == "configuraciones":
            return f"Configuraciones › {self.configuraciones_page.etiqueta_seccion_actual()}"
        if self._current_page_name == "detalle":
            if self._radicado_actual:
                return f"Expedientes › Radicado {self._radicado_actual}"
            return "Expedientes › Detalle"
        if self._current_page_name == "resultado":
            if self._radicado_actual:
                return f"Expedientes › Radicado {self._radicado_actual} › Liquidación"
            return "Expedientes › Liquidación"
        return "Expedientes"

    def _actualizar_estado_activo_navegacion(self) -> None:
        # boton_configuraciones es el unico boton de la barra que representa una pantalla
        # fija a la que el usuario puede "estar": Volver es una accion sin pantalla propia
        # (depende del historial) e Inicio se oculta justo cuando el usuario ya esta en
        # "expedientes" (nunca tendria sentido marcarlo "activo"). Se reutiliza la
        # convencion class="primary" del Sprint 31 (app/assets/temas/theme.qss) para el estado
        # activo; fuera de "configuraciones" vuelve a "secondary" (su estilo neutral de
        # reposo, ver Sprint 36). A diferencia del Sprint 31 (que fijaba la propiedad
        # una sola vez en __init__, antes del primer show), aca el cambio ocurre en
        # tiempo de ejecucion despues de que la ventana ya se mostro, asi que hace falta
        # unpolish()/polish() manual para que Qt vuelva a evaluar el selector QSS.
        self.boton_configuraciones.setProperty(
            "class", "primary" if self._current_page_name == "configuraciones" else "secondary"
        )
        self.boton_configuraciones.style().unpolish(self.boton_configuraciones)
        self.boton_configuraciones.style().polish(self.boton_configuraciones)

    def showEvent(self, event) -> None:
        # Historicamente (Sprint 32-49, mientras la navegacion vivia en un
        # QToolBar): QToolBar reseteaba a True la visibilidad de los widgets
        # agregados via addWidget() la primera vez que el toolbar mismo se hacia
        # visible, pisando cualquier setVisible(False) aplicado con la ventana
        # todavia no mostrada. El sidebar del Sprint 50 (QWidget/QSplitter, sin
        # QToolBar) no deberia sufrir ese reset por construccion, pero se deja
        # este resync defensivo -- es barato y los tests que cubren el bug
        # original (test_botones_navegacion_ocultos_en_pagina_inicial) siguen en
        # verde con el.
        super().showEvent(event)
        self._actualizar_botones_navegacion()

    def _volver(self) -> None:
        if not self._history:
            return
        pagina_anterior = self._history.pop()
        # Sprint 55 (hallazgo 1): igual que _ir_inicio(), si la pagina de destino
        # es el dashboard hay que refrescarlo antes de mostrarlo -- si no, un
        # cambio de tema hecho en otra pantalla deja la grafica con los colores
        # del modo viejo al volver con "Volver" (a diferencia de "Inicio", que
        # siempre refresca). No se generaliza a un refrescar() incondicional
        # para cualquier pagina destino: ni expedientes_page ni configuraciones_page
        # se refrescan aqui a proposito -- su refrescar() ya se dispara desde
        # los metodos que llevan a esas pantallas por primera vez
        # (_ir_a_expedientes, _ir_a_configuraciones), y volver a llamarlo en cada
        # "Volver" seria trabajo repetido sin beneficio (esas pantallas no
        # dependen del tema como el dashboard).
        if pagina_anterior == "dashboard":
            self.dashboard_page.refrescar()
        self.show_page(pagina_anterior, add_to_history=False)

    def _ir_inicio(self) -> None:
        self._history.clear()
        self.dashboard_page.refrescar()
        self.show_page("dashboard", add_to_history=False)

    def _ir_a_expedientes(self) -> None:
        self.expedientes_page.refrescar()
        self.show_page("expedientes")

    def _obtener_radicado(self, expediente_id: int) -> str:
        session = session_module.get_session()
        expediente = session.get(Expediente, expediente_id)
        radicado = expediente.radicado
        session.close()
        return radicado

    def _abrir_detalle(self, expediente_id: int) -> None:
        self._radicado_actual = self._obtener_radicado(expediente_id)
        self.detalle_page.cargar_expediente(expediente_id)
        self.show_page("detalle")

    def _mostrar_resultado(self, resultado, expediente_id: int) -> None:
        self.resultado_page.mostrar(
            resultado,
            expediente_id,
            fecha_corte=self.detalle_page.fecha_corte_ultimo_resultado,
        )
        self.show_page("resultado")

    def _ir_a_configuraciones(self) -> None:
        self.configuraciones_page.mostrar_parametros()
        self.show_page("configuraciones")
