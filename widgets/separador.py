"""Separador fino de 1 px en gris oscuro."""
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

import config
from widgets.iconos import qcolor


class Separador(QWidget):
    def __init__(self, parent=None, vertical: bool = False):
        super().__init__(parent)
        self._vertical = vertical
        if vertical:
            self.setFixedWidth(1)
            self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        else:
            self.setFixedHeight(1)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), qcolor(config.SEPARADOR))
        p.end()
