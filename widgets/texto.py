"""Etiqueta de una línea que se recorta con '…' si no cabe."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget


class TextoRecortado(QWidget):
    def __init__(self, fuente: QFont, rgba, texto: str = "", parent=None,
                 alineacion=Qt.AlignmentFlag.AlignLeft):
        super().__init__(parent)
        self._texto = texto
        self._color = QColor(*rgba)
        self._alineacion = alineacion
        self.setFont(fuente)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(round(QFontMetricsF(fuente).height()) + 2)

    def set_texto(self, texto: str) -> None:
        if texto != self._texto:
            self._texto = texto
            self.setToolTip(texto)
            self.update()

    def texto(self) -> str:
        return self._texto

    def sizeHint(self):
        return QSize(round(QFontMetricsF(self.font()).horizontalAdvance(self._texto)) + 2,
                     self.height())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setPen(self._color)
        fm = QFontMetricsF(self.font())
        visible = fm.elidedText(self._texto, Qt.TextElideMode.ElideRight, self.width())
        p.drawText(self.rect(), self._alineacion | Qt.AlignmentFlag.AlignVCenter, visible)
        p.end()
