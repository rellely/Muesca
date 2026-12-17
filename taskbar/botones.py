"""Piezas de la barra de tareas: botón Inicio, botón de app, bandeja y reloj."""
import os
from datetime import datetime

import psutil
from PySide6.QtCore import QFileInfo, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QFileIconProvider, QWidget

import config
from services.audio import altavoces
from widgets.dibujo import texto
from widgets.iconos import pintar_bateria, pintar_glifo

LADO = 44          # botones de la barra
ICONO = 26
_proveedor: QFileIconProvider | None = None
_iconos: dict[str, QImage] = {}


def icono_de(ruta: str, lado_fisico: int) -> QImage | None:
    """Icono del sistema para un ejecutable o acceso directo (en caché)."""
    global _proveedor
    if not ruta:
        return None
    clave = f"{ruta.lower()}:{lado_fisico}"
    if clave not in _iconos:
        if _proveedor is None:
            _proveedor = QFileIconProvider()
        img = _proveedor.icon(QFileInfo(ruta)).pixmap(QSize(lado_fisico, lado_fisico)).toImage()
        _iconos[clave] = img if not img.isNull() else None
    return _iconos[clave]


class _Boton(QWidget):
    pulsado = Signal()
    pulsado_derecho = Signal()
    pulsado_medio = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(LADO, LADO)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apretado = False

    def mousePressEvent(self, e):
        self._apretado = True
        self.update()

    def mouseReleaseEvent(self, e):
        self._apretado = False
        self.update()
        if not self.rect().contains(e.position().toPoint()):
            return
        {Qt.MouseButton.LeftButton: self.pulsado, Qt.MouseButton.RightButton: self.pulsado_derecho,
         Qt.MouseButton.MiddleButton: self.pulsado_medio}.get(e.button(), self.pulsado).emit()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def _fondo(self, p: QPainter, activo: bool = False) -> None:
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        alfa = 46 if self._apretado else 34 if activo else 22 if self.underMouse() else 0
        if alfa:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, alfa))
            p.drawRoundedRect(r, 10, 10)


class BotonInicio(_Boton):
    """Abre el menú Inicio. Icono propio: cuadrícula de 2×2."""

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._fondo(p)
        c = QRectF(self.rect()).center()
        lado, hueco = 8.0, 2.5
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 235))
        for dx in (-1, 1):
            for dy in (-1, 1):
                x = c.x() + (hueco / 2 if dx > 0 else -hueco / 2 - lado)
                y = c.y() + (hueco / 2 if dy > 0 else -hueco / 2 - lado)
                p.drawRoundedRect(QRectF(x, y, lado, lado), 2.2, 2.2)
        p.end()


class BotonApp(_Boton):
    """Una app (anclada y/o abierta). Debajo, una rayita si está abierta (más larga si es la activa)."""

    def __init__(self, clave: str, nombre: str, ruta_icono: str, parent=None):
        super().__init__(parent)
        self.clave, self.nombre, self.ruta_icono = clave, nombre, ruta_icono
        self.ventanas: list = []      # ventanas abiertas de esta app
        self.activa = False
        self.setToolTip(nombre)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self._fondo(p, self.activa)
        caja = QRectF((LADO - ICONO) / 2, (LADO - ICONO) / 2 - 2, ICONO, ICONO)
        img = icono_de(self.ruta_icono, round(ICONO * self.devicePixelRatioF() * 1.5))
        if img is not None:
            p.drawImage(caja, img)
        else:  # sin icono: inicial del nombre en un cuadrado
            forma = QPainterPath()
            forma.addRoundedRect(caja, 7, 7)
            p.fillPath(forma, QColor(255, 255, 255, 40))
            texto(p, caja, (self.nombre[:1] or "?").upper(), 13, QFont.Weight.DemiBold,
                  alin=Qt.AlignmentFlag.AlignCenter)
        if self.ventanas:
            ancho = 16 if self.activa else 6
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 235 if self.activa else 140))
            p.drawRoundedRect(QRectF((LADO - ancho) / 2, LADO - 5, ancho, 3), 1.5, 1.5)
        p.end()


def _red() -> str:
    """Icono de red según las interfaces activas."""
    try:
        estados = psutil.net_if_stats()
    except Exception:  # noqa: BLE001
        return "sin_red"
    activas = [n.lower() for n, s in estados.items() if s.isup and "loopback" not in n.lower()]
    if any("wi-fi" in n or "wifi" in n or "wlan" in n or "inalámbrica" in n for n in activas):
        return "wifi"
    return "ethernet" if activas else "sin_red"


class Bandeja(_Boton):
    """Red, volumen y batería. Clic: controles del notch. Rueda: volumen."""
    rueda = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(108, LADO)
        self.red, self.volumen, self.mudo, self.bateria = "wifi", None, False, None
        self.refrescar()

    def refrescar(self) -> None:
        self.red = _red()
        self.volumen = altavoces.volumen()
        self.mudo = bool(altavoces.silenciado())
        try:
            self.bateria = psutil.sensors_battery()
        except Exception:  # noqa: BLE001
            self.bateria = None
        self.setToolTip(f"Volumen: {'silenciado' if self.mudo else f'{(self.volumen or 0) * 100:.0f} %'}"
                        + (f" · Batería: {self.bateria.percent:.0f} %" if self.bateria else ""))
        self.update()

    def wheelEvent(self, e):
        self.rueda.emit(1 if e.angleDelta().y() > 0 else -1)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._fondo(p)
        blanco = QColor(255, 255, 255, 230)
        iconos = [("wifi" if self.red == "wifi" else "ethernet" if self.red == "ethernet" else "sin_red"),
                  "silencio" if self.mudo else "volumen"]
        x = 12.0
        for nombre in iconos:
            color = blanco if nombre != "sin_red" else QColor(255, 255, 255, 110)
            pintar_glifo(p, QRectF(x, 0, 22, LADO), "wifi" if nombre == "sin_red" else nombre, color, 14)
            x += 28
        if self.bateria is not None:
            pintar_bateria(p, QRectF(x + 2, LADO / 2 - 5.5, 24, 11), round(self.bateria.percent),
                           bool(self.bateria.power_plugged))
        p.end()


class Reloj(_Boton):
    """Hora y fecha. Clic: centro de notificaciones y calendario de Windows."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(86, LADO)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._fondo(p)
        ahora = datetime.now()
        r = QRectF(self.rect()).adjusted(4, 5, -10, -5)
        derecha = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        texto(p, QRectF(r.left(), r.top(), r.width(), r.height() / 2), ahora.strftime("%H:%M"), 12.5,
              QFont.Weight.DemiBold, alin=derecha)
        texto(p, QRectF(r.left(), r.center().y(), r.width(), r.height() / 2), ahora.strftime("%d/%m/%Y"),
              11, color=config.TEXTO_SECUNDARIO, alin=derecha)
        p.end()


def nombre_app(ruta: str, titulo: str) -> str:
    if ruta:
        return os.path.splitext(os.path.basename(ruta))[0]
    return titulo
