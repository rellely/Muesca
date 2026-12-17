"""
Página de widgets: cuadrícula de mosaicos (4 por fila) con los widgets
activados en Configuración > Widgets. Al pulsar uno se abre su vista de
detalle, con botones para volver y para fijarlo al escritorio.

La altura que necesita la tarjeta depende de cuántas filas hay
(alto_tarjeta); avisa con `alto_cambiado` cuando cambia.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QStackedLayout, QVBoxLayout, QWidget

import config
from services import ajustes
from widgets import escritorio, fuentes
from widgets.boton_icono import BotonIcono
from widgets.boton_texto import BotonTexto
from widgets.catalogo import CATALOGO, Entrada
from widgets.texto import TextoRecortado


COLUMNAS = 4
ALTO_FILA = 104        # alto de cada fila de mosaicos
HUECO_FILAS = 10
FUERA_DE_CONTENIDO = 12 + 28 + 12 + 16   # márgenes y cabecera de la tarjeta


class PaginaWidgets(QWidget):
    alto_cambiado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pila = QStackedLayout(self)

        rejilla_w = QWidget()
        self._rejilla = QGridLayout(rejilla_w)
        self._rejilla.setContentsMargins(0, 0, 0, 0)
        self._rejilla.setSpacing(HUECO_FILAS)
        self._rejilla.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._minis: dict[str, QWidget] = {}
        for entrada in CATALOGO:
            mini = entrada.mini()
            mini.setFixedHeight(ALTO_FILA)
            mini.abrir.connect(lambda e=entrada: self.abrir(e))
            self._minis[entrada.clave] = mini
        self._vacio = QLabel("No hay widgets activados.\nActívalos en Configuración › Widgets.")
        self._vacio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._vacio.setFixedHeight(ALTO_FILA)
        self._vacio.setFont(fuentes.fuente(13, QFont.Weight.Medium))
        self._vacio.setStyleSheet("color: rgba(255,255,255,150); background: transparent;")
        self._pila.addWidget(rejilla_w)
        ajustes.servicio().cambiado.connect(self._al_cambiar_ajuste)
        self._colocar()

        # Vista de detalle (se rellena al abrir)
        self._detalle_w = QWidget()
        lay = QVBoxLayout(self._detalle_w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        cab = QHBoxLayout()
        cab.setSpacing(6)
        atras = BotonIcono("atras", 28, 12)
        atras.clicked.connect(self.volver)
        self._titulo = TextoRecortado(fuentes.fuente(15, QFont.Weight.DemiBold), config.TEXTO)
        self._fijar = BotonTexto("Fijar al escritorio", "fijar", alto=28)
        self._fijar.clicked.connect(self._alternar_fijado)
        cab.addWidget(atras)
        cab.addWidget(self._titulo, 1)
        cab.addWidget(self._fijar)
        lay.addLayout(cab)
        self._hueco = QVBoxLayout()
        self._hueco.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(self._hueco, 1)
        self._pila.addWidget(self._detalle_w)
        self._entrada: Entrada | None = None
        self._detalle: QWidget | None = None
        escritorio.gestor().cambiado.connect(self._refrescar_fijar)

    # ------------------------------------------------------------ cuadrícula
    def _visibles(self) -> list[str]:
        return [e.clave for e in CATALOGO if ajustes.servicio().widget_visible(e.clave)]

    def _colocar(self) -> None:
        """Rehacer la cuadrícula con los widgets activados, en el orden del catálogo."""
        while self._rejilla.count():
            self._rejilla.takeAt(0)
        visibles = self._visibles()
        for clave, mini in self._minis.items():
            mini.setVisible(clave in visibles)
        self._vacio.setVisible(not visibles)
        if not visibles:
            self._rejilla.addWidget(self._vacio, 0, 0, 1, COLUMNAS)
        for i, clave in enumerate(visibles):
            self._rejilla.addWidget(self._minis[clave], i // COLUMNAS, i % COLUMNAS)
        for c in range(COLUMNAS):
            self._rejilla.setColumnStretch(c, 1)

    def _al_cambiar_ajuste(self, clave: str) -> None:
        if clave == "widgets_ocultos":
            if self._entrada is not None and not ajustes.servicio().widget_visible(self._entrada.clave):
                self.volver()  # se ha desactivado el que estaba abierto
            self._colocar()
            self.alto_cambiado.emit()

    def alto_tarjeta(self) -> int:
        """Altura de tarjeta necesaria: la del detalle si hay uno abierto; si no, según las filas."""
        if self._pila.currentIndex() == 1:
            return config.ALTO_WIDGETS
        filas = max(1, -(-len(self._visibles()) // COLUMNAS))
        return FUERA_DE_CONTENIDO + filas * ALTO_FILA + (filas - 1) * HUECO_FILAS

    def abrir(self, entrada: Entrada) -> None:
        if self._detalle is not None:
            # Quitarlo ya del diseño (deleteLater solo lo borra más tarde)
            self._hueco.removeWidget(self._detalle)
            self._detalle.hide()
            self._detalle.setParent(None)
            self._detalle.deleteLater()
        self._entrada = entrada
        self._detalle = entrada.detalle()
        self._hueco.addWidget(self._detalle)
        self._titulo.set_texto(entrada.nombre)
        self._refrescar_fijar()
        self._pila.setCurrentIndex(1)
        self.alto_cambiado.emit()

    def volver(self) -> None:
        if self._pila.currentIndex() != 0:
            self._pila.setCurrentIndex(0)
            self.alto_cambiado.emit()

    def _alternar_fijado(self) -> None:
        if self._entrada is not None:
            escritorio.gestor().alternar(self._entrada.clave)

    def _refrescar_fijar(self) -> None:
        if self._entrada is None:
            return
        fijado = escritorio.gestor().fijado(self._entrada.clave)
        self._fijar.setText("Quitar del escritorio" if fijado else "Fijar al escritorio")
        self._fijar.set_glifo("desfijar" if fijado else "fijar")
        self._fijar.updateGeometry()
