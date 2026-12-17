"""
Contenido del notch CERRADO (pastilla): hora a la izquierda; indicadores
activos y batería a la derecha. Se pinta directamente con QPainter.
"""
from dataclasses import dataclass, field

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QImage, QPainter, QPainterPath

import config
from services.bateria import EstadoBateria
from widgets import fuentes
from widgets.iconos import pintar_bateria, pintar_glifo, qcolor

# Orden y color de los indicadores que puede mostrar la pastilla.
# Las fases 2 (música), 3 (temporizador) y 5 (micrófono) los activarán.
INDICADORES = {
    "musica": config.ROSA,
    "temporizador": config.NARANJA,
    "concentracion": (150, 148, 255, 255),
    "llamada": config.VERDE,      # micrófono en uso (con contador)
    "mic_off": config.ROJO,       # micrófono silenciado
}

ICONO = 16          # lado del hueco de cada indicador
HUECO = 8           # separación entre elementos
BATERIA_W, BATERIA_H = 22, 11
CARATULA = 20       # lado de la miniatura de la canción


@dataclass
class EstadoPastilla:
    hora: str = "--:--"
    bateria: EstadoBateria | None = None
    indicadores: set[str] = field(default_factory=set)
    textos: dict[str, str] = field(default_factory=dict)  # p. ej. {"temporizador": "4:59"}
    caratula: QImage | None = None  # miniatura de la canción (junto a la nota musical)


def _fuente_hora() -> QFont:
    return fuentes.fuente(13, QFont.Weight.DemiBold)


def _fuente_bateria() -> QFont:
    return fuentes.fuente(12, QFont.Weight.Medium)


def _texto_bateria(b: EstadoBateria) -> str:
    return f"{b.porcentaje}%"


def _ancho_texto(estado: EstadoPastilla, nombre: str) -> float:
    """Ancho reservado para el texto de un indicador (fijo para que no baile)."""
    texto = estado.textos.get(nombre)
    if not texto:
        return 0.0
    modelo = "".join("0" if c.isdigit() else c for c in texto)
    return QFontMetricsF(_fuente_bateria()).horizontalAdvance(modelo) + 4


def _con_caratula(estado: EstadoPastilla) -> bool:
    return "musica" in estado.indicadores and estado.caratula is not None and not estado.caratula.isNull()


def _ancho_derecha(estado: EstadoPastilla) -> float:
    activos = [n for n in INDICADORES if n in estado.indicadores]
    ancho = len(activos) * (ICONO + HUECO) + sum(_ancho_texto(estado, n) for n in activos)
    if _con_caratula(estado):
        ancho += CARATULA + HUECO
    if estado.bateria is not None:
        ancho += BATERIA_W + 5 + QFontMetricsF(_fuente_bateria()).horizontalAdvance(
            _texto_bateria(estado.bateria))
    elif ancho:
        ancho -= HUECO
    return ancho


def ancho_necesario(estado: EstadoPastilla) -> float:
    """Ancho que necesita la pastilla para su contenido."""
    w_hora = QFontMetricsF(_fuente_hora()).horizontalAdvance("00:00")
    total = (2 * config.PASTILLA_PADDING + w_hora + config.PASTILLA_HUECO_CENTRAL
             + _ancho_derecha(estado))
    return max(config.PASTILLA_ANCHO_MIN, total)


def pintar_pastilla(p: QPainter, cuerpo: QRectF, estado: EstadoPastilla, opacidad: float) -> None:
    """Pinta el contenido dentro del cuerpo actual (altura de la pastilla)."""
    if opacidad <= 0.01:
        return
    p.save()
    p.setOpacity(opacidad)
    y0 = cuerpo.top()  # 0 colgando; unos píxeles más abajo en la isla dinámica
    fila = QRectF(cuerpo.left() + config.PASTILLA_PADDING, y0,
                  cuerpo.width() - 2 * config.PASTILLA_PADDING, config.PASTILLA_ALTO)

    # Hora
    p.setFont(_fuente_hora())
    p.setPen(qcolor(config.TEXTO))
    p.drawText(fila, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, estado.hora)

    # Derecha: se pinta de derecha a izquierda
    x = fila.right()
    cy = fila.center().y()
    if estado.bateria is not None:
        p.setFont(_fuente_bateria())
        texto = _texto_bateria(estado.bateria)
        w = QFontMetricsF(p.font()).horizontalAdvance(texto)
        p.setPen(qcolor(config.TEXTO))
        p.drawText(QRectF(x - w, y0, w + 1, config.PASTILLA_ALTO),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, texto)
        x -= w + 5
        pintar_bateria(p, QRectF(x - BATERIA_W, cy - BATERIA_H / 2, BATERIA_W, BATERIA_H),
                       estado.bateria.porcentaje, estado.bateria.cargando)
        x -= BATERIA_W + HUECO
    for nombre in reversed(list(INDICADORES)):
        if nombre in estado.indicadores:
            ancho_txt = _ancho_texto(estado, nombre)
            if ancho_txt:
                p.setFont(_fuente_bateria())
                p.setPen(qcolor(INDICADORES[nombre]))
                p.drawText(QRectF(x - ancho_txt, y0, ancho_txt, config.PASTILLA_ALTO),
                           Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                           estado.textos[nombre])
                x -= ancho_txt + 2
            pintar_glifo(p, QRectF(x - ICONO, cy - ICONO / 2, ICONO, ICONO), nombre,
                         qcolor(INDICADORES[nombre]), 14)
            x -= ICONO + HUECO
            if nombre == "musica" and _con_caratula(estado):
                # Carátula de la canción a la izquierda de la nota
                caja = QRectF(x - CARATULA, cy - CARATULA / 2, CARATULA, CARATULA)
                forma = QPainterPath()
                forma.addRoundedRect(caja, 5, 5)
                p.save()
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                p.setClipPath(forma)
                p.drawImage(caja, estado.caratula)
                p.restore()
                x -= CARATULA + HUECO
    p.restore()
