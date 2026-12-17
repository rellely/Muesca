"""Piezas de la barra de tareas: botón Inicio, botón de app, bandeja y reloj."""
import os

import psutil
from PySide6.QtCore import QFileInfo, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath
from PySide6.QtWidgets import QFileIconProvider, QWidget

from services.audio import altavoces
from widgets.dibujo import texto
from widgets.iconos import pintar_bateria, pintar_glifo

LADO = 44          # ancho de los botones de la barra
ALTO = 38          # alto: cabe en la barra con el mismo hueco arriba y abajo
ICONO = 26
_proveedor: QFileIconProvider | None = None
_iconos: dict[str, QImage] = {}


def icono_de(ruta: str, lado_fisico: int) -> QImage | None:
    """Icono del sistema para un ejecutable o acceso directo (en caché)."""
    global _proveedor
    if not ruta:
        return None
    clave = f"{ruta.lower()}:{lado_fisico}"
    if clave not in _iconos:
        if _proveedor is None:
            _proveedor = QFileIconProvider()
        img = _icono_sin_flecha(ruta, lado_fisico) if ruta.lower().endswith(".lnk") else None
        if img is None:
            img = _proveedor.icon(QFileInfo(ruta)).pixmap(QSize(lado_fisico, lado_fisico)).toImage()
        _iconos[clave] = img if not img.isNull() else None
    return _iconos[clave]


def _icono_sin_flecha(ruta: str, lado_fisico: int) -> QImage | None:
    """Icono de un acceso directo sin la flechita: índice en la lista de iconos del
    sistema (SHGetFileInfo) y se pide a esa lista (48 px) sin superposiciones."""
    import ctypes
    from ctypes import wintypes

    class SHFILEINFOW(ctypes.Structure):
        _fields_ = [("hIcon", wintypes.HANDLE), ("iIcon", ctypes.c_int), ("dwAttributes", wintypes.DWORD),
                    ("szDisplayName", ctypes.c_wchar * 260), ("szTypeName", ctypes.c_wchar * 80)]

    class GUID(ctypes.Structure):
        _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

    try:
        shell32 = ctypes.windll.shell32
        info = SHFILEINFOW()
        shell32.SHGetFileInfoW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p, wintypes.UINT, wintypes.UINT]
        shell32.SHGetFileInfoW.restype = ctypes.c_size_t
        if not shell32.SHGetFileInfoW(ruta, 0, ctypes.byref(info), ctypes.sizeof(info), 0x4000):  # SYSICONINDEX
            return None
        iid = GUID(0x46EB5926, 0x582E, 0x4017, (ctypes.c_ubyte * 8)(0x9F, 0xDF, 0xE8, 0x99, 0x8D, 0xAA, 0x09, 0x50))
        lista = ctypes.c_void_p()
        shell32.SHGetImageList.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
        if shell32.SHGetImageList(2, ctypes.byref(iid), ctypes.byref(lista)) != 0:  # SHIL_EXTRALARGE
            return None
        vtabla = ctypes.cast(lista, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        get_icon = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_int, wintypes.UINT,
                                      ctypes.POINTER(wintypes.HANDLE))(vtabla[10])
        hicon = wintypes.HANDLE()
        if get_icon(lista, info.iIcon, 0x1, ctypes.byref(hicon)) != 0 or not hicon.value:  # ILD_TRANSPARENT
            return None
        try:
            img = QImage.fromHICON(hicon.value)
        finally:
            ctypes.windll.user32.DestroyIcon(hicon)
        if img.isNull():
            return None
        return img.scaled(lado_fisico, lado_fisico, Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    except Exception:  # noqa: BLE001 - si algo falla, el icono normal (con flecha)
        return None


class _Boton(QWidget):
    pulsado = Signal()
    pulsado_derecho = Signal()
    pulsado_medio = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(LADO, ALTO)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apretado = False

    def mousePressEvent(self, e):
        self._apretado = True
        self.update()

    def mouseReleaseEvent(self, e):
        self._apretado = False
        self.update()
        if not self.rect().contains(e.position().toPoint()):
            return
        {Qt.MouseButton.LeftButton: self.pulsado, Qt.MouseButton.RightButton: self.pulsado_derecho,
         Qt.MouseButton.MiddleButton: self.pulsado_medio}.get(e.button(), self.pulsado).emit()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def contextMenuEvent(self, e):
        e.accept()  # el clic derecho de un botón es suyo: que no salga también el menú de la barra

    cuadrado = True  # resaltado cuadrado y centrado (mismo hueco arriba, abajo y a los lados)

    def _fondo(self, p: QPainter, activo: bool = False) -> None:
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        if self.cuadrado and r.width() > r.height():
            r = QRectF(r.center().x() - r.height() / 2, r.top(), r.height(), r.height())
        alfa = 46 if self._apretado else 34 if activo else 22 if self.underMouse() else 0
        if alfa:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, alfa))
            p.drawRoundedRect(r, 10, 10)


