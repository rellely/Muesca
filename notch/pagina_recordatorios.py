"""
Página de recordatorios: añadir (texto, cuándo y repetición) y lista con
completar / borrar.
"""
from datetime import datetime, time, timedelta

from PySide6.QtCore import QDateTime, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QDateTimeEdit, QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout, QWidget

import config
from services import recordatorios as srv
from services.recordatorios import REPETICIONES, Recordatorio
from widgets import estilos, fuentes
from widgets.boton_texto import BotonTexto
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo
from widgets.desplegable import ALTO_CAMPO, Desplegable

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
    """Un recordatorio: texto, cuándo y una papelera (única acción posible)."""
    borrar = Signal(str)

    def __init__(self, rec: Recordatorio, parent=None):
        super().__init__(parent)
        self.rec = rec
        self.setFixedHeight(42)
        self.setMouseTracking(True)
        self._sobre_papelera = False

    def _zona_borrar(self) -> QRectF:
        return QRectF(self.width() - 38, 5, 32, 32)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self._zona_borrar().contains(e.position()):
            self.borrar.emit(self.rec.id)

    def mouseMoveEvent(self, e):
        sobre = self._zona_borrar().contains(e.position())
        if sobre != self._sobre_papelera:
            self._sobre_papelera = sobre
            self.setCursor(Qt.CursorShape.PointingHandCursor if sobre else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e):
        self._sobre_papelera = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 12))
        p.drawRoundedRect(r, 10, 10)
        vencido = self.rec.fecha <= datetime.now()
        texto(p, QRectF(14, 4, r.width() - 60, 19), self.rec.texto, 13, QFont.Weight.Medium)
        detalle = cuando_legible(self.rec.fecha)
        if self.rec.repetir != "no":
            detalle += f" · {REPETICIONES[self.rec.repetir]}"
        texto(p, QRectF(14, 21, r.width() - 60, 17), detalle, 11.5,
              color=config.ROJO if vencido else config.TEXTO_SECUNDARIO)
        papelera = self._zona_borrar()
        if self._sobre_papelera:
            p.setBrush(QColor(255, 69, 58, 50))
            p.drawEllipse(papelera)
        color = QColor(255, 105, 97) if self._sobre_papelera else QColor(255, 255, 255, 140)
        pintar_glifo(p, papelera, "borrar", color, 13)
        p.end()


class PaginaRecordatorios(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        # Fila 1: texto + Añadir
        fila1 = QHBoxLayout()
        fila1.setSpacing(8)
        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText("Nuevo recordatorio…")
        self.entrada.setFont(fuentes.fuente(12.5))
        self.entrada.setStyleSheet(estilos.CAMPO)
        self.entrada.setFixedHeight(ALTO_CAMPO)
        anadir = BotonTexto("Añadir", "anadir", destacado=True, alto=ALTO_CAMPO)
        fila1.addWidget(self.entrada, 1)
        fila1.addWidget(anadir)
        lay.addLayout(fila1)

        # Fila 2: cuándo (+ fecha si es personalizada) y repetición, a partes iguales
        fila2 = QHBoxLayout()
        fila2.setSpacing(8)
        self.cuando = Desplegable()
        self.fecha = QDateTimeEdit()
        self.fecha.setCalendarPopup(True)
        self.fecha.setDisplayFormat("dd/MM/yyyy  HH:mm")
        self.fecha.setFont(fuentes.fuente(12.5))
        self.fecha.setStyleSheet(estilos.CAMPO)
        self.fecha.setFixedHeight(ALTO_CAMPO)
        self.fecha.hide()
        self.repetir = Desplegable()
        for clave, nombre in REPETICIONES.items():
            self.repetir.addItem(nombre, clave)
        fila2.addWidget(self.cuando, 1)
        fila2.addWidget(self.fecha, 1)
        fila2.addWidget(self.repetir, 1)
        lay.addLayout(fila2)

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
                w.hide()  # que no se dibuje mientras espera a borrarse
                w.deleteLater()
        recs = srv.servicio().lista()
        for r in recs:
            fila = FilaRecordatorio(r)
            fila.borrar.connect(srv.servicio().borrar)
            self.lista.addWidget(fila)
        if not recs:
            from PySide6.QtWidgets import QLabel
            vacio = QLabel("No hay recordatorios. Escribe uno arriba.")
            vacio.setFont(fuentes.fuente(12.5))
            vacio.setStyleSheet("color: rgba(255,255,255,150); background: transparent; padding: 10px 4px;")
            self.lista.addWidget(vacio)
        self.lista.addStretch(1)
