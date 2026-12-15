"""Widget de reloj: analógico en miniatura; analógico grande con fecha en detalle."""
from datetime import datetime

from PySide6.QtCore import QRectF, QTimer
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QWidget

import config
from widgets.dibujo import reloj_analogico, texto
from widgets.mosaico import Mosaico

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


class MiniReloj(Mosaico):
    titulo = "Reloj"
    icono = "reloj"
    refresco_ms = 1000

    def pintar(self, p, r, escala):
        reloj_analogico(p, r, datetime.now())


class DetalleReloj(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self.update)
        self._reloj.start(1000)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ahora = datetime.now()
        lado = min(self.height(), 170)
        reloj_analogico(p, QRectF(0, (self.height() - lado) / 2, lado, lado), ahora)
        x = lado + 28
        w = self.width() - x
        y = (self.height() - 130) / 2
        texto(p, QRectF(x, y, w, 56), ahora.strftime("%H:%M"), 48, QFont.Weight.Light,
              display=True)
        texto(p, QRectF(x + 2, y + 56, w, 22), f":{ahora.second:02d} segundos", 13,
              color=config.TEXTO_SECUNDARIO)
        fecha = f"{DIAS[ahora.weekday()].capitalize()}, {ahora.day} de {MESES[ahora.month - 1]}"
        texto(p, QRectF(x + 2, y + 86, w, 22), fecha, 15, QFont.Weight.Medium)
        semana = ahora.isocalendar().week
        dia_anio = ahora.timetuple().tm_yday
        texto(p, QRectF(x + 2, y + 108, w, 20), f"Semana {semana} · día {dia_anio} del año", 12,
              color=config.TEXTO_SECUNDARIO)
        p.end()
