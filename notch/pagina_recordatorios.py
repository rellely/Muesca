"""
Página de recordatorios: añadir (texto, cuándo y repetición) y lista con
completar / borrar.
"""
from datetime import datetime, time, timedelta

from PySide6.QtCore import QDateTime, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (QComboBox, QDateTimeEdit, QHBoxLayout, QLineEdit, QScrollArea,
                               QVBoxLayout, QWidget)

import config
from services import recordatorios as srv
from services.recordatorios import REPETICIONES, Recordatorio
from widgets import estilos, fuentes
from widgets.boton_texto import BotonTexto
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo
from widgets.w_tareas import circulo_check

DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def cuando_legible(d: datetime) -> str:
    hoy = datetime.now().date()
    hora = d.strftime("%H:%M")
    if d.date() == hoy:
        return f"Hoy, {hora}"
    if d.date() == hoy + timedelta(days=1):
        return f"Mañana, {hora}"
    if d.date() == hoy - timedelta(days=1):
        return f"Ayer, {hora}"
    return f"{DIAS[d.weekday()]} {d.day} {MESES[d.month - 1]}, {hora}"


def _opciones_rapidas() -> list[tuple[str, datetime | None]]:
    ahora = datetime.now().replace(second=0, microsecond=0)
    manana9 = datetime.combine(ahora.date() + timedelta(days=1), time(9, 0))
    tarde = datetime.combine(ahora.date(), time(18, 0))
    opciones = [("En 10 min", ahora + timedelta(minutes=10)),
                ("En 30 min", ahora + timedelta(minutes=30)),
                ("En 1 hora", ahora + timedelta(hours=1))]
    if tarde > ahora + timedelta(hours=1):
        opciones.append(("Esta tarde, 18:00", tarde))
    opciones += [("Mañana, 9:00", manana9), ("Elegir fecha y hora…", None)]
    return opciones


class FilaRecordatorio(QWidget):
    completar = Signal(str)
    borrar = Signal(str)

    def __init__(self, rec: Recordatorio, parent=None):
        super().__init__(parent)
        self.rec = rec
        self.setFixedHeight(40)
        self.setMouseTracking(True)

    def _zona_borrar(self) -> QRectF:
        return QRectF(self.width() - 32, 0, 32, self.height())

    def _zona_check(self) -> QRectF:
        return QRectF(0, 0, 34, self.height())

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self._zona_borrar().contains(e.position()):
            self.borrar.emit(self.rec.id)
        elif self._zona_check().contains(e.position()):
            self.completar.emit(self.rec.id)

    def mouseMoveEvent(self, e):
        mano = self._zona_borrar().contains(e.position()) or self._zona_check().contains(e.position())
        self.setCursor(Qt.CursorShape.PointingHandCursor if mano else Qt.CursorShape.ArrowCursor)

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
            p.drawRoundedRect(r, 9, 9)
        circulo_check(p, QPointF(17, r.center().y()), 8, False)
        vencido = self.rec.fecha <= datetime.now()
        texto(p, QRectF(36, 3, r.width() - 80, 19), self.rec.texto, 13, QFont.Weight.Medium)
        detalle = cuando_legible(self.rec.fecha)
        if self.rec.repetir != "no":
            detalle += f" · {REPETICIONES[self.rec.repetir]}"
        texto(p, QRectF(36, 20, r.width() - 80, 17), detalle, 11.5,
              color=config.ROJO if vencido else config.TEXTO_SECUNDARIO)
        if self.underMouse():
            pintar_glifo(p, self._zona_borrar(), "borrar", QColor(255, 255, 255, 170), 12)
        p.end()


class PaginaRecordatorios(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        fila = QHBoxLayout()
        fila.setSpacing(6)
        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText("Nuevo recordatorio…")
        self.cuando = QComboBox()
        self.repetir = QComboBox()
        for clave, nombre in REPETICIONES.items():
            self.repetir.addItem(nombre, clave)
        self.fecha = QDateTimeEdit()
        self.fecha.setCalendarPopup(True)
        self.fecha.setDisplayFormat("dd/MM/yyyy HH:mm")
        self.fecha.hide()
        anadir = BotonTexto("Añadir", "anadir", destacado=True, alto=30)
        for w in (self.entrada, self.cuando, self.repetir, self.fecha):
            w.setFont(fuentes.fuente(12.5))
            w.setStyleSheet(estilos.CAMPO)
        self.cuando.setFixedWidth(150)
        self.repetir.setFixedWidth(118)
        self.fecha.setFixedWidth(140)
        fila.addWidget(self.entrada, 1)
        fila.addWidget(self.cuando)
        fila.addWidget(self.fecha)
        fila.addWidget(self.repetir)
        fila.addWidget(anadir)
        lay.addLayout(fila)

        self.zona = QScrollArea()
        self.zona.setWidgetResizable(True)
        self.zona.setStyleSheet(estilos.DESPLAZABLE)
        self.zona.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        contenido = QWidget()
        self.lista = QVBoxLayout(contenido)
        self.lista.setContentsMargins(0, 0, 4, 0)
        self.lista.setSpacing(2)
        self.zona.setWidget(contenido)
        lay.addWidget(self.zona, 1)

        self.cuando.activated.connect(self._al_elegir_cuando)
        anadir.clicked.connect(self._anadir)
        self.entrada.returnPressed.connect(self._anadir)
        srv.servicio().cambiado.connect(self._rellenar)
        self._rellenar_opciones()
        self._rellenar()

    def showEvent(self, e):
        self._rellenar_opciones()  # "En 10 min" se calcula respecto a ahora
        super().showEvent(e)

    def _rellenar_opciones(self) -> None:
        actual = self.cuando.currentIndex()
        self.cuando.clear()
        for nombre, valor in _opciones_rapidas():
            self.cuando.addItem(nombre, valor)
        self.cuando.setCurrentIndex(max(0, min(actual, self.cuando.count() - 1)))
        self._al_elegir_cuando()

    def _al_elegir_cuando(self, *_):
        personalizado = self.cuando.currentData() is None
        self.fecha.setVisible(personalizado)
        if personalizado:
            self.fecha.setDateTime(QDateTime.currentDateTime().addSecs(3600))

    def _anadir(self) -> None:
        if not self.entrada.text().strip():
            self.entrada.setFocus()
            return
        cuando = self.cuando.currentData()
        if cuando is None:
            cuando = self.fecha.dateTime().toPython()
        else:
            # Recalcular "En 10 min" justo ahora
            cuando = dict(_opciones_rapidas()).get(self.cuando.currentText(), cuando)
        srv.servicio().anadir(self.entrada.text(), cuando, self.repetir.currentData())
        self.entrada.clear()

    def _rellenar(self) -> None:
        while self.lista.count():
            w = self.lista.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        recs = srv.servicio().lista()
        for r in recs:
            fila = FilaRecordatorio(r)
            fila.completar.connect(srv.servicio().completar)
            fila.borrar.connect(srv.servicio().borrar)
            self.lista.addWidget(fila)
        if not recs:
            from PySide6.QtWidgets import QLabel
            vacio = QLabel("No hay recordatorios. Escribe uno arriba.")
            vacio.setFont(fuentes.fuente(12.5))
            vacio.setStyleSheet("color: rgba(255,255,255,150); background: transparent; padding: 10px 4px;")
            self.lista.addWidget(vacio)
        self.lista.addStretch(1)
