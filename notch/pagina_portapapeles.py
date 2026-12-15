"""Página del portapapeles: buscador, lista con fijar / borrar y clic para volver a copiar."""
from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QImageReader, QPainter, QPainterPath
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QScrollArea, QVBoxLayout, QWidget

import config
from services import portapapeles as srv
from services.bandeja import hace_cuanto
from widgets import estilos, fuentes
from widgets.boton_texto import BotonTexto
from widgets.desplegable import ALTO_CAMPO
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo, qcolor

ICONOS = {"texto": "documento", "enlace": "mundo", "archivos": "carpeta"}
NOMBRES = {"texto": "Texto", "enlace": "Enlace", "imagen": "Imagen", "archivos": "Archivos"}
_miniaturas: dict[str, object] = {}


def miniatura(ruta: str, lado: int):
    clave = f"{ruta}:{lado}"
    if clave not in _miniaturas:
        lector = QImageReader(ruta)
        tam = lector.size()
        if tam.isValid() and tam.width() > 0:
            escala = max(lado / tam.width(), lado / tam.height())
            lector.setScaledSize(QSize(max(1, round(tam.width() * escala)), max(1, round(tam.height() * escala))))
        _miniaturas[clave] = lector.read()
    return _miniaturas[clave]


def resumen(e) -> str:
    if e.tipo == "archivos":
        nombres = [a.replace("\\", "/").rsplit("/", 1)[-1] for a in e.archivos]
        return nombres[0] if len(nombres) == 1 else f"{len(nombres)} archivos: " + ", ".join(nombres)
    return " ".join(e.texto.split())


class FilaPortapapeles(QWidget):
    copiar = Signal(str)
    fijar = Signal(str)
    borrar = Signal(str)

    def __init__(self, elemento, parent=None):
        super().__init__(parent)
        self.e = elemento
        self.setFixedHeight(48)
        self.setMouseTracking(True)
        self._zona = ""
        self._copiado = False

    def _zonas(self) -> dict[str, QRectF]:
        w = self.width()
        return {"borrar": QRectF(w - 36, 8, 32, 32), "fijar": QRectF(w - 70, 8, 32, 32)}

    def _zona_en(self, pos) -> str:
        return next((n for n, r in self._zonas().items() if r.contains(pos)), "fila")

    def mouseMoveEvent(self, e):
        zona = self._zona_en(e.position())
        if zona != self._zona:
            self._zona = zona
            self.update()

    def enterEvent(self, e):
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update()

    def leaveEvent(self, e):
        self._zona = ""
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        zona = self._zona_en(e.position())
        if zona == "borrar":
            self.borrar.emit(self.e.id)
        elif zona == "fijar":
            self.fijar.emit(self.e.id)
        else:
            self._copiado = True
            self.update()
            QTimer.singleShot(1400, self._fin_copiado)
            self.copiar.emit(self.e.id)

    def _fin_copiado(self) -> None:
        self._copiado = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 24 if self._zona == "fila" else 12))
        p.drawRoundedRect(r, 10, 10)
        # Icono o miniatura
        caja = QRectF(8, 7, 34, 34)
        if self.e.tipo == "imagen":
            img = miniatura(srv.servicio().ruta_imagen(self.e), 68)
            forma = QPainterPath()
            forma.addRoundedRect(caja, 7, 7)
            p.save()
            p.setClipPath(forma)
            if not img.isNull():
                escala = max(caja.width() / img.width(), caja.height() / img.height())
                w, h = img.width() * escala, img.height() * escala
                p.drawImage(QRectF(caja.center().x() - w / 2, caja.center().y() - h / 2, w, h), img)
            p.restore()
        else:
            p.setBrush(QColor(255, 255, 255, 18))
            p.drawRoundedRect(caja, 7, 7)
            pintar_glifo(p, caja, ICONOS[self.e.tipo], QColor(255, 255, 255, 200), 14)
        # Textos
        ancho = r.width() - 52 - 78
        texto(p, QRectF(52, 6, ancho, 19), resumen(self.e), 13, QFont.Weight.Medium)
        if self._copiado:
            texto(p, QRectF(52, 25, ancho, 17), "Copiado", 11.5, color=config.VERDE)
        else:
            texto(p, QRectF(52, 25, ancho, 17), f"{NOMBRES[self.e.tipo]} · {hace_cuanto(self.e.fecha)}",
                  11.5, color=config.TEXTO_SECUNDARIO)
        # Botones
        zonas = self._zonas()
        for nombre, zona in zonas.items():
            if self._zona == nombre:
                p.setBrush(QColor(255, 69, 58, 50) if nombre == "borrar" else QColor(255, 255, 255, 30))
                p.drawEllipse(zona)
        if self.e.fijado:
            color_pin = qcolor(config.NARANJA)
        else:
            color_pin = QColor(255, 255, 255, 200 if self._zona == "fijar" else 110)
        pintar_glifo(p, zonas["fijar"], "fijar", color_pin, 13)
        color_borrar = QColor(255, 105, 97) if self._zona == "borrar" else QColor(255, 255, 255, 110)
        pintar_glifo(p, zonas["borrar"], "borrar", color_borrar, 13)
        p.end()


class PaginaPortapapeles(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        fila = QHBoxLayout()
        fila.setSpacing(8)
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar en el portapapeles…")
        self.buscar.setFont(fuentes.fuente(12.5))
        self.buscar.setStyleSheet(estilos.CAMPO)
        self.buscar.setFixedHeight(ALTO_CAMPO)
        self.buscar.setClearButtonEnabled(True)
        borrar = BotonTexto("Borrar no fijados", "borrar", alto=ALTO_CAMPO)
        borrar.clicked.connect(lambda: srv.servicio().borrar_no_fijados())
        fila.addWidget(self.buscar, 1)
        fila.addWidget(borrar)
        lay.addLayout(fila)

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

        self.buscar.textChanged.connect(self._rellenar)
        srv.servicio().cambiado.connect(self._al_cambiar)
        self._pendiente = False
        self._rellenar()

    def _al_cambiar(self) -> None:
        # Si no se ve, se rehace al mostrarse (evita trabajo con cada copia)
        if self.isVisible():
            self._rellenar()
        else:
            self._pendiente = True

    def showEvent(self, e):
        if self._pendiente:
            self._pendiente = False
            self._rellenar()
        super().showEvent(e)

    def _rellenar(self, *_):
        while self.lista.count():
            w = self.lista.takeAt(0).widget()
            if w is not None:
                w.hide()  # que no se dibuje mientras espera a borrarse
                w.deleteLater()
        elementos = srv.servicio().lista(self.buscar.text().strip())
        for e in elementos:
            fila = FilaPortapapeles(e)
            fila.copiar.connect(srv.servicio().copiar)
            fila.fijar.connect(srv.servicio().alternar_fijado)
            fila.borrar.connect(srv.servicio().borrar)
            self.lista.addWidget(fila)
        if not elementos:
            vacio = QLabel("Nada por aquí. Copia algo (Ctrl+C) y aparecerá en esta lista."
                           if not self.buscar.text() else "Sin resultados.")
            vacio.setFont(fuentes.fuente(12.5))
            vacio.setStyleSheet("color: rgba(255,255,255,150); background: transparent; padding: 10px 4px;")
            self.lista.addWidget(vacio)
        self.lista.addStretch(1)