class BotonInicio(_Boton):
    """Abre el menú Inicio. Icono al estilo del de Windows 11: cuatro cuadrados
    azules casi sin redondear, muy juntos, con un degradado que va de azul claro
    (arriba a la izquierda) a azul intenso (abajo a la derecha). Al pulsarlo se
    encoge un poco, como el de Windows."""

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._fondo(p)
        c = QRectF(self.rect()).center()
        escala = 0.88 if self._apretado else 1.0
        lado, hueco = 9.6 * escala, 1.1 * escala
        total = 2 * lado + hueco
        caja = QRectF(c.x() - total / 2, c.y() - total / 2, total, total)
        degradado = QLinearGradient(caja.topLeft(), caja.bottomRight())
        degradado.setColorAt(0.0, QColor("#5ccdff"))
        degradado.setColorAt(0.5, QColor("#1a9df0"))
        degradado.setColorAt(1.0, QColor("#0067c0"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(degradado)
        for x in (caja.left(), caja.left() + lado + hueco):
            for y in (caja.top(), caja.top() + lado + hueco):
                p.drawRoundedRect(QRectF(x, y, lado, lado), 1.0, 1.0)
        p.end()


class BotonApp(_Boton):
    """Una app (anclada y/o abierta). La que está en primer plano lleva el fondo
    resaltado; las demás abiertas, una rayita gris debajo."""

    def __init__(self, clave: str, nombre: str, ruta_icono: str, parent=None):
        super().__init__(parent)
        self.clave, self.nombre, self.ruta_icono = clave, nombre, ruta_icono
        self.ventanas: list = []      # ventanas abiertas de esta app
        self.activa = False
        self.setToolTip(nombre)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self._fondo(p, self.activa)
        caja = QRectF((LADO - ICONO) / 2, (ALTO - ICONO) / 2, ICONO, ICONO)
        img = icono_de(self.ruta_icono, round(ICONO * self.devicePixelRatioF() * 1.5))
        if img is not None:
            p.drawImage(caja, img)
        else:  # sin icono: inicial del nombre en un cuadrado
            forma = QPainterPath()
            forma.addRoundedRect(caja, 7, 7)
            p.fillPath(forma, QColor(255, 255, 255, 40))
            texto(p, caja, (self.nombre[:1] or "?").upper(), 13, QFont.Weight.DemiBold,
                  alin=Qt.AlignmentFlag.AlignCenter)
        if self.ventanas and not self.activa:  # la activa ya se distingue por su fondo resaltado
            ancho = 6
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 140))
            p.drawRoundedRect(QRectF((LADO - ancho) / 2, ALTO - 4.5, ancho, 2.5), 1.25, 1.25)
        p.end()


def _red() -> str:
    """Icono de red según las interfaces activas."""
    try:
        estados = psutil.net_if_stats()
    except Exception:  # noqa: BLE001
        return "sin_red"
    activas = [n.lower() for n, s in estados.items() if s.isup and "loopback" not in n.lower()]
    if any("wi-fi" in n or "wifi" in n or "wlan" in n or "inalámbrica" in n for n in activas):
        return "wifi"
    return "ethernet" if activas else "sin_red"


