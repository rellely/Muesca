"""
Barra de pestañas solo con iconos; la activa va sobre una pastilla clara.
El nombre de cada una aparece como ayuda emergente al pasar el ratón.

Las pestañas se pueden ocultar (menú de configuración > Apartados) sin que
cambien sus índices: una pestaña oculta simplemente no se dibuja ni ocupa sitio.

Al ocultar o mostrar una, la barra se reagrupa con una animación: la pestaña
que se va se encoge y se desvanece, las demás se deslizan a su nuevo sitio y
el ancho de la barra cambia poco a poco (así se recentra con suavidad).
"""
from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from widgets.iconos import pintar_glifo

ANCHO = 31        # ancho de cada pestaña
SEPARACION = 2
HUECO_BARRA = 11  # espacio para la barra vertical que separa el engranaje
ANIM_MS = 300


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
        # Estado dibujado de cada pestaña: (x, escala). Escala 0 = no se ve.
        self._dibujo = self._objetivo()
        self._desde = list(self._dibujo)
        self._hasta = list(self._dibujo)
        self._ancho_desde = self._ancho_hasta = self._ancho_objetivo()
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._paso_animacion)
        self._recalcular()

    # ------------------------------------------------------------- visibles
    def set_ocultas(self, indices: set[int], animar: bool = True) -> None:
        if set(indices) == self._ocultas:
            return
        self._ocultas = set(indices)
        if not animar or not self.isVisible():
            self._dibujo = self._objetivo()
            self._recalcular()
            self.update()
        else:
            # Animar desde lo que se ve ahora hasta la nueva disposición
            self._desde = list(self._dibujo)
            self._hasta = self._objetivo()
            # Una pestaña que aparece empieza encogida en su sitio final
            for i, (x, esc) in enumerate(self._desde):
                if esc == 0 and self._hasta[i][1] > 0:
                    self._desde[i] = (self._hasta[i][0], 0.0)
            self._ancho_desde = self.width()
            self._ancho_hasta = self._ancho_objetivo()
            self._anim.stop()
            self._anim.start()
        if self._actual in self._ocultas:
            self.set_actual(0)  # si se oculta la pestaña abierta, volver a Inicio

    def visible(self, i: int) -> bool:
        return i not in self._ocultas

    def _objetivo(self) -> list[tuple[float, float]]:
        """(x, escala) final de cada pestaña; las ocultas conservan su x con escala 0."""
        anterior = getattr(self, "_dibujo", None)
        resultado = []
        for i, r in enumerate(self._rects()):
            if r is not None:
                resultado.append((r.left(), 1.0))
            else:
                x = anterior[i][0] if anterior else 0.0
                resultado.append((x, 0.0))
        return resultado

    def _ancho_objetivo(self) -> int:
        rects = [r for r in self._rects() if r is not None]
        return round(rects[-1].right()) if rects else 0

    def _recalcular(self) -> None:
        self.setFixedWidth(self._ancho_objetivo())

    def _paso_animacion(self, t) -> None:
        t = float(t)
        self._dibujo = [(x0 + (x1 - x0) * t, e0 + (e1 - e0) * t)
                        for (x0, e0), (x1, e1) in zip(self._desde, self._hasta)]
        self.setFixedWidth(round(self._ancho_desde + (self._ancho_hasta - self._ancho_desde) * t))
        self.update()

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
        alto = float(self.height())
        sep = self._separador
        if sep is not None and 0 < sep < len(self._dibujo) and self._dibujo[sep][1] > 0 \
                and any(e > 0 for _, e in self._dibujo[:sep]):
            x = self._dibujo[sep][0] - HUECO_BARRA / 2 - SEPARACION / 2
            p.setPen(QColor(255, 255, 255, 50))
            p.drawLine(QPointF(x, 7), QPointF(x, alto - 7))
        for i, ((x, esc), (_, glifo)) in enumerate(zip(self._dibujo, self._pestanas)):
            if esc <= 0.01:
                continue
            # Encoger hacia el centro de su hueco y desvanecer
            r = QRectF(x + ANCHO * (1 - esc) / 2, alto * (1 - esc) / 2, ANCHO * esc, alto * esc)
            p.setOpacity(min(1.0, esc * 1.2))
            activa = i == self._actual
            if activa or i == self._encima:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 34 if activa else 16))
                p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
            pintar_glifo(p, r, glifo, QColor(255, 255, 255, 255 if activa else 150), 14 * max(esc, 0.3))
        p.setOpacity(1.0)
        p.end()
