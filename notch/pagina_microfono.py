"""
Página del micrófono y la llamada.

  ( 🎙 )   0:37  ● En vivo
 Te escucho En Discord
 Clic para  [🎧 Realtek HD Audio ▾ ░░░░░ Probar]
 silenciar  [🎙 Micrófono (Realtek)▾ ░░ Probar]
            [📷 Revisar cámara]

- El botón grande silencia/activa el micrófono (como Ctrl+Alt+M).
- Las filas de dispositivo muestran de fondo el nivel de sonido en directo:
  lo que se oye (salida) y lo que capta el micrófono.
"""
import os
import sys

from PySide6.QtCore import QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

import config
from services import microfono as srv_micro
from services.audio import PruebaMicrofono, altavoces, microfono
from services.temporizador import formato
from widgets.boton_texto import BotonTexto
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo

VERDE = QColor(*config.VERDE)
ROJO = QColor(*config.ROJO)
NARANJA = QColor(*config.NARANJA)
SONIDO_PRUEBA = r"C:\Windows\Media\Windows Notify System Generic.wav"


def abrir(uri: str):
    return lambda: QDesktopServices.openUrl(QUrl(uri))


class BotonMicrofono(QWidget):
    """Círculo grande con aro de color: verde = te escucha, rojo = silenciado."""
    pulsado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(132, 150)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.silenciado: bool | None = None
        self.nivel = 0.0

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.silenciado is not None:
            self.pulsado.emit()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        lado = 96
        c = QRectF((self.width() - lado) / 2, 4, lado, lado)
        if self.silenciado is None:
            color = QColor(255, 255, 255, 90)
        else:
            color = ROJO if self.silenciado else VERDE
        fondo = QColor(color)
        fondo.setAlpha(55 if self.underMouse() else 38)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fondo)
        p.drawEllipse(c)
        # Aro que "respira" con el nivel del micrófono
        grosor = 2.5 + (0 if self.silenciado else 5 * min(1.0, self.nivel * 2.5))
        p.setPen(QPen(color, grosor))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c.adjusted(grosor / 2, grosor / 2, -grosor / 2, -grosor / 2))
        pintar_glifo(p, c, "mic_off" if self.silenciado else "microfono", QColor(255, 255, 255), 28)
        if self.silenciado is None:
            titulo, sub = "Sin micrófono", ""
        elif self.silenciado:
            titulo, sub = "Silenciado", "Clic para activar"
        else:
            titulo, sub = "Te escucho", "Clic para silenciar"
        texto(p, QRectF(0, c.bottom() + 8, self.width(), 18), titulo, 13, QFont.Weight.DemiBold,
              color if self.silenciado is not None else config.TEXTO_SECUNDARIO, alin=Qt.AlignmentFlag.AlignCenter)
        texto(p, QRectF(0, c.bottom() + 26, self.width(), 16), sub, 11, color=config.TEXTO_SECUNDARIO,
              alin=Qt.AlignmentFlag.AlignCenter)
        p.end()


