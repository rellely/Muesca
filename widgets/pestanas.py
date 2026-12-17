"""
Barra de pestañas solo con iconos; la activa va sobre una pastilla clara.
El nombre de cada una aparece como ayuda emergente al pasar el ratón.

Las pestañas se pueden ocultar (menú de configuración > Apartados) sin que
cambien sus índices: una pestaña oculta simplemente no se dibuja ni ocupa sitio.
"""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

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
        self._ocultas: set[int] = set()
        self._actual = 0
        self._encima = -1
        self.setFixedHeight(28)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._recalcular()

    # ------------------------------------------------------------- visibles
    def set_ocultas(self, indices: set[int]) -> None:
        self._ocultas = set(indices)
        self._recalcular()
        self.update()
        if self._actual in self._ocultas:
            self.set_actual(0)  # si se oculta la pestaña abierta, volver a Inicio

    def visible(self, i: int) -> bool:
        return i not in self._ocultas

    def _recalcular(self) -> None:
        rects = [r for r in self._rects() if r is not None]
        self.setFixedWidth(round(rects[-1].right()) if rects else 0)

    @property
    def actual(self) -> int:
        return self._actual

    def set_actual(self, i: int) -> None:
        if i != self._actual and self.visible(i):
            self._actual = i
            self.update()
            self.cambiada.emit(i)

    def _rects(self) -> list[QRectF | None]:
        """Rectángulo de cada pestaña (None si está oculta)."""
        rects: list[QRectF | None] = []
        x = 0.0
        for i in range(len(self._pestanas)):
            if i in self._ocultas:
                rects.append(None)
                continue
            if i == self._separador and x > 0:
                x += HUECO_BARRA
            rects.append(QRectF(x, 0, ANCHO, self.height()))
            x += ANCHO + SEPARACION
        return rects

    def _indice_en(self, pos) -> int:
        return next((i for i, r in enumerate(self._rects()) if r is not None and r.contains(pos)), -1)

    # --------------------------------------------------------------- ratón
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

    # -------------------------------------------------------------- pintura
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rects = self._rects()
        sep = self._separador
        if sep is not None and 0 < sep < len(rects) and rects[sep] is not None \
                and any(r is not None for r in rects[:sep]):
            x = rects[sep].left() - HUECO_BARRA / 2 - SEPARACION / 2
            p.setPen(QColor(255, 255, 255, 50))
            p.drawLine(QPointF(x, 7), QPointF(x, self.height() - 7))
        for i, (r, (_, glifo)) in enumerate(zip(rects, self._pestanas)):
            if r is None:
                continue
            activa = i == self._actual
            if activa or i == self._encima:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 34 if activa else 16))
                p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
            pintar_glifo(p, r, glifo, QColor(255, 255, 255, 255 if activa else 150), 14)
        p.end()
