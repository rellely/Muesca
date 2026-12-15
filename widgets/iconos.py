"""
Iconos lineales sencillos.

- Glifos de Segoe Fluent Icons / MDL2 Assets (mismos códigos en ambas).
- La batería se dibuja a mano para controlar el nivel, el color y el rayo.
Si no hay fuente de iconos (p. ej. probando fuera de Windows) se dibuja
un punto de color como sustituto.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

import config
from widgets import fuentes

GLIFOS = {
    "musica": "",        # Audio
    "temporizador": "",  # Stopwatch
    "mic_off": "",       # MicOff
    "microfono": "",
    "volumen": "",
    "brillo": "",
    "wifi": "",
    "bluetooth": "",
    "reproducir": "",
    "pausa": "",
    "anterior": "",
    "siguiente": "",
}


def qcolor(rgba: tuple[int, int, int, int]) -> QColor:
    return QColor(*rgba)


def pintar_glifo(p: QPainter, rect: QRectF, nombre: str, color: QColor, px: float = 14) -> None:
    f = fuentes.fuente_iconos(px)
    p.save()
    if f is not None and nombre in GLIFOS:
        p.setFont(f)
        p.setPen(color)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, GLIFOS[nombre])
    else:
        r = min(rect.width(), rect.height()) * 0.22
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(rect.center(), r, r)
    p.restore()


def pintar_bateria(p: QPainter, rect: QRectF, porcentaje: int, cargando: bool,
                   opacidad: float = 1.0) -> None:
    """Batería horizontal: contorno fino, nivel relleno y rayo si carga."""
    p.save()
    p.setOpacity(p.opacity() * opacidad)
    tapa_w = max(1.5, rect.width() * 0.07)
    cuerpo = QRectF(rect.left(), rect.top(), rect.width() - tapa_w - 1, rect.height())
    radio = rect.height() * 0.32

    # Contorno
    p.setPen(QPen(QColor(255, 255, 255, 120), 1.1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(cuerpo.adjusted(0.55, 0.55, -0.55, -0.55), radio, radio)

    # Tapa (polo positivo)
    tapa = QRectF(cuerpo.right() + 1, rect.center().y() - rect.height() * 0.2,
                  tapa_w, rect.height() * 0.4)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 120))
    p.drawRoundedRect(tapa, tapa_w * 0.5, tapa_w * 0.5)

    # Nivel
    if cargando:
        color = qcolor(config.VERDE)
    elif porcentaje <= 20:
        color = qcolor(config.ROJO)
    else:
        color = QColor(255, 255, 255)
    interior = cuerpo.adjusted(2, 2, -2, -2)
    nivel = QRectF(interior)
    nivel.setWidth(max(interior.height() * 0.5, interior.width() * max(0, min(porcentaje, 100)) / 100))
    p.setBrush(color)
    r_int = max(0.5, radio - 2)
    p.drawRoundedRect(nivel, r_int, r_int)

    # Rayo de carga, recortado en negro sobre el nivel
    if cargando:
        c = cuerpo.center()
        h = cuerpo.height() * 0.78
        w = h * 0.55
        rayo = QPainterPath()
        rayo.moveTo(c + QPointF(w * 0.15, -h / 2))
        rayo.lineTo(c + QPointF(-w / 2, h * 0.08))
        rayo.lineTo(c + QPointF(-w * 0.02, h * 0.08))
        rayo.lineTo(c + QPointF(-w * 0.15, h / 2))
        rayo.lineTo(c + QPointF(w / 2, -h * 0.08))
        rayo.lineTo(c + QPointF(w * 0.02, -h * 0.08))
        rayo.closeSubpath()
        p.setPen(QPen(QColor(0, 0, 0, 200), 0.8))
        p.setBrush(QColor(255, 255, 255))
        p.drawPath(rayo)
    p.restore()