class Etiqueta(QWidget):
    """Pastilla pequeña de color ('● En vivo')."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(22)
        self.texto, self.color = "", VERDE

    def set(self, cadena: str, color: QColor) -> None:
        self.texto, self.color = cadena, color
        self.setFixedWidth(28 + len(cadena) * 7)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        fondo = QColor(self.color)
        fondo.setAlpha(45)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fondo)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setBrush(self.color)
        p.drawEllipse(QRectF(9, r.center().y() - 3.5, 7, 7))
        texto(p, r.adjusted(21, 0, -6, 0), self.texto, 11.5, QFont.Weight.DemiBold, self.color)
        p.end()


class FilaDispositivo(QWidget):
    """Nombre del dispositivo con el nivel de sonido de fondo y un botón 'Probar'."""
    probar = Signal()
    elegir = Signal()

    def __init__(self, glifo: str, color_nivel: QColor, parent=None):
        super().__init__(parent)
        self.glifo, self.color_nivel = glifo, color_nivel
        self.nombre = ""
        self.nivel = 0.0
        self.texto_boton = "Probar"
        self.setFixedHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _zona_boton(self) -> QRectF:
        return QRectF(self.width() - 66, 5, 60, self.height() - 10)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        (self.probar if self._zona_boton().contains(e.position()) else self.elegir).emit()

    def mouseMoveEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        forma = QPainterPath()
        forma.addRoundedRect(r, 11, 11)
        p.fillPath(forma, QColor(255, 255, 255, 20))
        # Nivel en directo
        if self.nivel > 0.005:
            nivel = QPainterPath()
            nivel.addRect(QRectF(0, 0, r.width() * min(1.0, self.nivel * 1.6), r.height()))
            fondo = QColor(self.color_nivel)
            fondo.setAlpha(70)
            p.fillPath(forma.intersected(nivel), fondo)
        pintar_glifo(p, QRectF(8, 0, 22, r.height()), self.glifo, QColor(255, 255, 255, 220), 13)
        ancho = r.width() - 36 - 92
        texto(p, QRectF(34, 0, ancho, r.height()), self.nombre or "Sin dispositivo", 12.5, QFont.Weight.Medium)
        pintar_glifo(p, QRectF(34 + ancho + 4, 0, 16, r.height()), "flecha_abajo", QColor(255, 255, 255, 150), 9)
        b = self._zona_boton()
        sobre = self.underMouse() and b.contains(self.mapFromGlobal(self.cursor().pos()))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 46 if sobre else 28))
        p.drawRoundedRect(b, b.height() / 2, b.height() / 2)
        texto(p, b, self.texto_boton, 11.5, QFont.Weight.DemiBold, alin=Qt.AlignmentFlag.AlignCenter)
        p.end()


class _Contador(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(40)
        self.texto = ""
        self.grande = True

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.grande:
            texto(p, QRectF(self.rect()), self.texto, 32, QFont.Weight.DemiBold, display=True)
        else:
            texto(p, QRectF(self.rect()), self.texto, 19, QFont.Weight.DemiBold, config.TEXTO_SECUNDARIO)
        p.end()


class PaginaMicrofono(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)
        self.boton = BotonMicrofono()
        lay.addWidget(self.boton, 0, Qt.AlignmentFlag.AlignVCenter)

        der = QVBoxLayout()
        der.setSpacing(6)
        arriba = QHBoxLayout()
        arriba.setSpacing(10)
        self.contador = _Contador()
        self.etiqueta = Etiqueta()
        arriba.addWidget(self.contador, 1)
        arriba.addWidget(self.etiqueta, 0, Qt.AlignmentFlag.AlignVCenter)
        der.addLayout(arriba)
        self.app = _Linea()
        der.addWidget(self.app)
        der.addSpacing(2)
        self.salida = FilaDispositivo("auriculares", QColor(100, 180, 255))
        self.entrada = FilaDispositivo("microfono", VERDE)
        der.addWidget(self.salida)
        der.addWidget(self.entrada)
        camara = QHBoxLayout()
        self.b_camara = BotonTexto("Revisar cámara", "camara", alto=30)
        camara.addWidget(self.b_camara)
        camara.addStretch(1)
        der.addLayout(camara)
        der.addStretch(1)
        lay.addLayout(der, 1)

        self._prueba = PruebaMicrofono()
        self._fin_prueba = QTimer(self)
        self._fin_prueba.setSingleShot(True)
        self._fin_prueba.timeout.connect(self._parar_prueba)

        self.boton.pulsado.connect(srv_micro.servicio().alternar)
        self.salida.probar.connect(self._probar_salida)
        self.entrada.probar.connect(self._probar_microfono)
        self.salida.elegir.connect(abrir("ms-settings:sound"))
        self.entrada.elegir.connect(abrir("ms-settings:sound"))
        self.b_camara.clicked.connect(abrir("microsoft.windows.camera:"))
        srv_micro.servicio().cambiado.connect(self._refrescar)

        self._medir = QTimer(self)
        self._medir.timeout.connect(self._tic)
        self._refrescar()

    # --------------------------------------------------------------- estado
    def showEvent(self, e):
        self.salida.nombre = altavoces.nombre()
        self.entrada.nombre = microfono.nombre()
        self._medir.start(50)  # niveles a 20 imágenes por segundo
        self._refrescar()
        super().showEvent(e)

    def hideEvent(self, e):
        self._medir.stop()
        self._parar_prueba()
        super().hideEvent(e)

    def _tic(self) -> None:
        self._prueba.vaciar()
        self.salida.nivel = altavoces.pico()
        self.entrada.nivel = 0.0 if srv_micro.servicio().silenciado else microfono.pico()
        self.boton.nivel = self.entrada.nivel
        self.salida.update()
        self.entrada.update()
        self.boton.update()
        if srv_micro.servicio().en_uso:
            self.contador.texto = formato(srv_micro.servicio().duracion())
            self.contador.update()

    def _refrescar(self) -> None:
        m = srv_micro.servicio()
        self.boton.silenciado = m.silenciado
        self.boton.update()
        if m.en_uso:
            self.contador.grande = True
            self.contador.texto = formato(m.duracion())
            self.etiqueta.show()
            self.etiqueta.set("Silenciado" if m.silenciado else "En vivo", ROJO if m.silenciado else VERDE)
            self.app.set("En " + ", ".join(m.apps))
        else:
            self.contador.grande = False
            self.contador.texto = "Sin llamada"
            self.etiqueta.hide()
            self.app.set("Ninguna aplicación está usando el micrófono")
        self.contador.update()

    # ---------------------------------------------------------------- pruebas
    def _probar_salida(self) -> None:
        if sys.platform == "win32":
            import winsound
            if os.path.exists(SONIDO_PRUEBA):
                winsound.PlaySound(SONIDO_PRUEBA, winsound.SND_FILENAME | winsound.SND_ASYNC)
            else:
                winsound.MessageBeep()

    def _probar_microfono(self) -> None:
        if self._prueba.activa:
            self._parar_prueba()
        elif self._prueba.empezar():
            self.entrada.texto_boton = "Parar"
            self._fin_prueba.start(10_000)  # 10 s como mucho

    def _parar_prueba(self) -> None:
        self._prueba.parar()
        self._fin_prueba.stop()
        self.entrada.texto_boton = "Probar"
        self.entrada.update()


class _Linea(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(18)
        self.cadena = ""

    def set(self, cadena: str) -> None:
        self.cadena = cadena
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        texto(p, QRectF(self.rect()), self.cadena, 12, QFont.Weight.Medium, NARANJA)
        p.end()
