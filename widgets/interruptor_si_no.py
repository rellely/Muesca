"""Interruptor de encendido/apagado (estilo iPhone) con una pequeña animación."""
from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

import config

VERDE = QColor(*config.VERDE)


class InterruptorSiNo(QWidget):
    cambiado = Signal(bool)

    def __init__(self, activo: bool = False, parent=None):
        super().__init__(parent)
        self.setFixedSize(42, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._activo = activo
        self._pos = 1.0 if activo else 0.0
        self._anim = QPropertyAnimation(self, b"posicion", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get_pos(self) -> float:
        return self._pos

    def _set_pos(self, v: float) -> None:
        self._pos = v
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

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.set_activo(not self._activo, animar=True)
            self.cambiado.emit(self._activo)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        fondo = QColor(VERDE)
        fondo.setAlphaF(0.25 + 0.75 * self._pos)
        apagado = QColor(255, 255, 255, 46)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(apagado)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        if self._pos > 0:
            p.setOpacity(self._pos)
            p.setBrush(fondo)
            p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
            p.setOpacity(1.0)
        lado = r.height() - 4
        x = 2 + (r.width() - lado - 4) * self._pos
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QRectF(x, 2, lado, lado))
        p.end()
