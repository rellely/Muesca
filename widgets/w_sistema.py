"""Widget de sistema: uso de CPU, GPU y RAM."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QWidget

import config
from services import sistema as srv
from widgets.dibujo import barra, color_uso, duracion_legible, texto
from widgets.mosaico import Mosaico

_DERECHA = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


def filas():
    u = srv.servicio().uso
    return [("CPU", u.cpu), ("GPU", u.gpu), ("RAM", u.ram)]


def _valor(v) -> str:
    return "—" if v is None else f"{v:.0f}%"


class MiniSistema(Mosaico):
    titulo = "Sistema"
    icono = "chip"

    def __init__(self, parent=None, con_fondo=True):
        super().__init__(parent, con_fondo)
        srv.servicio().cambiado.connect(self.repintar)

    def pintar(self, p, r, escala):
        alto = r.height() / 3
        for i, (nombre, valor) in enumerate(filas()):
            fila = QRectF(r.left(), r.top() + i * alto, r.width(), alto)
            texto(p, QRectF(fila.left(), fila.top(), 34 * escala, alto), nombre, 11 * escala,
                  QFont.Weight.Medium, config.TEXTO_SECUNDARIO)
            texto(p, fila, _valor(valor), 11.5 * escala, QFont.Weight.DemiBold, alin=_DERECHA)
            f = (valor or 0) / 100
            barra(p, QRectF(fila.left() + 34 * escala, fila.center().y() - 2.5 * escala,
                            fila.width() - 72 * escala, 5 * escala), f, color_uso(f))


class DetalleSistema(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        srv.servicio().cambiado.connect(self.update)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        u = srv.servicio().uso
        extra = {"CPU": "Procesador", "GPU": "Gráfica" if u.gpu is not None else "Gráfica (no disponible)",
                 "RAM": f"Memoria · {u.ram_usada_gb:.1f} de {u.ram_total_gb:.0f} GB".replace(".", ",")}
        y = 6.0
        for nombre, valor in filas():
            texto(p, QRectF(0, y, 300, 20), extra[nombre], 13, QFont.Weight.Medium)
            texto(p, QRectF(0, y, self.width(), 20), _valor(valor), 15, QFont.Weight.DemiBold, alin=_DERECHA)
            f = (valor or 0) / 100
            barra(p, QRectF(0, y + 26, self.width(), 8), f, color_uso(f))
            y += 52
        texto(p, QRectF(0, y, self.width(), 18), f"Encendido desde hace {duracion_legible(u.encendido_s)}",
              12, color=config.TEXTO_SECUNDARIO)
        p.end()
