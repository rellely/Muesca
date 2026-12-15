"""Botón redondo con un glifo de Segoe Fluent Icons; círculo suave al pasar el ratón."""
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractButton

from widgets.iconos import pintar_glifo


class BotonIcono(QAbstractButton):
    def __init__(self, glifo: str, lado: int = 34, px_glifo: float = 16, parent=None):
        super().__init__(parent)
        self._glifo = glifo
        self._lado = lado
        self._px = px_glifo
        self.setFixedSize(lado, lado)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_glifo(self, glifo: str) -> None:
        if glifo != self._glifo:
            self._glifo = glifo
            self.update()

    def sizeHint(self):
        return QSize(self._lado, self._lado)

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.3)
        elif self.isDown():
            p.setBrush(QColor(255, 255, 255, 46))
        elif self.underMouse():
            p.setBrush(QColor(255, 255, 255, 26))
        p.setPen(Qt.PenStyle.NoPen)
        if self.isEnabled() and (self.isDown() or self.underMouse()):
            p.drawEllipse(QRectF(self.rect()).adjusted(1, 1, -1, -1))
        pintar_glifo(p, QRectF(self.rect()), self._glifo, QColor(255, 255, 255), self._px)
        p.end()
