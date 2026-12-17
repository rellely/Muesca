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
    "musica": "\uE8D6",        # Audio
    "temporizador": "\uE916",  # Stopwatch
    "mic_off": "\uEC54",       # MicOff
    "microfono": "\uE720",
    "volumen": "\uE767",
    "brillo": "\uE706",
    "wifi": "\uE701",
    "bluetooth": "\uE702",
    "reproducir": "\uE768",
    "pausa": "\uE769",
    "anterior": "\uE892",
    "siguiente": "\uE893",
    "inicio": "\uE80F",        # Home
    "widgets": "\uECA5",       # Tiles
    "calendario": "\uE787",
    "reloj": "\uE823",         # Recent
    "mundo": "\uE909",         # World
    "check": "\uE73E",
    "anadir": "\uE710",
    "borrar": "\uE74D",
    "fijar": "\uE718",
    "desfijar": "\uE77A",
    "atras": "\uE72B",
    "cerrar": "\uE711",
    "carpeta": "\uE8B7",
    "repetir": "\uE8EE",       # RepeatAll
    "flecha_abajo": "\uE70D",  # ChevronDown
    "flecha_arriba": "\uE70E",  # ChevronUp
    "flecha_derecha": "\uE76C",  # ChevronRight
    "auriculares": "\uE7F6",   # Headphone
    "camara": "\uE722",        # Camera
    "paleta": "\uE790",        # Color (paleta)
    "deslizadores": "\uE9E9",  # Equalizer (controles)
    "lista": "\uE8FD",         # BulletedList
    "ethernet": "\uE839",      # Ethernet
    "barra_tareas": "\uE75B",  # (ventana con barra abajo)
    "encendido": "\uE7E8",     # PowerButton
    "escritorio": "\uE7F4",    # TVMonitor
    "portapapeles": "\uE77F",  # Paste
    "copiar": "\uE8C8",        # Copy
    "texto": "\uE8D2",         # TextBulletListSquare... (párrafo)
    "documento": "\uE8A5",     # Document
    "silencio": "\uE74F",      # Mute
    "concentracion": "\uE708", # QuietHours (luna)
    "ajustes": "\uE713",
    "llamada": "\uE720",       # Microphone
    "notificacion": "\uEA8F",  # Ringer (campana)
}

# Iconos que se dibujan a mano (no hay glifo adecuado en la fuente)
DIBUJADOS = {"sol", "sol_nube", "nube", "lluvia", "nieve", "tormenta", "niebla", "luna",
             "foto", "chip", "bateria_icono"}


_contornos: dict[tuple[str, int], QPainterPath] = {}


def _contorno_glifo(glifo: str, fuente) -> QPainterPath:
    clave = (glifo, fuente.pixelSize())
    if clave not in _contornos:
        camino = QPainterPath()
        camino.addText(0, 0, fuente, glifo)
        _contornos[clave] = camino
    return _contornos[clave]


def qcolor(rgba: tuple[int, int, int, int]) -> QColor:
    return QColor(*rgba)


def pintar_glifo(p: QPainter, rect: QRectF, nombre: str, color: QColor, px: float = 14) -> None:
    if nombre in DIBUJADOS:
        lado = px * 1.15
        pintar_dibujado(p, QRectF(rect.center().x() - lado / 2, rect.center().y() - lado / 2,
                                  lado, lado), nombre, color)
        return
    f = fuentes.fuente_iconos(px)
    p.save()
    if f is not None and nombre in GLIFOS:
        # Centrar por el dibujo real del icono (no por la caja de la letra, que deja
        # los iconos de Segoe un poco desplazados)
        contorno = _contorno_glifo(GLIFOS[nombre], f)
        caja = contorno.boundingRect()
        p.translate(rect.center() - caja.center())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawPath(contorno)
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


def _nube(r: QRectF) -> QPainterPath:
    """Silueta de nube dentro de r."""
    w, h = r.width(), r.height()
    nube = QPainterPath()
    nube.setFillRule(Qt.FillRule.WindingFill)  # unir las formas superpuestas
    nube.addRoundedRect(QRectF(r.left(), r.top() + h * 0.45, w, h * 0.55), h * 0.27, h * 0.27)
    nube.addEllipse(QRectF(r.left() + w * 0.18, r.top() + h * 0.18, w * 0.45, h * 0.6))
    nube.addEllipse(QRectF(r.left() + w * 0.45, r.top(), w * 0.42, h * 0.75))
    return nube.simplified()


