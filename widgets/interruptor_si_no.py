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
        self._estirado = 0.0  # 0..1: la bolita se ensancha mientras se aprieta
        # Movimiento: curva suave sin rebote (llega frenando poco a poco)
        self._anim = QPropertyAnimation(self, b"posicion", self)
        self._anim.setDuration(300)
        self._anim.setEasingCurve(QEasingCurve.Type.OutQuint)
        self._anim_estirar = QPropertyAnimation(self, b"estirado", self)
        self._anim_estirar.setDuration(140)
        self._anim_estirar.setEasingCurve(QEasingCurve.Type.OutCubic)

    # --- propiedades animables
    def _get_pos(self) -> float:
        return self._pos

    def _set_pos(self, v: float) -> None:
        self._pos = v
        self.movido.emit(max(0.0, min(1.0, v)))
        self.update()

    posicion = Property(float, _get_pos, _set_pos)

    def _get_estirado(self) -> float:
        return self._estirado

    def _set_estirado(self, v: float) -> None:
        self._estirado = v
        self.update()

    estirado = Property(float, _get_estirado, _set_estirado)

    def _estirar(self, hasta: float) -> None:
        self._anim_estirar.stop()
        self._anim_estirar.setStartValue(self._estirado)
        self._anim_estirar.setEndValue(hasta)
        self._anim_estirar.start()

    # --- estado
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
            self._estirar(1.0)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._estirar(0.0)
            self.set_activo(not self._activo, animar=True)
            self.cambiado.emit(self._activo)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        pos = max(0.0, min(1.0, self._pos))
        # Fondo: del gris al verde mezclando colores (sin saltos)
        gris, verde = QColor(255, 255, 255, 46), VERDE
        mezcla = QColor(round(gris.red() + (verde.red() - gris.red()) * pos),
                        round(gris.green() + (verde.green() - gris.green()) * pos),
                        round(gris.blue() + (verde.blue() - gris.blue()) * pos),
                        round(gris.alpha() + (255 - gris.alpha()) * pos))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(mezcla)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        # Bolita: se estira al apretar, hacia el lado al que va a moverse
        lado = r.height() - 4
        ancho = lado + 7 * self._estirado
        x = 2 + (r.width() - ancho - 4) * self._pos
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawRoundedRect(QRectF(x, 2.6, ancho, lado), lado / 2, lado / 2)  # sombra suave
        p.setBrush(QColor(255, 255, 255))
        p.drawRoundedRect(QRectF(x, 2, ancho, lado), lado / 2, lado / 2)
        p.end()
