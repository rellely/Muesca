"""
Página de la bandeja de archivos.

- Soltar archivos sobre el notch los añade (lo gestiona la ventana).
- Cada archivo se puede arrastrar fuera (se COPIA, nunca se mueve) o quitar.
"""
import logging
import os

import shiboken6
from PySide6.QtCore import QFileInfo, QMimeData, QPoint, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDrag, QFont, QImageReader, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QApplication, QFileIconProvider, QGridLayout, QHBoxLayout, QScrollArea,
                               QVBoxLayout, QWidget)

import config
from services import bandeja as srv
from widgets import estilos
from widgets.boton_texto import BotonTexto
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo
from widgets.texto import TextoRecortado
from widgets import fuentes

log = logging.getLogger(__name__)
COLUMNAS = 5
_VIVOS: list = []
_IMAGENES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
_proveedor: QFileIconProvider | None = None


def icono_archivo(ruta: str, lado: int):
    """Miniatura si es una imagen; si no, el icono del sistema para ese tipo de archivo."""
    global _proveedor
    if os.path.splitext(ruta)[1].lower() in _IMAGENES:
        lector = QImageReader(ruta)
        lector.setAutoTransform(True)
        tam = lector.size()
        if tam.isValid() and tam.width() > 0:
            escala = max(lado / tam.width(), lado / tam.height())
            lector.setScaledSize(QSize(max(1, round(tam.width() * escala)), max(1, round(tam.height() * escala))))
            img = lector.read()
            if not img.isNull():
                return img
    if _proveedor is None:
        _proveedor = QFileIconProvider()
    return _proveedor.icon(QFileInfo(ruta)).pixmap(lado, lado).toImage()


def tamano_legible(ruta: str) -> str:
    try:
        if os.path.isdir(ruta):
            return "Carpeta"
        b = os.path.getsize(ruta)
    except OSError:
        return ""
    for unidad in ("B", "KB", "MB", "GB"):
        if b < 1024 or unidad == "GB":
            return f"{b:.0f} {unidad}" if unidad == "B" else f"{b:.1f} {unidad}".replace(".", ",")
        b /= 1024
    return ""


class FichaArchivo(QWidget):
    quitar = Signal(str)
    arrastre = Signal(bool)  # True al empezar a arrastrar hacia fuera, False al terminar

    def __init__(self, ruta: str, parent=None):
        super().__init__(parent)
        self.ruta = ruta
        self.setFixedSize(96, 92)
        self.setMouseTracking(True)
        self.setToolTip(ruta)
        self._icono = icono_archivo(ruta, round(48 * self.devicePixelRatioF()))
        self._inicio: QPoint | None = None
        self._sobre_x = False

    def _zona_x(self) -> QRectF:
        return QRectF(self.width() - 24, 2, 22, 22)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._inicio = e.position().toPoint()

    def mouseMoveEvent(self, e):
        sobre = self._zona_x().contains(e.position())
        if sobre != self._sobre_x:
            self._sobre_x = sobre
            self.update()
        if self._inicio is not None and (e.position().toPoint() - self._inicio).manhattanLength() \
                >= QApplication.startDragDistance():
            self._inicio = None
            self._arrastrar()

    def mouseReleaseEvent(self, e):
        if self._inicio is not None and self._zona_x().contains(e.position()):
            self.quitar.emit(self.ruta)
        self._inicio = None

    def _arrastrar(self) -> None:
        datos = QMimeData()
        datos.setUrls([QUrl.fromLocalFile(self.ruta)])
        drag = QDrag(self)
        drag.setMimeData(datos)
        drag.setPixmap(self.grab().scaled(64, 61, Qt.AspectRatioMode.KeepAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation))
        drag.setHotSpot(QPoint(32, 30))
        # Algunos programas leen los datos DESPUÉS de soltar (copias en segundo plano):
        # se mantienen vivos un minuto para que no lean memoria ya liberada.
        _VIVOS.append((drag, datos))
        QTimer.singleShot(60_000, lambda: _VIVOS.pop(0) if _VIVOS else None)
        self.arrastre.emit(True)
        log.info("Arrastrando fuera: %s", self.ruta)
        try:
            resultado = drag.exec(Qt.DropAction.CopyAction)  # solo copiar: el original nunca se mueve
            log.info("Arrastre terminado: %s", resultado)
        finally:
            if shiboken6.isValid(self):  # la ficha podría haberse borrado durante el arrastre
                self.arrastre.emit(False)

    def enterEvent(self, e):
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.update()

    def leaveEvent(self, e):
        self._sobre_x = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 26 if self.underMouse() else 14))
        p.drawRoundedRect(r, 12, 12)
        caja = QRectF(r.center().x() - 24, 8, 48, 48)
        if not self._icono.isNull():
            forma = QPainterPath()
            forma.addRoundedRect(caja, 8, 8)
            p.save()
            p.setClipPath(forma)
            img = self._icono
            escala = max(caja.width() / img.width(), caja.height() / img.height())
            w, h = img.width() * escala, img.height() * escala
            if img.width() == img.height():  # icono del sistema: sin recortar
                p.drawImage(caja, img)
            else:
                p.drawImage(QRectF(caja.center().x() - w / 2, caja.center().y() - h / 2, w, h), img)
            p.restore()
        nombre = os.path.basename(self.ruta) or self.ruta
        texto(p, QRectF(6, 60, r.width() - 12, 16), nombre, 11, QFont.Weight.Medium,
              alin=Qt.AlignmentFlag.AlignCenter)
        texto(p, QRectF(6, 74, r.width() - 12, 14), tamano_legible(self.ruta), 10,
              color=config.TEXTO_SECUNDARIO, alin=Qt.AlignmentFlag.AlignCenter)
        if self.underMouse():
            x = self._zona_x()
            p.setBrush(QColor(255, 69, 58, 200) if self._sobre_x else QColor(0, 0, 0, 160))
            p.drawEllipse(x)
            pintar_glifo(p, x, "cerrar", QColor(255, 255, 255), 9)
        p.end()