class Bandeja(_Boton):
    """Red, volumen y batería, cada uno con su zona de clic:
    red → menú de redes de Windows, volumen → menú de sonido de Windows,
    batería → controles del notch. Rueda: volumen."""
    rueda = Signal(int)
    zona_pulsada = Signal(str)  # "red", "volumen" o "bateria"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(76, ALTO)
        self.setMouseTracking(True)
        self.red, self.volumen, self.mudo, self.bateria = "wifi", None, False, None
        self._zona_raton = ""
        self.refrescar()

    def _zonas(self) -> dict[str, QRectF]:
        z = {"red": QRectF(4, 2, 34, ALTO - 4), "volumen": QRectF(38, 2, 30, ALTO - 4)}
        if self.bateria is not None:
            z["bateria"] = QRectF(68, 2, self.width() - 72, ALTO - 4)
        return z

    def _zona_en(self, punto) -> str:
        return next((n for n, r in self._zonas().items() if r.contains(punto)), "")

    def mouseMoveEvent(self, e):
        zona = self._zona_en(e.position())
        if zona != self._zona_raton:
            self._zona_raton = zona
            self.update()

    def leaveEvent(self, e):
        self._zona_raton = ""
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        self._apretado = False
        self.update()
        zona = self._zona_en(e.position())
        if e.button() == Qt.MouseButton.LeftButton and zona:
            self.zona_pulsada.emit(zona)

    def refrescar(self) -> None:
        self.red = _red()
        self.volumen = altavoces.volumen()
        self.mudo = bool(altavoces.silenciado())
        try:
            self.bateria = psutil.sensors_battery()
        except Exception:  # noqa: BLE001
            self.bateria = None
        ancho = 76 + (32 if self.bateria is not None else 0)  # justo lo que ocupan los iconos
        if self.width() != ancho:
            self.setFixedWidth(ancho)
        self.setToolTip(f"Volumen: {'silenciado' if self.mudo else f'{(self.volumen or 0) * 100:.0f} %'}"
                        + (f" · Batería: {self.bateria.percent:.0f} %" if self.bateria else ""))
        self.update()

    def wheelEvent(self, e):
        self.rueda.emit(1 if e.angleDelta().y() > 0 else -1)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        zona = self._zonas().get(self._zona_raton)
        if zona is not None and self.underMouse():  # resaltar solo el icono bajo el ratón
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 46 if self._apretado else 22))
            p.drawRoundedRect(zona, 9, 9)
        blanco = QColor(255, 255, 255, 230)
        iconos = [("wifi" if self.red == "wifi" else "ethernet" if self.red == "ethernet" else "sin_red"),
                  "silencio" if self.mudo else "volumen"]
        x = 12.0
        for nombre in iconos:
            color = blanco if nombre != "sin_red" else QColor(255, 255, 255, 110)
            pintar_glifo(p, QRectF(x, 0, 22, ALTO), "wifi" if nombre == "sin_red" else nombre, color, 14)
            x += 28
        if self.bateria is not None:
            pintar_bateria(p, QRectF(x + 2, ALTO / 2 - 5.5, 24, 11), round(self.bateria.percent),
                           bool(self.bateria.power_plugged))
        p.end()


class BotonOcultos(_Boton):
    """Flecha "^": abre el menú de Windows con los iconos ocultos de la bandeja."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(30, ALTO)
        self.cuadrado = False
        self.setToolTip("Mostrar iconos ocultos")
        self.estaba_abierto = False

    def mousePressEvent(self, e):
        # Al pulsar fuera, Windows cierra su menú: hay que mirar si estaba abierto ANTES
        from taskbar import ocultos
        self.estaba_abierto = bool(ocultos.menu_abierto())
        super().mousePressEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._fondo(p)
        pintar_glifo(p, QRectF(self.rect()), "flecha_arriba", QColor(255, 255, 255, 220), 11)
        p.end()


def nombre_app(ruta: str, titulo: str) -> str:
    if ruta:
        return os.path.splitext(os.path.basename(ruta))[0]
    return titulo
