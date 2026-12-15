"""Deslizador horizontal con el estilo de la barra de progreso (pista fina, tirador al pasar)."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget


class Deslizador(QWidget):
    moviendo = Signal(float)   # mientras se arrastra (0..1)
    soltado = Signal(float)    # al soltar

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(28)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._valor = 0.0
        self._arrastrando = False
        self._activo = True

    def set_valor(self, v: float) -> None:
        if not self._arrastrando:
            self._valor = max(0.0, min(1.0, v))
            self.update()

    def set_activo(self, si: bool) -> None:
        self._activo = si
        self.setCursor(Qt.CursorShape.PointingHandCursor if si else Qt.CursorShape.ArrowCursor)
        self.update()

    def valor(self) -> float:
        return self._valor

    def _pista(self) -> QRectF:
        alto = 8 if (self.underMouse() or self._arrastrando) and self._activo else 6
        return QRectF(6, (self.height() - alto) / 2, self.width() - 12, alto)

    def _desde_x(self, x: float) -> float:
        p = self._pista()
        return max(0.0, min(1.0, (x - p.left()) / max(1.0, p.width())))

    def mousePressEvent(self, e):
        if self._activo and e.button() == Qt.MouseButton.LeftButton:
            self._arrastrando = True
            self._valor = self._desde_x(e.position().x())
            self.moviendo.emit(self._valor)
            self.update()

    def mouseMoveEvent(self, e):
        if self._arrastrando:
            self._valor = self._desde_x(e.position().x())
            self.moviendo.emit(self._valor)
            self.update()

    def mouseReleaseEvent(self, e):
        if self._arrastrando:
            self._arrastrando = False
            self.soltado.emit(self._valor)
            self.update()

    def wheelEvent(self, e):
        if self._activo:
            self._valor = max(0.0, min(1.0, self._valor + (0.05 if e.angleDelta().y() > 0 else -0.05)))
            self.moviendo.emit(self._valor)
            self.soltado.emit(self._valor)
            self.update()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        if not self._activo:
            p.setOpacity(0.35)
        pista = self._pista()
        r = pista.height() / 2
        p.setBrush(QColor(255, 255, 255, 46))
        p.drawRoundedRect(pista, r, r)
        hecho = QRectF(pista)
        hecho.setWidth(max(pista.height(), pista.width() * self._valor))
        p.setBrush(QColor(255, 255, 255, 235))
        p.drawRoundedRect(hecho, r, r)
        if self._activo and (self.underMouse() or self._arrastrando):
            p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(QRectF(hecho.right() - 8, pista.center().y() - 8, 16, 16))
        p.end()
