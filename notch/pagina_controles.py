"""
Página de controles rápidos:
  volumen y brillo (deslizadores), Wi-Fi, Bluetooth, micrófono, modo noche,
  concentración y modo de energía.
"""
from PySide6.QtCore import QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPainter
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

import config
from services import brillo, concentracion, energia, microfono, modo_noche, radios
from services.audio import altavoces
from services.energia import MODOS
from widgets.boton_icono import BotonIcono
from widgets.deslizador import Deslizador
from widgets.dibujo import texto
from widgets.interruptor import Interruptor, Selector

MORADO = QColor(94, 92, 230)
NARANJA = QColor(*config.NARANJA)
ROJO = QColor(*config.ROJO)


class _Porcentaje(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(42)
        self.valor = ""

    def set(self, v: str) -> None:
        self.valor = v
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        texto(p, QRectF(self.rect()), self.valor, 12, QFont.Weight.DemiBold, config.TEXTO_SECUNDARIO,
              alin=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        p.end()


class PaginaControles(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        # --- Volumen y brillo
        def fila(glifo):
            h = QHBoxLayout()
            h.setSpacing(8)
            boton = BotonIcono(glifo, 30, 14)
            barra = Deslizador()
            pct = _Porcentaje()
            h.addWidget(boton)
            h.addWidget(barra, 1)
            h.addWidget(pct)
            lay.addLayout(h)
            return boton, barra, pct
        self.b_vol, self.vol, self.pct_vol = fila("volumen")
        self.b_brillo, self.brillo, self.pct_brillo = fila("brillo")
        self.b_vol.setToolTip("Silenciar")
        self.b_brillo.setEnabled(False)
        lay.addSpacing(2)

        # --- Interruptores
        rejilla = QGridLayout()
        rejilla.setSpacing(8)
        self.wifi = Interruptor("Wi-Fi", "wifi")
        self.bt = Interruptor("Bluetooth", "bluetooth")
        self.mic = Interruptor("Micrófono", "microfono", ROJO)
        self.noche = Interruptor("Modo noche", "luna", NARANJA)
        self.foco = Interruptor("Concentración", "concentracion", MORADO)
        self.ajustes = Interruptor("Configuración", "ajustes")
        self.ajustes.set_estado(False, "Abrir Windows")
        self.mic.setToolTip("También con Ctrl+Alt+M desde cualquier aplicación")
        for i, w in enumerate((self.wifi, self.bt, self.mic, self.noche, self.foco, self.ajustes)):
            rejilla.addWidget(w, i // 3, i % 3)
        rejilla.setColumnStretch(0, 1)
        rejilla.setColumnStretch(1, 1)
        rejilla.setColumnStretch(2, 1)
        lay.addLayout(rejilla)
        self.energia = Selector([(m, n) for m, n, _ in MODOS])
        self.energia.setToolTip("Modo de energía de Windows")
        lay.addWidget(self.energia)
        lay.addStretch(1)

        # --- Conexiones
        self.vol.moviendo.connect(lambda v: (altavoces.set_volumen(v), self.pct_vol.set(f"{v * 100:.0f}%")))
        self.b_vol.clicked.connect(self._silenciar)
        self.brillo.moviendo.connect(lambda v: (brillo.servicio().poner(round(v * 100)),
                                                self.pct_brillo.set(f"{v * 100:.0f}%")))
        self.wifi.pulsado.connect(lambda: radios.servicio().alternar(radios.WIFI))
        self.bt.pulsado.connect(lambda: radios.servicio().alternar(radios.BLUETOOTH))
        self.mic.pulsado.connect(microfono.servicio().alternar)
        self.noche.pulsado.connect(modo_noche.servicio().alternar)
        self.foco.pulsado.connect(concentracion.servicio().alternar)
        self.energia.elegido.connect(energia.servicio().poner)
        self.ajustes.pulsado.connect(lambda: QDesktopServices.openUrl(QUrl("ms-settings:")))
        for srv in (brillo.servicio(), radios.servicio(), microfono.servicio(), modo_noche.servicio(),
                    concentracion.servicio(), energia.servicio()):
            srv.cambiado.connect(self._refrescar)

        # El volumen puede cambiar desde fuera (teclas del teclado): releer mientras se ve
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self._refrescar_volumen)
        self._refrescar()

    def showEvent(self, e):
        self._reloj.start(1000)
        radios.servicio().refrescar()
        brillo.servicio().refrescar()
        energia.servicio().refrescar()
        self._refrescar()
        super().showEvent(e)

    def hideEvent(self, e):
        self._reloj.stop()
        super().hideEvent(e)

    def _silenciar(self) -> None:
        actual = altavoces.silenciado()
        if actual is not None:
            altavoces.set_silencio(not actual)
        self._refrescar_volumen()

    def _refrescar_volumen(self) -> None:
        v = altavoces.volumen()
        silenciado = bool(altavoces.silenciado())
        self.vol.set_activo(v is not None)
        if v is not None:
            self.vol.set_valor(v)
            self.pct_vol.set("Mudo" if silenciado else f"{v * 100:.0f}%")
        else:
            self.pct_vol.set("—")
        self.b_vol.set_glifo("silencio" if silenciado else "volumen")

    def _refrescar(self) -> None:
        self._refrescar_volumen()
        b = brillo.servicio()
        self.brillo.set_activo(b.disponible)
        if b.disponible and b.valor is not None:
            self.brillo.set_valor(b.valor / 100)
            self.pct_brillo.set(f"{b.valor}%")
        else:
            self.pct_brillo.set("—")
            self.brillo.setToolTip("No se puede controlar el brillo de esta pantalla")

        r = radios.servicio()
        for w, tipo in ((self.wifi, radios.WIFI), (self.bt, radios.BLUETOOTH)):
            if r.existe(tipo):
                w.set_estado(r.encendida(tipo))
            else:
                w.set_estado(False, "No disponible", disponible=False)

        m = microfono.servicio()
        if m.silenciado is None:
            self.mic.set_estado(False, "Sin micrófono", disponible=False)
        else:
            self.mic.set_estado(m.silenciado, "Silenciado" if m.silenciado else "Activo",
                                glifo="mic_off" if m.silenciado else "microfono")

        self.noche.set_estado(modo_noche.servicio().activo)
        self.foco.set_estado(concentracion.servicio().activo)
        self.energia.set_actual(energia.servicio().modo)
