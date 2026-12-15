"""
Barra de progreso fina y arrastrable.

Al pasar el ratón engorda y muestra un tirador; al arrastrar se ve la
posición elegida y al soltar se emite `buscar(segundos)`.
"""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget


class BarraProgreso(QWidget):
    buscar = Signal(float)
    arrastre = Signal(float)  # posición mientras se arrastra (para los tiempos)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(16)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self._duracion = 0.0
        self._posicion = 0.0
        self._arrastrando: float | None = None
        self._buscable = False

    @property
    def arrastrando(self) -> bool:
        return self._arrastrando is not None

    def set_valores(self, posicion: float, duracion: float, buscable: bool) -> None:
        self._posicion, self._duracion = posicion, duracion
        if buscable != self._buscable:
            self._buscable = buscable
            self.setCursor(Qt.CursorShape.PointingHandCursor if buscable
                           else Qt.CursorShape.ArrowCursor)
        self.update()

    def _pista(self) -> QRectF:
        alto = 6 if (self.underMouse() and self._buscable) or self.arrastrando else 4
        return QRectF(5, (self.height() - alto) / 2, self.width() - 10, alto)

    def _segundos_en(self, x: float) -> float:
        pista = self._pista()
        t = (x - pista.left()) / max(1.0, pista.width())
        return max(0.0, min(1.0, t)) * self._duracion

    def mousePressEvent(self, e):
        if self._buscable and e.button() == Qt.MouseButton.LeftButton:
            self._arrastrando = self._segundos_en(e.position().x())
            self.arrastre.emit(self._arrastrando)
            self.update()

    def mouseMoveEvent(self, e):
        if self.arrastrando:
            self._arrastrando = self._segundos_en(e.position().x())
            self.arrastre.emit(self._arrastrando)
        self.update()

    def mouseReleaseEvent(self, e):
        if self.arrastrando:
            destino = self._segundos_en(e.position().x())
            self._posicion = destino
            self._arrastrando = None
            self.buscar.emit(destino)
            self.update()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        pista = self._pista()
        r = pista.height() / 2
        p.setBrush(QColor(255, 255, 255, 50))
        p.drawRoundedRect(pista, r, r)
        pos = self._arrastrando if self.arrastrando else self._posicion
        if self._duracion > 0:
            hecho = QRectF(pista)
            hecho.setWidth(max(pista.height(), pista.width() * min(1.0, pos / self._duracion)))
            p.setBrush(QColor(255, 255, 255, 235))
            p.drawRoundedRect(hecho, r, r)
            if self._buscable and (self.underMouse() or self.arrastrando):
                p.setBrush(QColor(255, 255, 255))
                p.drawEllipse(QRectF(hecho.right() - 6, pista.center().y() - 6, 12, 12))
        p.end()
