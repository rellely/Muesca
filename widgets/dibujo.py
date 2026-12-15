"""Funciones de dibujo comunes a los widgets: anillos, barras, texto, reloj analógico."""
import math
from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen

import config
from widgets import fuentes
from widgets.iconos import qcolor

BLANCO = QColor(255, 255, 255)


def texto(p: QPainter, rect: QRectF, cadena: str, px: float, peso=QFont.Weight.Normal,
          color: QColor | tuple = config.TEXTO, alin=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
          display: bool = False, recortar: bool = True) -> None:
    f = fuentes.fuente(px, peso, display)
    p.setFont(f)
    p.setPen(color if isinstance(color, QColor) else qcolor(color))
    if recortar:
        cadena = p.fontMetrics().elidedText(cadena, Qt.TextElideMode.ElideRight, int(rect.width()) + 1)
    p.drawText(rect, alin, cadena)


def anillo(p: QPainter, rect: QRectF, fraccion: float, color: QColor, grosor: float) -> None:
    """Anillo de progreso que empieza arriba y avanza en sentido horario."""
    r = rect.adjusted(grosor / 2, grosor / 2, -grosor / 2, -grosor / 2)
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 38), grosor, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawEllipse(r)
    fraccion = max(0.0, min(1.0, fraccion))
    if fraccion > 0:
        p.setPen(QPen(color, grosor, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(r, 90 * 16, round(-fraccion * 360 * 16))
    p.restore()


def barra(p: QPainter, rect: QRectF, fraccion: float, color: QColor) -> None:
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    radio = rect.height() / 2
    p.setBrush(QColor(255, 255, 255, 38))
    p.drawRoundedRect(rect, radio, radio)
    fraccion = max(0.0, min(1.0, fraccion))
    if fraccion > 0:
        hecho = QRectF(rect)
        hecho.setWidth(max(rect.height(), rect.width() * fraccion))
        p.setBrush(color)
        p.drawRoundedRect(hecho, radio, radio)
    p.restore()


def color_uso(fraccion: float) -> QColor:
    """Verde < 60 %, naranja < 85 %, rojo a partir de ahí."""
    if fraccion < 0.6:
        return qcolor(config.VERDE)
    if fraccion < 0.85:
        return qcolor(config.NARANJA)
    return qcolor(config.ROJO)


def reloj_analogico(p: QPainter, rect: QRectF, ahora: datetime, segundero: bool = True) -> None:
    lado = min(rect.width(), rect.height())
    c = rect.center()
    radio = lado / 2
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 16))
    p.drawEllipse(c, radio, radio)
    # Marcas de las horas
    for i in range(12):
        a = i * math.pi / 6
        largo = 0.14 if i % 3 == 0 else 0.08
        p.setPen(QPen(QColor(255, 255, 255, 200 if i % 3 == 0 else 110),
                      max(1.0, lado / (60 if i % 3 else 45)), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        d = QPointF(math.sin(a), -math.cos(a))
        p.drawLine(c + d * radio * 0.86, c + d * radio * (0.86 - largo))

    def aguja(angulo: float, largo: float, grosor: float, color: QColor, cola: float = 0.0):
        d = QPointF(math.sin(angulo), -math.cos(angulo))
        p.setPen(QPen(color, grosor, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(c - d * radio * cola, c + d * radio * largo)

    seg = ahora.second + ahora.microsecond / 1e6
    minutos = ahora.minute + seg / 60
    horas = (ahora.hour % 12) + minutos / 60
    aguja(horas * math.pi / 6, 0.5, max(2.0, lado / 26), BLANCO)
    aguja(minutos * math.pi / 30, 0.74, max(1.6, lado / 36), BLANCO)
    if segundero:
        aguja(seg * math.pi / 30, 0.8, max(1.0, lado / 90), qcolor(config.NARANJA), 0.15)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(qcolor(config.NARANJA) if segundero else BLANCO)
    p.drawEllipse(c, lado / 40 + 1, lado / 40 + 1)
    p.restore()


def duracion_legible(segundos: float) -> str:
    """'3 h 12 min', '45 min', '2 días 3 h'."""
    m = int(segundos // 60)
    d, m = divmod(m, 60 * 24)
    h, m = divmod(m, 60)
    if d:
        return f"{d} día{'s' if d > 1 else ''} {h} h"
    if h:
        return f"{h} h {m} min"
    return f"{m} min"
