"""
Contenido del notch ABIERTO (tarjeta).

Fase 1: reloj grande, fecha y batería. En las siguientes fases aquí se
añadirán la música, los widgets, el portapapeles, etc.
"""
from datetime import datetime

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

import config
from services.bateria import EstadoBateria
from widgets import fuentes
from widgets.iconos import pintar_bateria, qcolor
from widgets.separador import Separador

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def fecha_larga(d: datetime) -> str:
    """'martes, 15 de diciembre' sin depender del idioma del sistema."""
    return f"{DIAS[d.weekday()]}, {d.day} de {MESES[d.month - 1]}"


def _etiqueta(texto: str, fuente: QFont, rgba) -> QLabel:
    lbl = QLabel(texto)
    lbl.setFont(fuente)
    r, g, b, a = rgba
    lbl.setStyleSheet(f"color: rgba({r},{g},{b},{a}); background: transparent;")
    return lbl


class BateriaGrande(QWidget):
    """Icono de batería grande con porcentaje y estado."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._estado: EstadoBateria | None = None

    def sizeHint(self):
        return QSize(130, 52)

    def set_estado(self, estado: EstadoBateria | None) -> None:
        self._estado = estado
        self.setVisible(estado is not None)  # en sobremesa no hay batería
        self.update()

    def paintEvent(self, _):
        if self._estado is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        w = self.width()
        pintar_bateria(p, QRectF(w - 36, 8, 36, 17), self._estado.porcentaje, self._estado.cargando)
        p.setFont(fuentes.fuente(20, QFont.Weight.DemiBold, display=True))
        p.setPen(qcolor(config.TEXTO))
        p.drawText(QRectF(0, 0, w - 44, 33),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   f"{self._estado.porcentaje}%")
        p.setFont(fuentes.fuente(12))
        p.setPen(qcolor(config.TEXTO_SECUNDARIO))
        texto = "Cargando" if self._estado.cargando else "Con batería"
        p.drawText(QRectF(0, 33, w, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, texto)
        p.end()


class TarjetaContenido(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        m = config.TARJETA_MARGEN
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(m + 4, m - 6, m + 4, m)
        raiz.setSpacing(12)

        # Cabecera: hora y fecha a la izquierda, batería a la derecha
        cabecera = QHBoxLayout()
        cabecera.setSpacing(16)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.lbl_hora = _etiqueta("--:--", fuentes.fuente(46, QFont.Weight.Light, display=True),
                                  config.TEXTO)
        self.lbl_fecha = _etiqueta("", fuentes.fuente(14), config.TEXTO_SECUNDARIO)
        col.addWidget(self.lbl_hora)
        col.addWidget(self.lbl_fecha)
        cabecera.addLayout(col)
        cabecera.addStretch(1)
        self.bateria = BateriaGrande()
        cabecera.addWidget(self.bateria, 0, Qt.AlignmentFlag.AlignVCenter)
        raiz.addLayout(cabecera)

        raiz.addWidget(Separador())

        self.lbl_pie = _etiqueta("Música, widgets y controles llegarán en las próximas fases.",
                                 fuentes.fuente(12.5), config.TEXTO_SECUNDARIO)
        raiz.addWidget(self.lbl_pie)
        raiz.addStretch(1)

    def actualizar(self, ahora: datetime, bateria: EstadoBateria | None) -> None:
        self.lbl_hora.setText(ahora.strftime("%H:%M"))
        self.lbl_fecha.setText(fecha_larga(ahora).capitalize())
        self.bateria.set_estado(bateria)
