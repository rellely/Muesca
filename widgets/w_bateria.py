"""Widget de batería: anillo con el porcentaje y tiempo restante."""
import psutil
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

import config
from widgets.dibujo import anillo, duracion_legible, texto
from widgets.iconos import qcolor
from widgets.mosaico import Mosaico

_CENTRO = Qt.AlignmentFlag.AlignCenter


def leer():
    try:
        return psutil.sensors_battery()
    except Exception:  # noqa: BLE001
        return None


def color(b) -> QColor:
    if b.power_plugged:
        return qcolor(config.VERDE)
    return qcolor(config.ROJO) if b.percent <= 20 else QColor(255, 255, 255)


def estado(b) -> str:
    if b.power_plugged:
        return "Cargada" if b.percent >= 99 else "Cargando"
    if b.secsleft not in (psutil.POWER_TIME_UNKNOWN, psutil.POWER_TIME_UNLIMITED) and b.secsleft > 0:
        return f"Quedan {duracion_legible(b.secsleft)}"
    return "Con batería"


class MiniBateria(Mosaico):
    titulo = "Batería"
    icono = "bateria_icono"
    refresco_ms = 15000

    def pintar(self, p, r, escala):
        b = leer()
        if b is None:
            texto(p, r, "Este equipo no tiene batería", 11.5 * escala, color=config.TEXTO_SECUNDARIO,
                  alin=_CENTRO | Qt.TextFlag.TextWordWrap, recortar=False)
            return
        lado = min(r.height() - 18 * escala, r.width())
        aro = QRectF(r.center().x() - lado / 2, r.top(), lado, lado)
        anillo(p, aro, b.percent / 100, color(b), 5 * escala)
        texto(p, aro, f"{b.percent:.0f}%", 15 * escala, QFont.Weight.DemiBold, alin=_CENTRO)
        texto(p, QRectF(r.left(), aro.bottom() + 2, r.width(), 16 * escala), estado(b), 11 * escala,
              color=config.TEXTO_SECUNDARIO, alin=_CENTRO)


class DetalleBateria(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self.update)
        self._reloj.start(10000)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        b = leer()
        if b is None:
            texto(p, QRectF(self.rect()), "Este equipo no tiene batería.", 14,
                  color=config.TEXTO_SECUNDARIO, alin=_CENTRO)
            p.end()
            return
        lado = min(self.height(), 160)
        aro = QRectF(10, (self.height() - lado) / 2, lado, lado)
        anillo(p, aro, b.percent / 100, color(b), 10)
        texto(p, aro, f"{b.percent:.0f}%", 34, QFont.Weight.Light, alin=_CENTRO, display=True)
        x = aro.right() + 32
        w = self.width() - x
        y = self.height() / 2 - 40
        texto(p, QRectF(x, y, w, 26), estado(b), 18, QFont.Weight.DemiBold)
        fuente = "Conectado a la corriente" if b.power_plugged else "Funcionando con batería"
        texto(p, QRectF(x, y + 30, w, 20), fuente, 13, color=config.TEXTO_SECUNDARIO)
        if not b.power_plugged and b.percent <= 20:
            texto(p, QRectF(x, y + 54, w, 20), "Batería baja: conecta el cargador", 13,
                  color=config.ROJO)
        p.end()
