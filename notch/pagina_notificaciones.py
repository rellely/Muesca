"""
Pestaña de notificaciones de Windows: historial de las últimas 50.
Los avisos en el notch siguen saliendo igual cuando llega una nueva.
"""
from PySide6.QtCore import QRectF, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

import config
from services import notificaciones as srv
from services.bandeja import hace_cuanto
from widgets import estilos, fuentes
from widgets.boton_texto import BotonTexto
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo
from widgets.texto import TextoRecortado

AZUL = QColor(10, 132, 255)


def mensaje_vacio() -> str:
    acceso = srv.servicio().acceso
    if acceso == "denegado":
        return "Windows no da acceso a las notificaciones"
    if acceso == "no_disponible":
        return "Notificaciones no disponibles"
    return "Sin notificaciones"


class FilaNotificacion(QWidget):
    def __init__(self, nota, parent=None):
        super().__init__(parent)
        self.n = nota
        self.setFixedHeight(54)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 14))
        p.drawRoundedRect(r, 11, 11)
        circulo = QRectF(10, 11, 32, 32)
        fondo = QColor(AZUL)
        fondo.setAlpha(55)
        p.setBrush(fondo)
        p.drawEllipse(circulo)
        pintar_glifo(p, circulo, "notificacion", AZUL, 13)
        ancho = r.width() - 52 - 12
        texto(p, QRectF(52, 5, ancho - 70, 15), self.n.app or "Windows", 11, QFont.Weight.DemiBold,
              config.TEXTO_SECUNDARIO)
        texto(p, QRectF(r.width() - 82, 5, 70, 15), hace_cuanto(self.n.fecha), 10.5, color=config.TEXTO_SECUNDARIO,
              alin=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        texto(p, QRectF(52, 19, ancho, 17), self.n.titulo, 12.5, QFont.Weight.DemiBold)
        texto(p, QRectF(52, 35, ancho, 15), self.n.texto, 11.5, color=config.TEXTO_SECUNDARIO)
        p.end()


class PaginaNotificaciones(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        cab = QHBoxLayout()
        self.resumen = TextoRecortado(fuentes.fuente(12.5, QFont.Weight.Medium), config.TEXTO_SECUNDARIO)
        self.permiso = BotonTexto("Dar acceso", "ajustes", alto=28)
        self.permiso.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("ms-settings:privacy-notifications")))
        self.borrar = BotonTexto("Borrar", "borrar", alto=28)
        self.borrar.clicked.connect(lambda: srv.servicio().borrar_historial())
        cab.addWidget(self.resumen, 1)
        cab.addWidget(self.permiso)
        cab.addWidget(self.borrar)
        lay.addLayout(cab)
        self.zona = QScrollArea()
        self.zona.setWidgetResizable(True)
        self.zona.setStyleSheet(estilos.DESPLAZABLE)
        self.zona.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        contenido = QWidget()
        self.lista = QVBoxLayout(contenido)
        self.lista.setContentsMargins(0, 0, 0, 0)
        self.lista.setSpacing(6)
        self.zona.setWidget(contenido)
        lay.addWidget(self.zona, 1)
        srv.servicio().cambiado.connect(self._rellenar)
        srv.servicio().estado.connect(self._rellenar)
        self._rellenar()

    def _rellenar(self, *_):
        while self.lista.count():
            w = self.lista.takeAt(0).widget()
            if w is not None:
                w.hide()  # que no se dibuje mientras espera a borrarse
                w.deleteLater()
        historial = srv.servicio().historial
        for n in historial:
            self.lista.addWidget(FilaNotificacion(n))
        if not historial:
            vacio = QLabel(mensaje_vacio() + ("." if srv.servicio().acceso != "denegado" else
                                              ": pulsa «Dar acceso», actívalo y vuelve a abrir Muesca."))
            vacio.setWordWrap(True)
            vacio.setFont(fuentes.fuente(12.5))
            vacio.setStyleSheet("color: rgba(255,255,255,150); background: transparent; padding: 10px 4px;")
            self.lista.addWidget(vacio)
        self.lista.addStretch(1)
        n = len(historial)
        self.resumen.set_texto(f"{n} notificaci{'ones' if n != 1 else 'ón'}" if n else "Historial vacío")
        self.borrar.setVisible(bool(n))
        self.permiso.setVisible(srv.servicio().acceso == "denegado")
