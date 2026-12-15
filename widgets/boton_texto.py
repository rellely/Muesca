"""Botón en forma de pastilla con texto (y glifo opcional)."""
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QAbstractButton

from widgets import fuentes
from widgets.iconos import pintar_glifo


class BotonTexto(QAbstractButton):
    def __init__(self, texto: str, glifo: str = "", destacado: bool = False, alto: int = 30,
                 parent=None):
        super().__init__(parent)
        self.setText(texto)
        self._glifo = glifo
        self._destacado = destacado
        self._alto = alto
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedHeight(alto)

    def set_glifo(self, glifo: str) -> None:
        self._glifo = glifo
        self.update()

    def _fuente(self) -> QFont:
        return fuentes.fuente(12.5, QFont.Weight.Medium)

    def sizeHint(self):
        w = QFontMetricsF(self._fuente()).horizontalAdvance(self.text()) + 28
        if self._glifo:
            w += 20
        return QSize(round(w), self._alto)

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self._destacado:
            fondo = QColor(255, 255, 255, 230 if not self.isDown() else 190)
            tinta = QColor(0, 0, 0)
        else:
            alfa = 46 if self.isDown() else (34 if self.underMouse() else 22)
            fondo = QColor(255, 255, 255, alfa)
            tinta = QColor(255, 255, 255)
        if not self.isEnabled():
            p.setOpacity(0.35)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fondo)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setFont(self._fuente())
        p.setPen(tinta)
        fm = QFontMetricsF(self._fuente())
        ancho = fm.horizontalAdvance(self.text()) + (20 if self._glifo else 0)
        x = (r.width() - ancho) / 2
        if self._glifo:
            pintar_glifo(p, QRectF(x, 0, 16, r.height()), self._glifo, tinta, 12)
            x += 20
        p.drawText(QRectF(x, 0, ancho, r.height()), Qt.AlignmentFlag.AlignVCenter, self.text())
        p.end()
