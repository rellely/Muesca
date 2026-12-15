"""
Contenido del notch ABIERTO (tarjeta). Dos páginas:
  - Reloj: hora grande, fecha y batería (cuando no suena nada).
  - Música: cabecera pequeña (app, hora y batería) + sección de música.
"""
from datetime import datetime

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QStackedLayout, QVBoxLayout, QWidget

import config
from notch.seccion_musica import SeccionMusica
from services.bateria import EstadoBateria
from services.musica import EstadoMusica
from widgets import fuentes
from widgets.iconos import pintar_bateria, qcolor
from widgets.separador import Separador
from widgets.texto import TextoRecortado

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


class EstadoMini(QWidget):
    """Hora y batería en pequeño, para la cabecera de la página de música."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hora = ""
        self._bateria: EstadoBateria | None = None
        self.setFixedHeight(18)

    def set_datos(self, hora: str, bateria: EstadoBateria | None) -> None:
        self._hora, self._bateria = hora, bateria
        self.updateGeometry()
        self.update()

    def _fuente(self) -> QFont:
        return fuentes.fuente(12, QFont.Weight.Medium)

    def sizeHint(self):
        fm = QFontMetricsF(self._fuente())
        w = fm.horizontalAdvance(self._hora)
        if self._bateria is not None:
            w += 10 + 20 + 4 + fm.horizontalAdvance(f"{self._bateria.porcentaje}%")
        return QSize(round(w) + 2, 18)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(self._fuente())
        p.setPen(qcolor(config.TEXTO_SECUNDARIO))
        fm = QFontMetricsF(self._fuente())
        x = float(self.width())
        if self._bateria is not None:
            texto = f"{self._bateria.porcentaje}%"
            w = fm.horizontalAdvance(texto)
            p.drawText(QRectF(x - w, 0, w + 1, 18), Qt.AlignmentFlag.AlignVCenter, texto)
            x -= w + 4
            pintar_bateria(p, QRectF(x - 20, 4, 20, 10), self._bateria.porcentaje,
                           self._bateria.cargando, 0.8)
            x -= 20 + 10
        w = fm.horizontalAdvance(self._hora)
        p.drawText(QRectF(x - w, 0, w + 1, 18), Qt.AlignmentFlag.AlignVCenter, self._hora)
        p.end()


class TarjetaContenido(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._pila = QStackedLayout(self)

        m = config.TARJETA_MARGEN
        # ---- Página 1: reloj
        reloj = QWidget()
        raiz = QVBoxLayout(reloj)
        raiz.setContentsMargins(m + 4, m - 6, m + 4, m)
        raiz.setSpacing(12)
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
        raiz.addWidget(_etiqueta("No se está reproduciendo nada.", fuentes.fuente(12.5),
                                 config.TEXTO_SECUNDARIO))
        raiz.addStretch(1)
        self._pila.addWidget(reloj)

        # ---- Página 2: música
        pagina = QWidget()
        raiz = QVBoxLayout(pagina)
        raiz.setContentsMargins(m + 2, 12, m + 2, m - 4)
        raiz.setSpacing(12)
        cab = QHBoxLayout()
        cab.setSpacing(8)
        self.lbl_app = TextoRecortado(fuentes.fuente(12, QFont.Weight.Medium), config.TEXTO_SECUNDARIO)
        self.mini = EstadoMini()
        cab.addWidget(self.lbl_app, 1)
        cab.addWidget(self.mini)
        raiz.addLayout(cab)
        self.musica = SeccionMusica()
        raiz.addWidget(self.musica)
        raiz.addStretch(1)
        self._pila.addWidget(pagina)

        self._ahora = datetime.now()
        self._bateria: EstadoBateria | None = None

    def actualizar(self, ahora: datetime, bateria: EstadoBateria | None) -> None:
        self._ahora, self._bateria = ahora, bateria
        self.lbl_hora.setText(ahora.strftime("%H:%M"))
        self.lbl_fecha.setText(fecha_larga(ahora).capitalize())
        self.bateria.set_estado(bateria)
        self.mini.set_datos(ahora.strftime("%H:%M"), bateria)

    def set_musica(self, estado: EstadoMusica | None) -> None:
        if estado is None:
            self._pila.setCurrentIndex(0)
            return
        self.lbl_app.set_texto(estado.app)
        self.musica.set_estado(estado)
        self._pila.setCurrentIndex(1)
