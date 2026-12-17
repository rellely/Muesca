"""
Barra de pestañas solo con iconos; la activa va sobre una pastilla clara.
El nombre de cada una aparece como ayuda emergente al pasar el ratón.
"""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QWidget

from widgets import fuentes
from widgets.iconos import pintar_glifo

ANCHO = 31        # ancho de cada pestaña
SEPARACION = 2
HUECO_BARRA = 11  # espacio para la barra vertical que separa el engranaje


class BarraPestanas(QWidget):
    cambiada = Signal(int)

    def __init__(self, pestanas: list[tuple[str, str]], separador_antes: int | None = None, parent=None):
        super().__init__(parent)
        self._pestanas = pestanas  # [(texto, glifo)]
        self._separador = separador_antes  # índice ante el que se dibuja una barra vertical
        self._actual = 0
        self._encima = -1
        self.setFixedHeight(28)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fuente = fuentes.fuente(12.5, QFont.Weight.Medium)
        self._fm = QFontMetricsF(self._fuente)
        self._recalcular()

    def _recalcular(self) -> None:
        self._anchos = [ANCHO] * len(self._pestanas)
        extra = HUECO_BARRA if self._separador is not None else 0
        self.setFixedWidth(round(sum(self._anchos) + SEPARACION * (len(self._pestanas) - 1) + extra))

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
        for i, w in enumerate(self._anchos):
            if i == self._separador:
                x += HUECO_BARRA
            yield QRectF(x, 0, w, self.height())
            x += w + SEPARACION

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
        rects = list(self._rects())
        if self._separador is not None and 0 < self._separador < len(rects):
            x = rects[self._separador].left() - HUECO_BARRA / 2 - SEPARACION / 2
            p.setPen(QColor(255, 255, 255, 50))
            p.drawLine(QPointF(x, 7), QPointF(x, self.height() - 7))
        for i, (r, (texto, glifo)) in enumerate(zip(rects, self._pestanas)):
            activa = i == self._actual
            if activa or i == self._encima:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 34 if activa else 16))
                p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
            color = QColor(255, 255, 255, 255 if activa else 150)
            pintar_glifo(p, r, glifo, color, 14)
        p.end()
