"""
Deslizador vertical grande (volumen, brillo): una pastilla alta que se rellena
de blanco desde abajo, con el valor arriba y el icono abajo.
"""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget

import config
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo


class DeslizadorVertical(QWidget):
    moviendo = Signal(float)
    pulsado_icono = Signal()

    def __init__(self, glifo: str, parent=None):
        super().__init__(parent)
        self.glifo = glifo
        self.etiqueta = ""
        self._valor = 0.0
        self._activo = True
        self._arrastrando = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_valor(self, v: float | None, etiqueta: str) -> None:
        self.etiqueta = etiqueta
        self._activo = v is not None
        if v is not None and not self._arrastrando:
            self._valor = max(0.0, min(1.0, v))
        self.setCursor(Qt.CursorShape.PointingHandCursor if self._activo else Qt.CursorShape.ArrowCursor)
        self.update()

    def set_glifo(self, glifo: str) -> None:
        self.glifo = glifo
        self.update()

    def _zona_icono(self) -> QRectF:
        return QRectF(0, self.height() - 44, self.width(), 44)

    def _desde_y(self, y: float) -> float:
        return max(0.0, min(1.0, 1 - y / max(1, self.height())))

    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self._zona_icono().contains(e.position()):
            self.pulsado_icono.emit()  # p. ej. silenciar
            return
        if self._activo:
            self._arrastrando = True
            self._mover(e.position().y())

    def mouseMoveEvent(self, e):
        if self._arrastrando:
            self._mover(e.position().y())

    def mouseReleaseEvent(self, e):
        self._arrastrando = False

    def wheelEvent(self, e):
        if self._activo:
            self._valor = max(0.0, min(1.0, self._valor + (0.05 if e.angleDelta().y() > 0 else -0.05)))
            self.moviendo.emit(self._valor)
            self.update()

    def _mover(self, y: float) -> None:
        self._valor = self._desde_y(y)
        self.moviendo.emit(self._valor)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        radio = min(18.0, r.width() / 2.6)
        forma = QPainterPath()
        forma.addRoundedRect(r, radio, radio)
        p.fillPath(forma, QColor(255, 255, 255, 22))
        if self._activo and self._valor > 0:
            alto = r.height() * self._valor
            relleno = QPainterPath()
            relleno.addRect(QRectF(0, r.height() - alto, r.width(), alto))
            p.fillPath(forma.intersected(relleno), QColor(255, 255, 255, 235))
        # Valor arriba (oscuro si el relleno llega hasta él)
        lleno_arriba = self._activo and self._valor > 0.88
        texto(p, QRectF(0, 8, r.width(), 20), self.etiqueta, 12, QFont.Weight.DemiBold,
              QColor(20, 20, 22) if lleno_arriba else QColor(*config.TEXTO_SECUNDARIO),
              alin=Qt.AlignmentFlag.AlignCenter)
        # Icono abajo
        lleno_abajo = self._activo and self._valor > 0.12
        pintar_glifo(p, self._zona_icono(), self.glifo,
                     QColor(20, 20, 22) if lleno_abajo else QColor(255, 255, 255, 200), 17)
        p.end()
