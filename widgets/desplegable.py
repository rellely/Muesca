"""Lista desplegable con el mismo estilo que los campos de texto y una flecha propia."""
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QComboBox

from widgets import estilos, fuentes
from widgets.iconos import pintar_glifo

ALTO_CAMPO = 32


class Desplegable(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFont(fuentes.fuente(12.5))
        self.setStyleSheet(estilos.CAMPO)
        self.setFixedHeight(ALTO_CAMPO)

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintar_glifo(p, QRectF(self.width() - 26, 0, 18, self.height()), "flecha_abajo",
                     QColor(255, 255, 255, 170), 10)
        p.end()
