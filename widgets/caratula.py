"""Carátula con esquinas redondeadas (o un hueco con una nota si no hay)."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget

from widgets.iconos import pintar_glifo


class Caratula(QWidget):
    def __init__(self, lado: int = 76, radio: float = 12, parent=None):
        super().__init__(parent)
        self.setFixedSize(lado, lado)
        self._radio = radio
        self._imagen: QImage | None = None

    def set_imagen(self, imagen: QImage | None) -> None:
        if imagen is not None and imagen.isNull():
            imagen = None
        if imagen is not None:
            # Recorte cuadrado centrado y escalado al tamaño en píxeles físicos
            lado = min(imagen.width(), imagen.height())
            imagen = imagen.copy((imagen.width() - lado) // 2, (imagen.height() - lado) // 2,
                                 lado, lado)
            fis = round(self.width() * self.devicePixelRatioF())
            imagen = imagen.scaled(fis, fis, Qt.AspectRatioMode.IgnoreAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
        self._imagen = imagen
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        forma = QPainterPath()
        forma.addRoundedRect(rect, self._radio, self._radio)
        if self._imagen is not None:
            p.setClipPath(forma)
            p.drawImage(rect, self._imagen)
        else:
            p.fillPath(forma, QColor(255, 255, 255, 22))
            pintar_glifo(p, rect, "musica", QColor(255, 255, 255, 140), self.width() * 0.36)
        p.end()