class _Vacia(QWidget):
    """Zona de 'suelta aquí' con borde discontinuo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.resaltada = False

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        pluma = QPen(QColor(255, 255, 255, 160 if self.resaltada else 70), 1.5, Qt.PenStyle.DashLine)
        p.setPen(pluma)
        p.setBrush(QColor(255, 255, 255, 18 if self.resaltada else 0))
        p.drawRoundedRect(r, 14, 14)
        pintar_glifo(p, QRectF(r.left(), r.center().y() - 40, r.width(), 30), "carpeta",
                     QColor(255, 255, 255, 170), 22)
        texto(p, QRectF(r.left(), r.center().y() - 4, r.width(), 22),
              "Suelta los archivos aquí" if self.resaltada else "Arrastra archivos hasta el notch para guardarlos",
              13.5, QFont.Weight.Medium, alin=Qt.AlignmentFlag.AlignCenter)
        texto(p, QRectF(r.left(), r.center().y() + 18, r.width(), 18),
              "Luego podrás arrastrarlos a cualquier carpeta o aplicación", 11.5,
              color=config.TEXTO_SECUNDARIO, alin=Qt.AlignmentFlag.AlignCenter)
        p.end()


class PaginaBandeja(QWidget):
    arrastre = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        cab = QHBoxLayout()
        self.titulo = TextoRecortado(fuentes.fuente(13, QFont.Weight.Medium), config.TEXTO_SECUNDARIO)
        self.vaciar = BotonTexto("Vaciar", "borrar", alto=28)
        self.vaciar.clicked.connect(lambda: srv.servicio().vaciar())
        cab.addWidget(self.titulo, 1)
        cab.addWidget(self.vaciar)
        lay.addLayout(cab)

        self.vacia = _Vacia()
        lay.addWidget(self.vacia, 1)
        self.zona = QScrollArea()
        self.zona.setWidgetResizable(True)
        self.zona.setStyleSheet(estilos.DESPLAZABLE)
        self.zona.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        contenido = QWidget()
        self.rejilla = QGridLayout(contenido)
        self.rejilla.setContentsMargins(0, 0, 0, 0)
        self.rejilla.setSpacing(8)
        self.rejilla.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.zona.setWidget(contenido)
        lay.addWidget(self.zona, 1)

        self._arrastrando = False
        self._rehacer = False
        self.arrastre.connect(self._al_arrastrar)
        srv.servicio().cambiado.connect(self._rellenar)
        self._rellenar()

    def _al_arrastrar(self, activo: bool) -> None:
        self._arrastrando = activo
        if not activo and self._rehacer:
            self._rehacer = False
            QTimer.singleShot(0, self._rellenar)

    def set_resaltada(self, si: bool) -> None:
        """Mientras se arrastran archivos encima del notch."""
        self.vacia.resaltada = si
        if si:
            self.vacia.show()
            self.zona.hide()
        else:
            self._rellenar()
        self.vacia.update()

    def showEvent(self, e):
        srv.servicio().limpiar_desaparecidos()
        super().showEvent(e)

    def _rellenar(self) -> None:
        if self._arrastrando:
            # No borrar la ficha que se está arrastrando: se rehace al terminar
            self._rehacer = True
            return
        while self.rejilla.count():
            w = self.rejilla.takeAt(0).widget()
            if w is not None:
                w.hide()  # que no se dibuje mientras espera a borrarse
                w.deleteLater()
        rutas = srv.servicio().rutas()
        for i, ruta in enumerate(rutas):
            ficha = FichaArchivo(ruta)
            ficha.quitar.connect(srv.servicio().quitar)
            ficha.arrastre.connect(self.arrastre)
            self.rejilla.addWidget(ficha, i // COLUMNAS, i % COLUMNAS)
        hay = bool(rutas)
        self.titulo.set_texto(f"{len(rutas)} archivo{'s' if len(rutas) != 1 else ''}" if hay else "Bandeja vacía")
        self.vaciar.setVisible(hay)
        resaltada = self.vacia.resaltada
        self.vacia.setVisible(not hay or resaltada)
        self.zona.setVisible(hay and not resaltada)
