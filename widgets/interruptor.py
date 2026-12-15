"""Mosaico de interruptor (Wi-Fi, Bluetooth...): icono en un círculo, nombre y estado."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

import config
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo

AZUL = QColor(10, 132, 255)


class Interruptor(QWidget):
    pulsado = Signal()

    def __init__(self, nombre: str, glifo: str, color_activo: QColor = AZUL, parent=None):
        super().__init__(parent)
        self.nombre, self.glifo, self.color_activo = nombre, glifo, color_activo
        self.activo = False
        self.estado = "Desactivado"
        self.disponible = True
        self.setFixedHeight(50)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_estado(self, activo: bool, estado: str | None = None, disponible: bool = True,
                   glifo: str | None = None) -> None:
        self.activo, self.disponible = activo, disponible
        self.estado = estado or ("Activado" if activo else "Desactivado")
        if glifo:
            self.glifo = glifo
        self.setCursor(Qt.CursorShape.PointingHandCursor if disponible else Qt.CursorShape.ArrowCursor)
        self.update()

    def mouseReleaseEvent(self, e):
        if self.disponible and e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.pulsado.emit()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 24 if self.underMouse() and self.disponible else 14))
        p.drawRoundedRect(r, 14, 14)
        if not self.disponible:
            p.setOpacity(0.45)
        circulo = QRectF(8, (r.height() - 34) / 2, 34, 34)
        p.setBrush(self.color_activo if self.activo else QColor(255, 255, 255, 30))
        p.drawEllipse(circulo)
        pintar_glifo(p, circulo, self.glifo, QColor(255, 255, 255), 14)
        texto(p, QRectF(50, 7, r.width() - 56, 19), self.nombre, 12.5, QFont.Weight.DemiBold)
        texto(p, QRectF(50, 25, r.width() - 56, 17), self.estado, 11, color=config.TEXTO_SECUNDARIO)
        p.end()


class Selector(QWidget):
    """Control segmentado (p. ej. modo de energía)."""
    elegido = Signal(str)

    def __init__(self, opciones: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self._opciones = opciones  # [(clave, texto)]
        self._actual: str | None = None
        self._encima = -1
        self.setFixedHeight(34)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_actual(self, clave: str | None) -> None:
        self._actual = clave
        self.setEnabled(clave is not None)
        self.update()

    def _rects(self):
        ancho = (self.width() - 6) / len(self._opciones)
        return [QRectF(3 + i * ancho, 3, ancho, self.height() - 6) for i in range(len(self._opciones))]

    def mouseMoveEvent(self, e):
        i = next((i for i, r in enumerate(self._rects()) if r.contains(e.position())), -1)
        if i != self._encima:
            self._encima = i
            self.update()

    def leaveEvent(self, e):
        self._encima = -1
        self.update()

    def mouseReleaseEvent(self, e):
        for (clave, _), r in zip(self._opciones, self._rects()):
            if r.contains(e.position()) and self.isEnabled():
                self.elegido.emit(clave)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 14))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        if not self.isEnabled():
            p.setOpacity(0.45)
        for i, ((clave, nombre), caja) in enumerate(zip(self._opciones, self._rects())):
            elegida = clave == self._actual
            if elegida or i == self._encima:
                p.setBrush(QColor(255, 255, 255, 230 if elegida else 22))
                p.drawRoundedRect(caja, caja.height() / 2, caja.height() / 2)
            texto(p, caja, nombre, 12, QFont.Weight.DemiBold if elegida else QFont.Weight.Medium,
                  QColor(0, 0, 0) if elegida else config.TEXTO_SECUNDARIO, alin=Qt.AlignmentFlag.AlignCenter)
        p.end()
