"""
Sección de música de la tarjeta: carátula, título, artista, controles y
barra de progreso arrastrable.

    ┌──────┐  Título de la canción
    │ arte │  Artista
    └──────┘  ⏮  ⏯  ⏭
    1:23 ━━━━━━━━━━●─────────────── -2:10
"""
import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QImage
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

import config
from services.musica import EstadoMusica
from widgets import fuentes
from widgets.barra_progreso import BarraProgreso
from widgets.boton_icono import BotonIcono
from widgets.caratula import Caratula
from widgets.texto import TextoRecortado


def formato_tiempo(segundos: float) -> str:
    s = max(0, int(segundos))
    h, resto = divmod(s, 3600)
    m, s = divmod(resto, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class SeccionMusica(QWidget):
    anterior = Signal()
    play_pausa = Signal()
    siguiente = Signal()
    buscar = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._estado: EstadoMusica | None = None
        self._clave_caratula = None

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(12)

        # Fila superior: carátula + textos y controles
        fila = QHBoxLayout()
        fila.setSpacing(14)
        self.caratula = Caratula(88, 14)
        fila.addWidget(self.caratula)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.app = TextoRecortado(fuentes.fuente(11.5, QFont.Weight.Medium), config.TEXTO_SECUNDARIO)
        col.addWidget(self.app)
        self.titulo = TextoRecortado(fuentes.fuente(16, QFont.Weight.DemiBold), config.TEXTO)
        self.artista = TextoRecortado(fuentes.fuente(13), config.TEXTO_SECUNDARIO)
        col.addWidget(self.titulo)
        col.addWidget(self.artista)
        col.addStretch(1)
        controles = QHBoxLayout()
        controles.setSpacing(4)
        controles.setContentsMargins(-6, 0, 0, 0)  # alinear el primer icono con el texto
        self.b_anterior = BotonIcono("anterior", 34, 15)
        self.b_play = BotonIcono("reproducir", 38, 20)
        self.b_siguiente = BotonIcono("siguiente", 34, 15)
        for b in (self.b_anterior, self.b_play, self.b_siguiente):
            controles.addWidget(b)
        controles.addStretch(1)
        col.addLayout(controles)
        fila.addLayout(col, 1)
        raiz.addLayout(fila)

        # Barra de progreso con tiempos
        progreso = QHBoxLayout()
        progreso.setSpacing(8)
        f_tiempo = fuentes.fuente(11, QFont.Weight.Medium)
        self.t_actual = TextoRecortado(f_tiempo, config.TEXTO_SECUNDARIO, "0:00",
                                       alineacion=Qt.AlignmentFlag.AlignRight)
        self.t_resto = TextoRecortado(f_tiempo, config.TEXTO_SECUNDARIO, "0:00")
        for t in (self.t_actual, self.t_resto):
            t.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            t.setFixedWidth(40)
        self.barra = BarraProgreso()
        progreso.addWidget(self.t_actual)
        progreso.addWidget(self.barra, 1)
        progreso.addWidget(self.t_resto)
        self.fila_progreso = QWidget()
        self.fila_progreso.setLayout(progreso)
        progreso.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.fila_progreso)

        self.b_anterior.clicked.connect(self.anterior)
        self.b_siguiente.clicked.connect(self.siguiente)
        self.b_play.clicked.connect(self._al_play)
        self.barra.buscar.connect(self._al_buscar)
        self.barra.arrastre.connect(lambda s: self._pintar_tiempos(s))

        # Refresco suave de la posición (solo mientras se ve)
        self._reloj = QTimer(self)
        self._reloj.setInterval(250)
        self._reloj.timeout.connect(self._refrescar_posicion)

    # ----------------------------------------------------------------- datos
    def set_estado(self, estado: EstadoMusica) -> None:
        self._estado = estado
        self.app.set_texto(estado.app)
        self.titulo.set_texto(estado.titulo)
        self.artista.set_texto(estado.artista or estado.album or estado.app)
        self.b_play.set_glifo("pausa" if estado.reproduciendo else "reproducir")
        self.b_anterior.setEnabled(estado.puede_anterior)
        self.b_siguiente.setEnabled(estado.puede_siguiente)
        self.fila_progreso.setVisible(estado.duracion > 0)
        clave = (estado.clave, estado.caratula is not None)
        if clave != self._clave_caratula:
            self._clave_caratula = clave
            self.caratula.set_imagen(QImage.fromData(estado.caratula) if estado.caratula else None)
        self._refrescar_posicion()

    def _refrescar_posicion(self) -> None:
        e = self._estado
        if e is None or self.barra.arrastrando:
            return
        pos = e.posicion_actual()
        self.barra.set_valores(pos, e.duracion, e.puede_buscar, e.reproduciendo)
        self._pintar_tiempos(pos)

    def _pintar_tiempos(self, pos: float) -> None:
        if self._estado is None:
            return
        self.t_actual.set_texto(formato_tiempo(pos))
        self.t_resto.set_texto("-" + formato_tiempo(self._estado.duracion - pos))

    # ---------------------------------------------------------- respuesta inmediata
    def _al_play(self) -> None:
        e = self._estado
        if e is not None:
            # Cambiar ya el icono sin esperar a la app (la siguiente lectura lo confirma)
            e.posicion, e.medido = e.posicion_actual(), time.monotonic()
            e.reproduciendo = not e.reproduciendo
            self.b_play.set_glifo("pausa" if e.reproduciendo else "reproducir")
        self.play_pausa.emit()

    def _al_buscar(self, segundos: float) -> None:
        if self._estado is not None:
            self._estado.posicion, self._estado.medido = segundos, time.monotonic()
        self.buscar.emit(segundos)
        self._refrescar_posicion()

    def showEvent(self, e):
        self._reloj.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self._reloj.stop()
        super().hideEvent(e)
