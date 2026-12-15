"""
Reloj mundial con las ciudades fijas de config.RELOJ_MUNDIAL.
En Windows, zoneinfo necesita el paquete `tzdata` (Windows no trae la base
de datos de zonas horarias IANA).
"""
import logging
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

import config
from widgets.dibujo import texto
from widgets.mosaico import Mosaico

log = logging.getLogger(__name__)
_DERECHA = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


def ciudades() -> list[tuple[str, ZoneInfo]]:
    resultado = []
    for nombre, zona in config.RELOJ_MUNDIAL:
        try:
            resultado.append((nombre, ZoneInfo(zona)))
        except (ZoneInfoNotFoundError, ValueError):
            log.warning("Zona horaria desconocida: %s", zona)
    return resultado


def diferencia(zona: ZoneInfo) -> tuple[datetime, str]:
    """Hora en la zona y texto tipo 'Mañana, +8 h' respecto a la hora local."""
    local = datetime.now().astimezone()
    alli = local.astimezone(zona)
    horas = (alli.utcoffset() - local.utcoffset()).total_seconds() / 3600
    dif = f"{horas:+.0f} h" if horas == int(horas) else f"{horas:+.1f} h".replace(".", ",")
    dias = (alli.date() - local.date()).days
    dia = {0: "Hoy", 1: "Mañana", -1: "Ayer"}.get(dias, "")
    return alli, f"{dia}, {dif}" if horas else dia


class MiniMundial(Mosaico):
    titulo = "Reloj mundial"
    icono = "mundo"
    refresco_ms = 5000

    def __init__(self, parent=None, con_fondo=True):
        super().__init__(parent, con_fondo)
        self._ciudades = ciudades()

    def pintar(self, p, r, escala):
        filas = self._ciudades[:3]
        if not filas:
            texto(p, r, "Sin ciudades", 12 * escala, color=config.TEXTO_SECUNDARIO)
            return
        alto = r.height() / 3
        for i, (nombre, zona) in enumerate(filas):
            alli, _ = diferencia(zona)
            fila = QRectF(r.left(), r.top() + i * alto, r.width(), alto)
            texto(p, fila.adjusted(0, 0, -44 * escala, 0), nombre, 11.5 * escala,
                  color=config.TEXTO_SECUNDARIO)
            texto(p, fila, alli.strftime("%H:%M"), 14 * escala, QFont.Weight.DemiBold, alin=_DERECHA)


class DetalleMundial(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._ciudades = ciudades()
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self.update)
        self._reloj.start(5000)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n = len(self._ciudades)
        columnas = 2 if n > 3 else 1
        filas = max(1, -(-n // columnas))
        ancho = (self.width() - (columnas - 1) * 12) / columnas
        alto = min(56, (self.height() - (filas - 1) * 8) / filas)
        for i, (nombre, zona) in enumerate(self._ciudades):
            c, f = i // filas, i % filas
            caja = QRectF(c * (ancho + 12), f * (alto + 8), ancho, alto)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 14))
            p.drawRoundedRect(caja, 12, 12)
            alli, dif = diferencia(zona)
            dentro = caja.adjusted(14, 6, -14, -6)
            texto(p, QRectF(dentro.left(), dentro.top(), dentro.width() - 90, dentro.height() / 2),
                  nombre, 13, QFont.Weight.Medium)
            texto(p, QRectF(dentro.left(), dentro.center().y(), dentro.width() - 90, dentro.height() / 2),
                  dif, 11.5, color=config.TEXTO_SECUNDARIO)
            texto(p, dentro, alli.strftime("%H:%M"), 24, QFont.Weight.Light, alin=_DERECHA,
                  display=True)
        p.end()
