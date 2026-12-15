"""Lista de tareas: añadir, marcar como hecha y borrar."""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QLineEdit, QScrollArea, QVBoxLayout, QWidget

import config
from services import tareas as srv
from widgets import estilos, fuentes
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo, qcolor
from widgets.mosaico import Mosaico


def circulo_check(p: QPainter, c: QPointF, radio: float, hecho: bool) -> None:
    p.save()
    if hecho:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qcolor(config.VERDE))
        p.drawEllipse(c, radio, radio)
        p.setPen(QPen(QColor(0, 0, 0), radio / 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline([c + QPointF(-radio * 0.45, 0), c + QPointF(-radio * 0.1, radio * 0.35),
                        c + QPointF(radio * 0.5, -radio * 0.35)])
    else:
        p.setPen(QPen(QColor(255, 255, 255, 150), 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, radio, radio)
    p.restore()


class MiniTareas(Mosaico):
    titulo = "Tareas"
    icono = "check"

    def __init__(self, parent=None, con_fondo=True):
        super().__init__(parent, con_fondo)
        srv.servicio().cambiado.connect(self.repintar)

    def pintar(self, p, r, escala):
        pendientes = srv.servicio().pendientes()
        if not pendientes:
            texto(p, r, "Todo hecho", 13 * escala, QFont.Weight.Medium, config.TEXTO_SECUNDARIO,
                  alin=Qt.AlignmentFlag.AlignCenter)
            return
        alto = 19 * escala
        caben = max(1, int(r.height() // alto))
        for i, t in enumerate(pendientes[:caben]):
            y = r.top() + i * alto
            circulo_check(p, QPointF(r.left() + 5 * escala, y + alto / 2), 4.5 * escala, False)
            texto(p, QRectF(r.left() + 15 * escala, y, r.width() - 15 * escala, alto), t.texto, 11.5 * escala)
        resto = len(pendientes) - caben
        if resto > 0:
            texto(p, QRectF(r.left(), r.bottom() - 2, r.width(), 12 * escala), f"+{resto} más",
                  10 * escala, color=config.TEXTO_SECUNDARIO, alin=Qt.AlignmentFlag.AlignRight)


class FilaTarea(QWidget):
    alternar = Signal(str)
    borrar = Signal(str)

    def __init__(self, tarea, parent=None):
        super().__init__(parent)
        self.tarea = tarea
        self.setFixedHeight(32)
        self.setMouseTracking(True)

    def _zona_borrar(self) -> QRectF:
        return QRectF(self.width() - 30, 0, 30, self.height())

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self._zona_borrar().contains(e.position()):
            self.borrar.emit(self.tarea.id)
        else:
            self.alternar.emit(self.tarea.id)

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        if self.underMouse():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 14))
            p.drawRoundedRect(r, 8, 8)
        circulo_check(p, QPointF(16, r.center().y()), 7.5, self.tarea.hecha)
        f = fuentes.fuente(13)
        f.setStrikeOut(self.tarea.hecha)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 110 if self.tarea.hecha else 255))
        ancho = r.width() - 70
        p.drawText(QRectF(34, 0, ancho, r.height()), Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(self.tarea.texto, Qt.TextElideMode.ElideRight, int(ancho)))
        if self.underMouse():
            pintar_glifo(p, self._zona_borrar(), "borrar", QColor(255, 255, 255, 170), 12)
        p.end()


class DetalleTareas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText("Añadir tarea y pulsar Intro…")
        self.entrada.setFont(fuentes.fuente(13))
        self.entrada.setStyleSheet(estilos.CAMPO)
        self.entrada.returnPressed.connect(self._anadir)
        lay.addWidget(self.entrada)
        self.zona = QScrollArea()
        self.zona.setWidgetResizable(True)
        self.zona.setStyleSheet(estilos.DESPLAZABLE)
        self.zona.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.contenido = QWidget()
        self.lista = QVBoxLayout(self.contenido)
        self.lista.setContentsMargins(0, 0, 4, 0)
        self.lista.setSpacing(2)
        self.zona.setWidget(self.contenido)
        lay.addWidget(self.zona, 1)
        srv.servicio().cambiado.connect(self._rellenar)
        self._rellenar()

    def _anadir(self) -> None:
        srv.servicio().anadir(self.entrada.text())
        self.entrada.clear()

    def _rellenar(self) -> None:
        while self.lista.count():
            w = self.lista.takeAt(0).widget()
            if w is not None:
                w.hide()  # que no se dibuje mientras espera a borrarse
                w.deleteLater()
        tareas = srv.servicio().lista()
        for t in tareas:
            fila = FilaTarea(t)
            fila.alternar.connect(srv.servicio().alternar)
            fila.borrar.connect(srv.servicio().borrar)
            self.lista.addWidget(fila)
        if not tareas:
            vacio = QWidget()
            vacio.setFixedHeight(40)
            self.lista.addWidget(vacio)
        self.lista.addStretch(1)
