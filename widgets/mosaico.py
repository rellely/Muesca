"""
Base de los widgets en miniatura (mosaicos).

Un mosaico se pinta entero con QPainter: así el mismo widget sirve para la
cuadrícula del notch y, más grande, para fijarlo en el escritorio.
"""
from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

import config
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo, qcolor


class Mosaico(QWidget):
    abrir = Signal()
    titulo = ""
    icono = ""
    refresco_ms = 0          # si > 0, se repinta periódicamente mientras se ve

    def __init__(self, parent=None, con_fondo: bool = True):
        super().__init__(parent)
        self.con_fondo = con_fondo
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self.update)

    # Para conectar señales de servicios: repintar solo si se ve
    def repintar(self, *_):
        if self.isVisible():
            self.update()

    def showEvent(self, e):
        if self.refresco_ms:
            self._reloj.start(self.refresco_ms)
        super().showEvent(e)

    def hideEvent(self, e):
        self._reloj.stop()
        super().hideEvent(e)

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.abrir.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect())
        if self.con_fondo:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 26 if self.underMouse() else 16))
            p.drawRoundedRect(r, 16, 16)
        escala = max(1.0, min(r.width() / 125, r.height() / 105))
        self.pintar_fondo(p, r)
        # Cabecera: icono + título
        alto_cab = 26 * escala
        pintar_glifo(p, QRectF(10 * escala, 7 * escala, 14 * escala, 14 * escala), self.icono,
                     qcolor(config.TEXTO_SECUNDARIO), 11 * escala)
        texto(p, QRectF(28 * escala, 5 * escala, r.width() - 36 * escala, 18 * escala), self.titulo,
              11 * escala, QFont.Weight.Medium, config.TEXTO_SECUNDARIO)
        cont = r.adjusted(12 * escala, alto_cab, -12 * escala, -10 * escala)
        self.pintar(p, cont, escala)
        p.end()

    def pintar_fondo(self, p: QPainter, r: QRectF) -> None:
        """Opcional: algo a pantalla completa bajo la cabecera (p. ej. una foto)."""

    def pintar(self, p: QPainter, r: QRectF, escala: float) -> None:
        raise NotImplementedError
