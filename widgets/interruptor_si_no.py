"""
Interruptor de encendido/apagado (estilo iPhone): al apretarlo la bolita se
estira, y al soltarlo se desliza con una animación. `movido` avisa en cada
paso (0..1) para que quien lo contiene pueda animarse a la vez.
"""
from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

import config

VERDE = QColor(*config.VERDE)


class InterruptorSiNo(QWidget):
    cambiado = Signal(bool)
    movido = Signal(float)

    def __init__(self, activo: bool = False, parent=None):
        super().__init__(parent)
        self.setFixedSize(42, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._activo = activo
        self._pos = 1.0 if activo else 0.0
        self._anim = QPropertyAnimation(self, b"posicion", self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.Type.OutBack)
        curva = QEasingCurve(QEasingCurve.Type.OutBack)
        curva.setOvershoot(1.1)  # un rebote muy pequeño al llegar
        self._anim.setEasingCurve(curva)
        self._apretado = False

    def _get_pos(self) -> float:
        return self._pos

    def _set_pos(self, v: float) -> None:
        self._pos = v
        self.movido.emit(max(0.0, min(1.0, v)))
        self.update()

    posicion = Property(float, _get_pos, _set_pos)

    def activo(self) -> bool:
        return self._activo

    def set_activo(self, si: bool, animar: bool = False) -> None:
        self._activo = si
        destino = 1.0 if si else 0.0
        if animar:
            self._anim.stop()
            self._anim.setStartValue(self._pos)
            self._anim.setEndValue(destino)
            self._anim.start()
        else:
            self._set_pos(destino)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._apretado = True
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._apretado = False
            self.set_activo(not self._activo, animar=True)
            self.cambiado.emit(self._activo)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        pos = max(0.0, min(1.0, self._pos))
        fondo = QColor(VERDE)
        fondo.setAlphaF(0.25 + 0.75 * pos)
        apagado = QColor(255, 255, 255, 46)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(apagado)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        if pos > 0:
            p.setOpacity(pos)
            p.setBrush(fondo)
            p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
            p.setOpacity(1.0)
        lado = r.height() - 4
        ancho = lado + (7 if self._apretado else 0)  # la bolita se estira al apretar
        x = 2 + (r.width() - ancho - 4) * self._pos
        p.setBrush(QColor(255, 255, 255))
        p.drawRoundedRect(QRectF(x, 2, ancho, lado), lado / 2, lado / 2)
        p.end()
