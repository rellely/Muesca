"""Página de aviso (recordatorio vencido, temporizador terminado...) con botones."""
from PySide6.QtCore import QRectF, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

import config
from widgets import fuentes
from widgets.boton_texto import BotonTexto
from widgets.iconos import pintar_glifo
from widgets.texto import TextoRecortado


class _Icono(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(52, 52)
        self.glifo, self.color = "calendario", QColor(255, 255, 255)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fondo = QColor(self.color)
        fondo.setAlpha(50)
        p.setPen(fondo)
        p.setBrush(fondo)
        p.drawEllipse(QRectF(self.rect()).adjusted(1, 1, -1, -1))
        pintar_glifo(p, QRectF(self.rect()), self.glifo, self.color, 22)
        p.end()


class PaginaAviso(QWidget):
    terminado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(14)
        fila = QHBoxLayout()
        fila.setSpacing(14)
        self.icono = _Icono()
        fila.addWidget(self.icono)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.titulo = TextoRecortado(fuentes.fuente(12, QFont.Weight.Medium), config.TEXTO_SECUNDARIO)
        self.texto = TextoRecortado(fuentes.fuente(19, QFont.Weight.DemiBold), config.TEXTO)
        self.detalle = TextoRecortado(fuentes.fuente(12.5), config.TEXTO_SECUNDARIO)
        col.addWidget(self.titulo)
        col.addWidget(self.texto)
        col.addWidget(self.detalle)
        fila.addLayout(col, 1)
        lay.addLayout(fila)
        self._botones = QHBoxLayout()
        self._botones.setSpacing(8)
        lay.addLayout(self._botones)
        lay.addStretch(1)

    def mostrar(self, glifo: str, color: QColor, titulo: str, texto: str, detalle: str,
                botones: list[tuple[str, object, bool]]) -> None:
        self.icono.glifo, self.icono.color = glifo, color
        self.icono.update()
        self.titulo.set_texto(titulo)
        self.texto.set_texto(texto)
        self.detalle.set_texto(detalle)
        while self._botones.count():
            w = self._botones.takeAt(0).widget()
            if w is not None:
                w.hide()  # que no se dibuje mientras espera a borrarse
                w.deleteLater()
        for nombre, accion, destacado in botones:
            b = BotonTexto(nombre, destacado=destacado, alto=32)
            b.clicked.connect(lambda _=False, a=accion: self._pulsar(a))
            self._botones.addWidget(b)
        self._botones.addStretch(1)

    def _pulsar(self, accion) -> None:
        if accion is not None:
            accion()
        self.terminado.emit()
