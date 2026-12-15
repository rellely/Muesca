"""
Página de widgets: cuadrícula de 4×2 mosaicos. Al pulsar uno se abre su
vista de detalle, con botones para volver y para fijarlo al escritorio.
"""
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QStackedLayout, QVBoxLayout, QWidget

import config
from widgets import escritorio, fuentes
from widgets.boton_icono import BotonIcono
from widgets.boton_texto import BotonTexto
from widgets.catalogo import CATALOGO, Entrada
from widgets.texto import TextoRecortado


COLUMNAS = 4


class PaginaWidgets(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._pila = QStackedLayout(self)

        rejilla_w = QWidget()
        rejilla = QGridLayout(rejilla_w)
        rejilla.setContentsMargins(0, 0, 0, 0)
        rejilla.setSpacing(10)
        for i, entrada in enumerate(CATALOGO):
            mini = entrada.mini()
            mini.abrir.connect(lambda e=entrada: self.abrir(e))
            rejilla.addWidget(mini, i // COLUMNAS, i % COLUMNAS)
        self._pila.addWidget(rejilla_w)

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

    def volver(self) -> None:
        self._pila.setCurrentIndex(0)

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
