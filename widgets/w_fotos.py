"""Fotos de la carpeta Imágenes, cambiando cada 30 s."""
import os
from functools import lru_cache

from PySide6.QtCore import QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QImage, QImageReader, QLinearGradient, QPainter, QPainterPath
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

import config
from services import fotos as srv
from widgets.boton_icono import BotonIcono
from widgets.dibujo import texto


@lru_cache(maxsize=12)
def cargar(ruta: str, ancho: int, alto: int) -> QImage | None:
    """Lee la imagen ya reducida (rápido incluso con fotos enormes)."""
    lector = QImageReader(ruta)
    lector.setAutoTransform(True)  # respeta la orientación EXIF
    original = lector.size()
    if original.isValid() and original.width() > 0:
        escala = max(ancho / original.width(), alto / original.height())
        if escala < 1:
            lector.setScaledSize(QSize(max(1, round(original.width() * escala)),
                                       max(1, round(original.height() * escala))))
    img = lector.read()
    return None if img.isNull() else img


def pintar_foto(p: QPainter, r: QRectF, radio: float, dpr: float) -> bool:
    """Pinta la foto actual cubriendo r (recortada al centro). False si no hay foto."""
    ruta = srv.servicio().actual
    if not ruta:
        return False
    img = cargar(ruta, round(r.width() * dpr), round(r.height() * dpr))
    if img is None:
        return False
    escala = max(r.width() / img.width(), r.height() / img.height())
    w, h = img.width() * escala, img.height() * escala
    destino = QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h)
    forma = QPainterPath()
    forma.addRoundedRect(r, radio, radio)
    p.save()
    p.setClipPath(forma)
    p.drawImage(destino, img)
    p.restore()
    return True


class MiniFotos(QWidget):
    """Mosaico especial: la foto ocupa todo y el título va encima con una sombra."""
    abrir = Signal()

    def __init__(self, parent=None, con_fondo=True):
        super().__init__(parent)
        self.con_fondo = con_fondo
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        srv.servicio().cambiado.connect(self.update)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.abrir.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect())
        radio = 16 if self.con_fondo else 22
        if not pintar_foto(p, r, radio, self.devicePixelRatioF()):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 16))
            if self.con_fondo:
                p.drawRoundedRect(r, radio, radio)
            texto(p, r.adjusted(10, 20, -10, 0), "No hay fotos en Imágenes", 11.5,
                  color=config.TEXTO_SECUNDARIO, alin=Qt.AlignmentFlag.AlignCenter)
        else:
            # Degradado oscuro arriba para que se lea el título
            g = QLinearGradient(0, 0, 0, 34)
            g.setColorAt(0, QColor(0, 0, 0, 120))
            g.setColorAt(1, QColor(0, 0, 0, 0))
            forma = QPainterPath()
            forma.addRoundedRect(r, radio, radio)
            p.save()
            p.setClipPath(forma)
            p.fillRect(QRectF(0, 0, r.width(), 34), g)
            p.restore()
        texto(p, QRectF(12, 5, r.width() - 24, 18), "Fotos", 11, color=config.TEXTO)
        p.end()


class _Foto(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        srv.servicio().cambiado.connect(self.update)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect())
        if not pintar_foto(p, r, 14, self.devicePixelRatioF()):
            texto(p, r, f"Pon fotos en {srv.carpeta()} para verlas aquí", 13,
                  color=config.TEXTO_SECUNDARIO, alin=Qt.AlignmentFlag.AlignCenter)
        p.end()


class DetalleFotos(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.foto = _Foto()
        lay.addWidget(self.foto, 1)
        fila = QHBoxLayout()
        fila.setSpacing(4)
        b_ant = BotonIcono("anterior", 30, 13)
        b_sig = BotonIcono("siguiente", 30, 13)
        b_abrir = BotonIcono("carpeta", 30, 14)
        b_abrir.setToolTip("Abrir la foto")
        b_ant.clicked.connect(srv.servicio().anterior)
        b_sig.clicked.connect(srv.servicio().siguiente)
        b_abrir.clicked.connect(self._abrir)
        fila.addStretch(1)
        for b in (b_ant, b_abrir, b_sig):
            fila.addWidget(b)
        fila.addStretch(1)
        lay.addLayout(fila)

    def _abrir(self) -> None:
        ruta = srv.servicio().actual
        if ruta and os.path.exists(ruta):
            QDesktopServices.openUrl(QUrl.fromLocalFile(ruta))
