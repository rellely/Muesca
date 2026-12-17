"""Mosaico de interruptor (Wi-Fi, Bluetooth...): icono en un círculo, nombre y estado."""
from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

import config
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo

AZUL = QColor(10, 132, 255)


class Interruptor(QWidget):
    """
    Mosaico de ajuste rápido: icono en círculo, nombre y estado. Activo se tiñe
    de azul. Con `flecha=True` muestra "›" a la derecha (emite `mas`).
    """
    pulsado = Signal()
    mas = Signal()

    def __init__(self, nombre: str, glifo: str, color_activo: QColor = AZUL, flecha: bool = False,
                 parent=None):
        super().__init__(parent)
        self.nombre, self.glifo, self.color_activo, self.flecha = nombre, glifo, color_activo, flecha
        self.activo = False
        self.estado = "Desactivado"
        self.disponible = True
        self.setMinimumHeight(56)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self._sobre_flecha = False

    def set_estado(self, activo: bool, estado: str | None = None, disponible: bool = True,
                   glifo: str | None = None) -> None:
        self.activo, self.disponible = activo, disponible
        self.estado = estado or ("Activado" if activo else "Desactivado")
        if glifo:
            self.glifo = glifo
        self.setToolTip(f"{self.nombre}: {self.estado}")
        self.update()

    def _zona_flecha(self) -> QRectF:
        return QRectF(self.width() - 24, 0, 24, self.height()) if self.flecha else QRectF()

    def mouseMoveEvent(self, e):
        sobre = self._zona_flecha().contains(e.position())
        if sobre != self._sobre_flecha:
            self._sobre_flecha = sobre
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or not self.rect().contains(e.position().toPoint()):
            return
        if self._zona_flecha().contains(e.position()):
            self.mas.emit()
        elif self.disponible:
            self.pulsado.emit()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self._sobre_flecha = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        if self.activo:
            fondo = QColor(self.color_activo)
            fondo.setAlpha(70 if self.underMouse() else 55)
        else:
            fondo = QColor(255, 255, 255, 30 if self.underMouse() and self.disponible else 20)
        p.setBrush(fondo)
        p.drawRoundedRect(r, 14, 14)
        if not self.disponible:
            p.setOpacity(0.45)
        lado = 26
        circulo = QRectF(9, 9, lado, lado)
        p.setBrush(self.color_activo if self.activo else QColor(255, 255, 255, 34))
        p.drawEllipse(circulo)
        pintar_glifo(p, circulo, self.glifo, QColor(255, 255, 255), 12)
        ancho = r.width() - 14 - (22 if self.flecha else 4)
        texto(p, QRectF(10, circulo.bottom() + 3, ancho, 16), self.nombre, 11, QFont.Weight.DemiBold)
        texto(p, QRectF(10, circulo.bottom() + 18, ancho, 14), self.estado, 10,
              color=config.TEXTO_SECUNDARIO)
        if self.flecha:
            z = self._zona_flecha()
            pintar_glifo(p, QRectF(z.left(), circulo.top(), z.width(), lado), "flecha_derecha",
                         QColor(255, 255, 255, 230 if self._sobre_flecha else 140), 10)
        p.end()


class Selector(QWidget):
    """Control segmentado (p. ej. modo de energía). La pastilla elegida se desliza al cambiar."""
    elegido = Signal(str)

    def __init__(self, opciones: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self._opciones = opciones  # [(clave, texto)]
        self._actual: str | None = None
        self._encima = -1
        self._pastilla = -1.0      # posición (en número de opción) de la pastilla, fraccionaria
        self._desde = 0.0
        self.setFixedHeight(34)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(280)
        self._anim.setEasingCurve(QEasingCurve.Type.OutQuint)
        self._anim.valueChanged.connect(self._paso)

    def _indice(self, clave) -> int:
        return next((i for i, (c, _) in enumerate(self._opciones) if c == clave), -1)

    def set_actual(self, clave: str | None) -> None:
        self.setEnabled(clave is not None)
        if clave == self._actual:
            return
        destino = self._indice(clave)
        if self._pastilla < 0 or not self.isVisible() or destino < 0:
            self._pastilla = float(destino)  # sin animación (al crear o si no se ve)
        else:
            self._desde = self._pastilla
            self._anim.stop()
            self._anim.start()
        self._actual = clave
        self.update()

    def _paso(self, t) -> None:
        destino = self._indice(self._actual)
        self._pastilla = self._desde + (destino - self._desde) * float(t)
        self.update()

    def _ancho_opcion(self) -> float:
        return (self.width() - 6) / len(self._opciones)

    def _rects(self):
        ancho = self._ancho_opcion()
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
        rects = self._rects()
        if 0 <= self._encima < len(rects) and self._indice(self._actual) != self._encima:
            caja = rects[self._encima]
            p.setBrush(QColor(255, 255, 255, 22))
            p.drawRoundedRect(caja, caja.height() / 2, caja.height() / 2)
        if self._pastilla >= 0:
            caja = QRectF(3 + self._pastilla * self._ancho_opcion(), 3, self._ancho_opcion(), self.height() - 6)
            p.setBrush(QColor(255, 255, 255, 230))
            p.drawRoundedRect(caja, caja.height() / 2, caja.height() / 2)
        for i, ((clave, nombre), caja) in enumerate(zip(self._opciones, rects)):
            # El texto pasa a negro según cuánto lo cubre la pastilla
            cubierto = max(0.0, 1.0 - abs(self._pastilla - i)) if self._pastilla >= 0 else 0.0
            gris = 255 - round(255 * cubierto)
            color = QColor(gris, gris, gris, round(150 + 105 * cubierto))
            texto(p, caja, nombre, 12, QFont.Weight.DemiBold if cubierto > 0.5 else QFont.Weight.Medium,
                  color, alin=Qt.AlignmentFlag.AlignCenter)
        p.end()
