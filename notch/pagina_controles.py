"""
Página de controles rápidos.

    ┌────┐┌────┐ ┌──────┐┌──────┐┌──────┐┌──────┐
    │ 60%││ n/d│ │Wi-Fi›││ BT  ›││Noche ││Enfoq.│
    │    ││    │ ├──────┤├──────┤├──────┤├──────┤
    │████││    │ │Silen.││Sonido││Pant. ││Ajust.│
    └─🔊─┘└─☀─┘ └──────┘└──────┘└──────┘└──────┘
    [   Batería   |  Equilibrado  |  Rendimiento  ]
"""
from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

import config
from services import brillo, concentracion, energia, modo_noche, radios
from services.audio import altavoces
from services.energia import MODOS
from widgets.deslizador_vertical import DeslizadorVertical
from widgets.interruptor import Interruptor, Selector

MORADO = QColor(94, 92, 230)
NARANJA = QColor(*config.NARANJA)
ROJO = QColor(*config.ROJO)


def abrir(uri: str):
    return lambda: QDesktopServices.openUrl(QUrl(uri))


class PaginaControles(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        fila = QHBoxLayout()
        fila.setSpacing(8)
        self.brillo = DeslizadorVertical("brillo")
        self.vol = DeslizadorVertical("volumen")
        for d in (self.brillo, self.vol):
            d.setFixedWidth(58)
            fila.addWidget(d)
        fila.addSpacing(4)

        self.wifi = Interruptor("Wi-Fi", "wifi", flecha=True)
        self.bt = Interruptor("Bluetooth", "bluetooth", flecha=True)
        self.noche = Interruptor("Modo noche", "luna", NARANJA)
        self.foco = Interruptor("Enfoque", "concentracion", MORADO)
        self.silencio = Interruptor("Silenciar", "volumen", ROJO)
        self.sonido = Interruptor("Sonido", "auriculares", flecha=True)
        self.pantalla = Interruptor("Pantalla", "brillo")
        self.ajustes = Interruptor("Ajustes", "ajustes")
        self.ajustes.set_estado(False, "Windows")
        self.pantalla.set_estado(False, "Ajustes")
        rejilla = QGridLayout()
        rejilla.setSpacing(8)
        mosaicos = (self.wifi, self.bt, self.noche, self.foco,
                    self.silencio, self.sonido, self.pantalla, self.ajustes)
        for i, w in enumerate(mosaicos):
            rejilla.addWidget(w, i // 4, i % 4)
        for c in range(4):
            rejilla.setColumnStretch(c, 1)
        fila.addLayout(rejilla, 1)
        lay.addLayout(fila, 1)

        self.energia = Selector([(m, n) for m, n, _ in MODOS])
        self.energia.setToolTip("Modo de energía de Windows")
        lay.addWidget(self.energia)

        # --- Conexiones
        self.vol.moviendo.connect(self._al_mover_volumen)
        self.vol.pulsado_icono.connect(self._silenciar)
        self.brillo.moviendo.connect(lambda v: (brillo.servicio().poner(round(v * 100)),
                                                self.brillo.set_valor(v, f"{v * 100:.0f}%")))
        self.wifi.pulsado.connect(lambda: radios.servicio().alternar(radios.WIFI))
        self.wifi.mas.connect(abrir("ms-settings:network-wifi"))
        self.bt.pulsado.connect(lambda: radios.servicio().alternar(radios.BLUETOOTH))
        self.bt.mas.connect(abrir("ms-settings:bluetooth"))
        self.noche.pulsado.connect(modo_noche.servicio().alternar)
        self.foco.pulsado.connect(concentracion.servicio().alternar)
        self.silencio.pulsado.connect(self._silenciar)
        self.sonido.pulsado.connect(abrir("ms-settings:sound"))
        self.sonido.mas.connect(abrir("ms-settings:sound"))
        self.pantalla.pulsado.connect(abrir("ms-settings:display"))
        self.ajustes.pulsado.connect(abrir("ms-settings:"))
        self.energia.elegido.connect(energia.servicio().poner)
        for srv in (brillo.servicio(), radios.servicio(), modo_noche.servicio(),
                    concentracion.servicio(), energia.servicio()):
            srv.cambiado.connect(self._refrescar)

        # El volumen puede cambiar desde fuera (teclas del teclado): releer mientras se ve
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self._refrescar_audio)
        self._refrescar()

    def showEvent(self, e):
        self._reloj.start(1000)
        radios.servicio().refrescar()
        brillo.servicio().refrescar()
        energia.servicio().refrescar()
        self._refrescar()
        self.sonido.set_estado(False, altavoces.nombre() or "Sin salida")
        super().showEvent(e)

    def hideEvent(self, e):
        self._reloj.stop()
        super().hideEvent(e)

    def _al_mover_volumen(self, v: float) -> None:
        altavoces.set_volumen(v)
        if altavoces.silenciado():
            altavoces.set_silencio(False)  # subir el volumen quita el silencio, como en Windows
        self._refrescar_audio()

    def _silenciar(self) -> None:
        actual = altavoces.silenciado()
        if actual is not None:
            altavoces.set_silencio(not actual)
        self._refrescar_audio()

    def _refrescar_audio(self) -> None:
        v = altavoces.volumen()
        silenciado = bool(altavoces.silenciado())
        if v is None:
            self.vol.set_valor(None, "n/d")
            self.silencio.set_estado(False, "Sin salida", disponible=False)
        else:
            self.vol.set_valor(0.0 if silenciado else v, "Mudo" if silenciado else f"{v * 100:.0f}%")
            self.silencio.set_estado(silenciado, "Silenciado" if silenciado else "Sonido activado",
                                     glifo="silencio" if silenciado else "volumen")
        self.vol.set_glifo("silencio" if silenciado else "volumen")

    def _refrescar(self) -> None:
        self._refrescar_audio()
        b = brillo.servicio()
        if b.disponible and b.valor is not None:
            self.brillo.set_valor(b.valor / 100, f"{b.valor}%")
        else:
            self.brillo.set_valor(None, "n/d")

        r = radios.servicio()
        for w, tipo in ((self.wifi, radios.WIFI), (self.bt, radios.BLUETOOTH)):
            if r.existe(tipo):
                w.set_estado(r.encendida(tipo))
            else:
                w.set_estado(False, "No disponible", disponible=False)

        self.noche.set_estado(modo_noche.servicio().activo)
        self.foco.set_estado(concentracion.servicio().activo)
        self.energia.set_actual(energia.servicio().modo)
