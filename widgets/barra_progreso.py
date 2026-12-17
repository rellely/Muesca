"""
Barra de progreso de la música, ondulada y arrastrable.

- Lo ya escuchado es una onda que avanza mientras suena la canción; se va
  aplanando al acercarse al punto actual, que se marca con una barrita
  vertical. Lo que falta es una línea recta tenue.
- Al pausar, la onda se alisa poco a poco hasta quedar recta (y vuelve a
  ondularse al reanudar).
- Al pasar el ratón engorda; al arrastrar se ve la posición elegida y al
  soltar se emite `buscar(segundos)`.
La animación solo corre mientras la barra se ve y hay algo que mover.
"""
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

LONGITUD_ONDA = 20.0   # px entre crestas
AMPLITUD = 2.8         # px (sonando)
VELOCIDAD = 0.7        # ondas por segundo que avanzan
ATENUAR_CERCA = 10.0   # px antes del punto actual en los que la onda se aplana
HUECO = 6.0            # px entre el punto actual y la línea de lo que falta
TRANSICION_S = 0.35    # tiempo para aplanar/ondular al pausar/reanudar


class BarraProgreso(QWidget):
    buscar = Signal(float)
    arrastre = Signal(float)  # posición mientras se arrastra (para los tiempos)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(18)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self._duracion = 0.0
        self._posicion = 0.0
        self._arrastrando: float | None = None
        self._buscable = False
        self._sonando = False
        self._onda = 0.0           # 0 = recta, 1 = ondulada del todo (se anima)
        self._fase = 0.0
        self._ultimo = time.monotonic()
        self._reloj = QTimer(self)
        self._reloj.setInterval(16)  # ~60 imágenes por segundo
        self._reloj.timeout.connect(self._tic)

    @property
    def arrastrando(self) -> bool:
        return self._arrastrando is not None

    def set_valores(self, posicion: float, duracion: float, buscable: bool, sonando: bool = False) -> None:
        self._posicion, self._duracion = posicion, duracion
        self._sonando = sonando
        if buscable != self._buscable:
            self._buscable = buscable
            self.setCursor(Qt.CursorShape.PointingHandCursor if buscable
                           else Qt.CursorShape.ArrowCursor)
        self._ajustar_reloj()
        self.update()

    # ------------------------------------------------------------ animación
    def _hay_movimiento(self) -> bool:
        objetivo = 1.0 if self._sonando else 0.0
        return self.isVisible() and (self._sonando or abs(self._onda - objetivo) > 0.001)

    def _ajustar_reloj(self) -> None:
        if self._hay_movimiento():
            if not self._reloj.isActive():
                self._ultimo = time.monotonic()
                self._reloj.start()
        else:
            self._reloj.stop()

    def _tic(self) -> None:
        ahora = time.monotonic()
        dt = min(0.1, ahora - self._ultimo)
        self._ultimo = ahora
        objetivo = 1.0 if self._sonando else 0.0
        paso = dt / TRANSICION_S
        self._onda = min(objetivo, self._onda + paso) if objetivo > self._onda else max(objetivo, self._onda - paso)
        self._fase = (self._fase + dt * VELOCIDAD) % 1.0
        self.update()
        self._ajustar_reloj()

    def showEvent(self, e):
        self._ajustar_reloj()
        super().showEvent(e)

    def hideEvent(self, e):
        self._reloj.stop()
        super().hideEvent(e)

    # ----------------------------------------------------------- geometría
    def _grosor(self) -> float:
        return 4.0 if (self.underMouse() and self._buscable) or self.arrastrando else 3.0

    def _x0(self) -> float:
        return 6.0

    def _ancho(self) -> float:
        return max(1.0, self.width() - 12.0)

    def _segundos_en(self, x: float) -> float:
        t = (x - self._x0()) / self._ancho()
        return max(0.0, min(1.0, t)) * self._duracion

    # --------------------------------------------------------------- ratón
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

    # -------------------------------------------------------------- pintura
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        y = self.height() / 2
        x0, ancho = self._x0(), self._ancho()
        grosor = self._grosor()
        pos = self._arrastrando if self.arrastrando else self._posicion
        fraccion = min(1.0, pos / self._duracion) if self._duracion > 0 else 0.0
        punto = x0 + ancho * fraccion

        # Lo que falta: línea recta tenue
        inicio_resto = punto + HUECO if fraccion > 0 else x0
        if inicio_resto < x0 + ancho:
            p.setPen(QPen(QColor(255, 255, 255, 50), grosor, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(inicio_resto, y), QPointF(x0 + ancho, y))

        # Lo escuchado: onda que avanza y se aplana al llegar al punto actual
        if punto > x0 + 0.5:
            amplitud = AMPLITUD * self._onda
            camino = QPainterPath(QPointF(x0, y))
            x = x0
            while x < punto:
                x = min(punto, x + 1.0)
                atenuar = min(1.0, (punto - x) / ATENUAR_CERCA)
                fase = (x - x0) / LONGITUD_ONDA - self._fase
                camino.lineTo(x, y + math.sin(fase * 2 * math.pi) * amplitud * atenuar)
            p.setPen(QPen(QColor(255, 255, 255, 235), grosor, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(camino)

        # Punto actual: barrita vertical (más alta al pasar el ratón o arrastrar)
        if self._duracion > 0:
            activo = (self.underMouse() and self._buscable) or self.arrastrando
            alto, ancho_t = (14.0, 4.5) if activo else (11.0, 3.6)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255))
            p.drawRoundedRect(QRectF(punto - ancho_t / 2, y - alto / 2, ancho_t, alto), ancho_t / 2, ancho_t / 2)
        p.end()
