"""Widget de clima (Open-Meteo)."""
from datetime import date

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

import config
from services import clima as srv
from widgets.dibujo import texto
from widgets.iconos import pintar_dibujado
from widgets.mosaico import Mosaico

_CENTRO = Qt.AlignmentFlag.AlignCenter
_DIAS_CORTOS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
BLANCO = QColor(255, 255, 255)


def icono(codigo: int, de_dia: bool = True) -> str:
    tipo = srv.tipo_icono(codigo)
    if not de_dia and tipo == "sol":
        return "luna"
    return tipo


class MiniClima(Mosaico):
    titulo = config.CLIMA_CIUDAD
    icono = "sol_nube"

    def __init__(self, parent=None, con_fondo=True):
        super().__init__(parent, con_fondo)
        srv.servicio().cambiado.connect(self.repintar)

    def pintar(self, p, r, escala):
        c = srv.servicio().clima
        if c is None:
            texto(p, r, "Sin datos aún", 12 * escala, color=config.TEXTO_SECUNDARIO)
            return
        lado = min(28 * escala, r.height() * 0.5)
        pintar_dibujado(p, QRectF(r.left(), r.top(), lado, lado), icono(c.codigo, c.es_de_dia), BLANCO)
        texto(p, QRectF(r.left() + lado + 6 * escala, r.top() - 2, r.width() - lado, lado + 4),
              f"{c.temperatura:.0f}°", 24 * escala, QFont.Weight.Light, display=True)
        resto = r.height() - lado
        texto(p, QRectF(r.left(), r.top() + lado + resto * 0.05, r.width(), resto * 0.47),
              srv.descripcion(c.codigo), 11.5 * escala, QFont.Weight.Medium)
        texto(p, QRectF(r.left(), r.top() + lado + resto * 0.5, r.width(), resto * 0.47),
              f"Máx. {c.maxima:.0f}°  Mín. {c.minima:.0f}°", 11 * escala, color=config.TEXTO_SECUNDARIO)


class DetalleClima(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        srv.servicio().cambiado.connect(self.update)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = srv.servicio().clima
        if c is None:
            texto(p, QRectF(self.rect()), "Sin datos del tiempo (¿hay conexión?)", 13,
                  color=config.TEXTO_SECUNDARIO, alin=_CENTRO)
            p.end()
            return
        w = self.width()
        # Actual
        pintar_dibujado(p, QRectF(0, 4, 50, 50), icono(c.codigo, c.es_de_dia), BLANCO)
        texto(p, QRectF(62, 0, 130, 58), f"{c.temperatura:.0f}°", 46, QFont.Weight.Light, display=True)
        texto(p, QRectF(170, 8, w - 170, 22), srv.descripcion(c.codigo), 15, QFont.Weight.DemiBold)
        texto(p, QRectF(170, 30, w - 170, 20),
              f"{config.CLIMA_CIUDAD} · Máx. {c.maxima:.0f}°  Mín. {c.minima:.0f}°", 12,
              color=config.TEXTO_SECUNDARIO)
        # Próximas horas
        y = 70
        n = max(1, len(c.horas))
        ancho = w / n
        for i, (hora, temp, cod, dia) in enumerate(c.horas):
            x = i * ancho
            texto(p, QRectF(x, y, ancho, 16), f"{hora} h", 11, color=config.TEXTO_SECUNDARIO, alin=_CENTRO)
            pintar_dibujado(p, QRectF(x + ancho / 2 - 11, y + 18, 22, 22), icono(cod, dia), BLANCO)
            texto(p, QRectF(x, y + 42, ancho, 18), f"{temp:.0f}°", 13, QFont.Weight.Medium, alin=_CENTRO)
        # Próximos días
        y = 140
        p.setPen(QColor(*config.SEPARADOR))
        p.drawLine(0, y - 6, w, y - 6)
        dias = c.dias[1:5]
        ancho = w / max(1, len(dias))
        for i, (fecha, maxi, mini, cod) in enumerate(dias):
            x = i * ancho
            dia = _DIAS_CORTOS[date.fromisoformat(fecha).weekday()]
            pintar_dibujado(p, QRectF(x + 6, y + 4, 22, 22), icono(cod), BLANCO)
            texto(p, QRectF(x + 34, y, ancho - 34, 16), dia.capitalize(), 12, QFont.Weight.Medium)
            texto(p, QRectF(x + 34, y + 16, ancho - 34, 16), f"{maxi:.0f}° / {mini:.0f}°", 11.5,
                  color=config.TEXTO_SECUNDARIO)
        p.end()
