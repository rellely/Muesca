"""
Barra de pestañas solo con iconos; la activa va sobre una pastilla clara.
El nombre de cada una aparece como ayuda emergente al pasar el ratón.

Las pestañas se pueden ocultar (menú de configuración > Apartados) sin que
cambien sus índices: una pestaña oculta no se dibuja ni ocupa sitio.

Animaciones (todo con posiciones fraccionarias, sin saltos de píxel):
- Al ocultar/mostrar: la pestaña se encoge o crece, las demás se deslizan y
  el conjunto se recentra. La barra tiene un ancho FIJO (el de todas las
  pestañas) y el contenido se centra dentro: así el diseño de la cabecera no
  cambia en cada fotograma y el movimiento es continuo.
- Al cambiar de pestaña: la pastilla clara se desliza de una a otra.
"""
from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from widgets.iconos import pintar_glifo

ANCHO = 31        # ancho de cada pestaña
SEPARACION = 2
HUECO_BARRA = 11  # espacio para la barra vertical que separa el engranaje
ANIM_MS = 340
ANIM_PASTILLA_MS = 260


def _animacion(padre, ms: int, al_avanzar) -> QVariantAnimation:
    a = QVariantAnimation(padre)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setDuration(ms)
    a.setEasingCurve(QEasingCurve.Type.OutQuint)  # arranque vivo y llegada muy suave
    a.valueChanged.connect(al_avanzar)
    return a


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
        # Ancho fijo: el de todas las pestañas visibles
        self.setFixedWidth(round(self._ancho_contenido(set())))

        # Estado dibujado: (x, escala) de cada pestaña y ancho del contenido
        self._dibujo = self._objetivo()
        self._ancho = self._ancho_contenido(self._ocultas)
        self._desde, self._hasta = list(self._dibujo), list(self._dibujo)
        self._ancho_desde = self._ancho_hasta = self._ancho
        self._anim = _animacion(self, ANIM_MS, self._paso_reagrupar)

        # Pastilla de la pestaña activa (x en coordenadas del contenido)
        self._pastilla_x = self._dibujo[0][0]
        self._pastilla_desde = self._pastilla_x
        self._anim_pastilla = _animacion(self, ANIM_PASTILLA_MS, self._paso_pastilla)

    # ------------------------------------------------------------- geometría
    def _rects(self, ocultas: set[int] | None = None) -> list[QRectF | None]:
        """Rectángulos de destino (en coordenadas del contenido); None si está oculta."""
        ocultas = self._ocultas if ocultas is None else ocultas
        rects: list[QRectF | None] = []
        x = 0.0
        for i in range(len(self._pestanas)):
            if i in ocultas:
                rects.append(None)
                continue
            if i == self._separador and x > 0:
                x += HUECO_BARRA
            rects.append(QRectF(x, 0, ANCHO, self.height()))
            x += ANCHO + SEPARACION
        return rects

    def _ancho_contenido(self, ocultas: set[int]) -> float:
        rects = [r for r in self._rects(ocultas) if r is not None]
        return rects[-1].right() if rects else 0.0

    def _objetivo(self) -> list[tuple[float, float]]:
        anterior = getattr(self, "_dibujo", None)
        return [(r.left(), 1.0) if r is not None else ((anterior[i][0] if anterior else 0.0), 0.0)
                for i, r in enumerate(self._rects())]

    def _margen(self) -> float:
        """Desplazamiento para centrar el contenido dentro de la barra (fraccionario)."""
        return (self.width() - self._ancho) / 2

    # ------------------------------------------------------------- visibles
    def visible(self, i: int) -> bool:
        return i not in self._ocultas

    def set_ocultas(self, indices: set[int], animar: bool = True) -> None:
        if set(indices) == self._ocultas:
            return
        self._ocultas = set(indices)
        objetivo = self._objetivo()
        ancho = self._ancho_contenido(self._ocultas)
        if not animar or not self.isVisible():
            self._dibujo, self._ancho = objetivo, ancho
            self.update()
        else:
            self._desde = list(self._dibujo)
            for i, (_, esc) in enumerate(self._desde):
                if esc == 0 and objetivo[i][1] > 0:  # la que aparece crece en su sitio final
                    self._desde[i] = (objetivo[i][0], 0.0)
            self._hasta = objetivo
            self._ancho_desde, self._ancho_hasta = self._ancho, ancho
            self._anim.stop()
            self._anim.start()
        if self._actual in self._ocultas:
            self.set_actual(0)

    def _paso_reagrupar(self, t) -> None:
        t = float(t)
        self._dibujo = [(x0 + (x1 - x0) * t, e0 + (e1 - e0) * t)
                        for (x0, e0), (x1, e1) in zip(self._desde, self._hasta)]
        self._ancho = self._ancho_desde + (self._ancho_hasta - self._ancho_desde) * t
        self.update()

    # ---------------------------------------------------------------- activa
    @property
    def actual(self) -> int:
        return self._actual

    def set_actual(self, i: int) -> None:
        if i == self._actual or not self.visible(i):
            return
        self._pastilla_desde = self._pastilla_x
        self._actual = i
        if self.isVisible():
            self._anim_pastilla.stop()
            self._anim_pastilla.start()
        else:
            self._pastilla_x = self._dibujo[i][0]
        self.update()
        self.cambiada.emit(i)

    def _paso_pastilla(self, t) -> None:
        destino = self._dibujo[self._actual][0]
        self._pastilla_x = self._pastilla_desde + (destino - self._pastilla_desde) * float(t)
        self.update()

    # --------------------------------------------------------------- ratón
    def _indice_en(self, pos) -> int:
        local = QPointF(pos.x() - self._margen(), pos.y())
        return next((i for i, r in enumerate(self._rects()) if r is not None and r.contains(local)), -1)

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
        p.translate(self._margen(), 0)
        alto = float(self.height())
        radio = alto / 2

        # Si la pastilla no está animándose, sigue a la pestaña activa (p. ej. al reagrupar)
        if self._anim_pastilla.state() != QVariantAnimation.State.Running:
            self._pastilla_x = self._dibujo[self._actual][0]

        sep = self._separador
        if sep is not None and 0 < sep < len(self._dibujo) and self._dibujo[sep][1] > 0 \
                and any(e > 0 for _, e in self._dibujo[:sep]):
            x = self._dibujo[sep][0] - HUECO_BARRA / 2 - SEPARACION / 2
            p.setPen(QColor(255, 255, 255, 50))
            p.drawLine(QPointF(x, 7), QPointF(x, alto - 7))

        # Pastilla de la activa (se desliza) y resaltado al pasar el ratón
        p.setPen(Qt.PenStyle.NoPen)
        if 0 <= self._encima != self._actual and self._dibujo[self._encima][1] > 0.5:
            p.setBrush(QColor(255, 255, 255, 16))
            p.drawRoundedRect(QRectF(self._dibujo[self._encima][0], 0, ANCHO, alto), radio, radio)
        p.setBrush(QColor(255, 255, 255, 34))
        p.drawRoundedRect(QRectF(self._pastilla_x, 0, ANCHO, alto), radio, radio)

        for i, ((x, esc), (_, glifo)) in enumerate(zip(self._dibujo, self._pestanas)):
            if esc <= 0.01:
                continue
            r = QRectF(x + ANCHO * (1 - esc) / 2, alto * (1 - esc) / 2, ANCHO * esc, alto * esc)
            p.setOpacity(min(1.0, esc * 1.2))
            pintar_glifo(p, r, glifo, QColor(255, 255, 255, 255 if i == self._actual else 150), 14 * max(esc, 0.3))
        p.setOpacity(1.0)
        p.end()