def pintar_dibujado(p: QPainter, r: QRectF, nombre: str, color: QColor) -> None:
    """Iconos lineales sencillos dibujados con trazos (escalan a cualquier tamaño)."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    grosor = max(1.2, r.width() / 14)
    pluma = QPen(color, grosor, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                 Qt.PenJoinStyle.RoundJoin)
    p.setPen(pluma)
    p.setBrush(Qt.BrushStyle.NoBrush)
    w, h = r.width(), r.height()
    amarillo = QColor(255, 204, 0)

    def sol(c: QPointF, radio: float, col: QColor):
        p.setPen(QPen(col, grosor, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(c, radio, radio)
        import math
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(c + QPointF(math.cos(a), math.sin(a)) * radio * 1.45,
                       c + QPointF(math.cos(a), math.sin(a)) * radio * 1.9)
        p.setPen(pluma)

    if nombre == "sol":
        sol(r.center(), w * 0.22, amarillo)
    elif nombre == "luna":
        luna = QPainterPath()
        luna.addEllipse(QRectF(r.left() + w * 0.15, r.top() + h * 0.15, w * 0.7, h * 0.7))
        corte = QPainterPath()
        corte.addEllipse(QRectF(r.left() + w * 0.38, r.top() + h * 0.02, w * 0.62, h * 0.62))
        p.drawPath(luna.subtracted(corte))
    elif nombre == "sol_nube":
        sol(QPointF(r.left() + w * 0.36, r.top() + h * 0.34), w * 0.15, amarillo)
        nube = _nube(QRectF(r.left() + w * 0.22, r.top() + h * 0.38, w * 0.74, h * 0.5))
        p.setBrush(QColor(20, 20, 22))
        p.drawPath(nube)
    elif nombre in ("nube", "lluvia", "nieve", "tormenta"):
        alto_nube = 0.62 if nombre == "nube" else 0.5
        p.drawPath(_nube(QRectF(r.left() + w * 0.08, r.top() + h * 0.14, w * 0.84, h * alto_nube)))
        base = r.top() + h * (0.14 + alto_nube) + grosor
        if nombre == "lluvia":
            p.setPen(QPen(QColor(100, 180, 255), grosor, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for x in (0.3, 0.5, 0.7):
                p.drawLine(QPointF(r.left() + w * x, base + h * 0.06),
                           QPointF(r.left() + w * (x - 0.06), base + h * 0.24))
        elif nombre == "nieve":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            for x, y in ((0.3, 0.1), (0.5, 0.2), (0.7, 0.1)):
                p.drawEllipse(QPointF(r.left() + w * x, base + h * y), grosor * 0.9, grosor * 0.9)
        elif nombre == "tormenta":
            rayo = QPainterPath()
            rayo.moveTo(r.left() + w * 0.55, base)
            rayo.lineTo(r.left() + w * 0.42, base + h * 0.16)
            rayo.lineTo(r.left() + w * 0.56, base + h * 0.16)
            rayo.lineTo(r.left() + w * 0.46, base + h * 0.32)
            p.setPen(QPen(amarillo, grosor, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawPath(rayo)
    elif nombre == "niebla":
        for i, (x0, x1) in enumerate(((0.12, 0.88), (0.2, 0.8), (0.12, 0.7), (0.3, 0.88))):
            y = r.top() + h * (0.25 + i * 0.17)
            p.drawLine(QPointF(r.left() + w * x0, y), QPointF(r.left() + w * x1, y))
    elif nombre == "foto":
        marco = QRectF(r.left() + w * 0.08, r.top() + h * 0.18, w * 0.84, h * 0.64)
        p.drawRoundedRect(marco, w * 0.1, w * 0.1)
        monte = QPainterPath()
        monte.moveTo(marco.left() + w * 0.06, marco.bottom() - h * 0.06)
        monte.lineTo(marco.left() + w * 0.3, marco.center().y())
        monte.lineTo(marco.left() + w * 0.5, marco.bottom() - h * 0.16)
        monte.lineTo(marco.left() + w * 0.62, marco.bottom() - h * 0.26)
        monte.lineTo(marco.right() - w * 0.06, marco.bottom() - h * 0.06)
        p.drawPath(monte)
        p.drawEllipse(QPointF(marco.right() - w * 0.2, marco.top() + h * 0.16), w * 0.06, w * 0.06)
    elif nombre == "chip":
        cuerpo = QRectF(r.left() + w * 0.22, r.top() + h * 0.22, w * 0.56, h * 0.56)
        p.drawRoundedRect(cuerpo, w * 0.08, w * 0.08)
        p.drawRect(cuerpo.adjusted(w * 0.16, h * 0.16, -w * 0.16, -h * 0.16))
        for t in (0.36, 0.5, 0.64):
            p.drawLine(QPointF(r.left() + w * t, r.top() + h * 0.08), QPointF(r.left() + w * t, cuerpo.top()))
            p.drawLine(QPointF(r.left() + w * t, cuerpo.bottom()), QPointF(r.left() + w * t, r.bottom() - h * 0.08))
            p.drawLine(QPointF(r.left() + w * 0.08, r.top() + h * t), QPointF(cuerpo.left(), r.top() + h * t))
            p.drawLine(QPointF(cuerpo.right(), r.top() + h * t), QPointF(r.right() - w * 0.08, r.top() + h * t))
    elif nombre == "bateria_icono":
        p.restore()
        pintar_bateria(p, QRectF(r.left(), r.center().y() - h * 0.25, w, h * 0.5), 70, False)
        return
    p.restore()
