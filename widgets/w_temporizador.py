"""Temporizador: anillo con el tiempo restante, duraciones rápidas y controles."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

import config
from services import temporizador as srv
from services.temporizador import formato
from widgets.boton_texto import BotonTexto
from widgets.dibujo import anillo, texto
from widgets.iconos import qcolor
from widgets.mosaico import Mosaico

_CENTRO = Qt.AlignmentFlag.AlignCenter


def estado_texto() -> str:
    t = srv.servicio()
    return {"activo": "En marcha", "pausado": "En pausa"}.get(t.estado, "Toca para empezar")


class MiniTemporizador(Mosaico):
    titulo = "Temporizador"
    icono = "temporizador"

    def __init__(self, parent=None, con_fondo=True):
        super().__init__(parent, con_fondo)
        srv.servicio().cambiado.connect(self.repintar)

    def pintar(self, p, r, escala):
        t = srv.servicio()
        lado = min(r.height() - 18 * escala, r.width())
        aro = QRectF(r.center().x() - lado / 2, r.top(), lado, lado)
        anillo(p, aro, t.fraccion(), qcolor(config.NARANJA), 5 * escala)
        texto(p, aro, formato(t.restante()) if t.estado != "parado" else "—", 14 * escala,
              QFont.Weight.DemiBold, alin=_CENTRO)
        texto(p, QRectF(r.left(), aro.bottom() + 2, r.width(), 16 * escala), estado_texto(),
              11 * escala, color=config.TEXTO_SECUNDARIO, alin=_CENTRO)


class _Anillo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(150, 150)
        srv.servicio().cambiado.connect(self.update)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = srv.servicio()
        r = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        anillo(p, r, t.fraccion(), qcolor(config.NARANJA), 9)
        texto(p, r.adjusted(0, -10, 0, -10), formato(t.restante()) if t.estado != "parado" else "0:00",
              30, QFont.Weight.Light, alin=_CENTRO, display=True)
        texto(p, r.adjusted(0, 44, 0, 0), estado_texto() if t.estado != "parado" else "", 12,
              color=config.TEXTO_SECUNDARIO, alin=_CENTRO)
        p.end()


class DetalleTemporizador(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        t = srv.servicio()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(24)
        lay.addWidget(_Anillo(), 0, Qt.AlignmentFlag.AlignVCenter)

        der = QVBoxLayout()
        der.setSpacing(10)
        der.addStretch(1)
        rejilla = QGridLayout()
        rejilla.setSpacing(8)
        for i, minutos in enumerate(config.TEMPORIZADOR_RAPIDOS):
            etiqueta = f"{minutos // 60} h" if minutos >= 60 and minutos % 60 == 0 else f"{minutos} min"
            b = BotonTexto(etiqueta)
            b.clicked.connect(lambda _=False, m=minutos: t.iniciar(m * 60))
            rejilla.addWidget(b, i // 3, i % 3)
        der.addLayout(rejilla)
        controles = QHBoxLayout()
        controles.setSpacing(8)
        self.b_pausa = BotonTexto("Pausar", "pausa", destacado=True)
        self.b_mas = BotonTexto("+1 min", "anadir")
        self.b_cancelar = BotonTexto("Cancelar", "cerrar")
        self.b_pausa.clicked.connect(self._pausa)
        self.b_mas.clicked.connect(lambda: t.sumar(60))
        self.b_cancelar.clicked.connect(t.cancelar)
        for b in (self.b_pausa, self.b_mas, self.b_cancelar):
            controles.addWidget(b)
        der.addLayout(controles)
        der.addStretch(1)
        lay.addLayout(der, 1)
        t.cambiado.connect(self._estado)
        self._estado()

    def _pausa(self) -> None:
        t = srv.servicio()
        t.pausar() if t.estado == "activo" else t.reanudar()

    def _estado(self) -> None:
        t = srv.servicio()
        activo = t.estado != "parado"
        self.b_pausa.setEnabled(activo)
        self.b_cancelar.setEnabled(activo)
        pausado = t.estado == "pausado"
        self.b_pausa.setText("Seguir" if pausado else "Pausar")
        self.b_pausa.set_glifo("reproducir" if pausado else "pausa")
