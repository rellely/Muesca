"""
Barra de pestañas: la activa muestra icono + texto sobre una pastilla clara;
las demás, solo el icono (con su nombre como ayuda emergente).
"""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QWidget

from widgets import fuentes
from widgets.iconos import pintar_glifo


class BarraPestanas(QWidget):
    cambiada = Signal(int)

    def __init__(self, pestanas: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self._pestanas = pestanas  # [(texto, glifo)]
        self._actual = 0
        self._encima = -1
        self.setFixedHeight(28)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fuente = fuentes.fuente(12.5, QFont.Weight.Medium)
        self._fm = QFontMetricsF(self._fuente)
        self._recalcular()

    def _recalcular(self) -> None:
        self._anchos = [self._fm.horizontalAdvance(t) + 44 if i == self._actual else 34
                        for i, (t, _) in enumerate(self._pestanas)]
        self.setFixedWidth(round(sum(self._anchos) + 4 * (len(self._pestanas) - 1)))

    @property
    def actual(self) -> int:
        return self._actual

    def set_actual(self, i: int) -> None:
        if i != self._actual:
            self._actual = i
            self._recalcular()
            self.update()
            self.cambiada.emit(i)

    def _rects(self):
        x = 0.0
        for w in self._anchos:
            yield QRectF(x, 0, w, self.height())
            x += w + 4

    def _indice_en(self, pos) -> int:
        return next((i for i, r in enumerate(self._rects()) if r.contains(pos)), -1)

    def mouseMoveEvent(self, e):
        i = self._indice_en(e.position())
        if i != self._encima:
            self._encima = i
            self.setToolTip(self._pestanas[i][0] if i >= 0 else "")
            self.update()

    def leaveEvent(self, e):
        self._encima = -1
        self.update()

    def mouseReleaseEvent(self, e):
        i = self._indice_en(e.position())
        if i >= 0:
            self.set_actual(i)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(self._fuente)
        for i, (r, (texto, glifo)) in enumerate(zip(self._rects(), self._pestanas)):
            activa = i == self._actual
            if activa or i == self._encima:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 34 if activa else 16))
                p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
            color = QColor(255, 255, 255, 255 if activa else 150)
            if activa:
                pintar_glifo(p, QRectF(r.left() + 10, 0, 16, r.height()), glifo, color, 12)
                p.setPen(color)
                p.drawText(r.adjusted(30, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, texto)
            else:
                pintar_glifo(p, r, glifo, color, 13)
        p.end()
