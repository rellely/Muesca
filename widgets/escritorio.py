"""
Widgets fijados al escritorio.

Cada widget fijado es una ventana sin borde, con el mismo cristal que el
notch, que se queda SIEMPRE al fondo (por debajo de las demás ventanas):
se fuerza en WM_WINDOWPOSCHANGING. Se puede arrastrar; la posición se guarda.

Limitación de Windows: "Mostrar escritorio" (Win+D) también los oculta,
igual que al resto de ventanas; vuelven al restaurar.
(Incrustarlos en la ventana del escritorio de Explorer no es fiable en
Windows 11 24H2, que cambió cómo se dibuja el escritorio.)
"""
import ctypes
import logging

from PySide6.QtCore import QPoint, QRectF, QRect, Qt, QThread, Signal, QObject
from PySide6.QtGui import QAction, QGuiApplication, QPainter, QPainterPath, QPixmap, QImage, QColor
from PySide6.QtWidgets import QMenu, QWidget

import config
from services import almacen, cristal, win32
from widgets import fuentes
from widgets.catalogo import POR_CLAVE
from widgets.iconos import qcolor

log = logging.getLogger(__name__)

TAM = (230, 190)
RADIO = 22
WM_WINDOWPOSCHANGING = 0x0046
HWND_BOTTOM = 1
SWP_NOZORDER = 0x0004


class _WINDOWPOS(ctypes.Structure):
    _fields_ = [("hwnd", ctypes.c_void_p), ("hwndInsertAfter", ctypes.c_void_p),
                ("x", ctypes.c_int), ("y", ctypes.c_int), ("cx", ctypes.c_int),
                ("cy", ctypes.c_int), ("flags", ctypes.c_uint)]


class _MSG(ctypes.Structure):
    _fields_ = [("hwnd", ctypes.c_void_p), ("message", ctypes.c_uint),
                ("wParam", ctypes.c_size_t), ("lParam", ctypes.c_ssize_t)]


class VentanaWidget(QWidget):
    quitar = Signal(str)
    movida = Signal(str, QPoint)

    def __init__(self, clave: str, pos: QPoint):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                 | Qt.WindowType.NoDropShadowWindowHint | Qt.WindowType.WindowStaysOnBottomHint)
        super().__init__(None, flags)
        self.clave = clave
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(*TAM)
        self.move(pos)
        entrada = POR_CLAVE[clave]
        self.mini = entrada.mini(self, con_fondo=False)
        self.mini.setGeometry(self.rect())
        self.mini.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._arrastre: QPoint | None = None
        self._movido = False

        self._hwnd = int(self.winId())
        self._fondo: QPixmap | None = None
        self._hilo = None
        if cristal.preparar(self._hwnd) == "desenfoque":
            # Lo de detrás de un widget del escritorio casi nunca cambia: 2 capturas/s bastan
            self._hilo = cristal.HiloCristal(self)
            self._hilo.set_fps(2)
            self._hilo.listo.connect(self._al_fondo)
            QGuiApplication.instance().aboutToQuit.connect(self._hilo.detener)
        self._aplicar_region()
        self._actualizar_zona()

    def _forma(self, inflado: float = 0.0) -> QPainterPath:
        camino = QPainterPath()
        camino.addRoundedRect(QRectF(self.rect()).adjusted(-inflado, -inflado, inflado, inflado),
                              RADIO + inflado, RADIO + inflado)
        return camino

    def _aplicar_region(self) -> None:
        if not win32.ES_WINDOWS:
            return
        from PySide6.QtGui import QTransform
        dpr = self.devicePixelRatioF()
        poligono = self._forma(1.5).toFillPolygon(QTransform.fromScale(dpr, dpr))
        win32.aplicar_region(self._hwnd, [(round(p.x()), round(p.y())) for p in poligono])

    def _actualizar_zona(self) -> None:
        if self._hilo is None:
            return
        dpr = self.devicePixelRatioF()
        origen = self.screen().geometry().topLeft()
        rel = self.geometry().translated(-origen)
        fisica = QRect(round(origen.x() + rel.x() * dpr), round(origen.y() + rel.y() * dpr),
                       round(rel.width() * dpr), round(rel.height() * dpr))
        self._hilo.set_zona(fisica, dpr)
        if not self._hilo.isRunning():
            self._hilo.start(QThread.Priority.LowPriority)

    def _al_fondo(self, img: QImage, dpr) -> None:
        self._fondo = QPixmap.fromImage(img)
        self._fondo.setDevicePixelRatio(dpr)
        self.update()

    # --- siempre al fondo -------------------------------------------------
    def nativeEvent(self, tipo, mensaje):
        if win32.ES_WINDOWS and bytes(tipo) == b"windows_generic_MSG":
            msg = _MSG.from_address(int(mensaje))
            if msg.message == WM_WINDOWPOSCHANGING and msg.lParam:
                pos = _WINDOWPOS.from_address(msg.lParam)
                pos.hwndInsertAfter = HWND_BOTTOM
                pos.flags &= ~SWP_NOZORDER
        return False, 0

    # --- arrastrar y menú -------------------------------------------------
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._arrastre = e.globalPosition().toPoint() - self.pos()
            self._movido = False

    def mouseMoveEvent(self, e):
        if self._arrastre is not None:
            self.move(e.globalPosition().toPoint() - self._arrastre)
            self._movido = True

    def mouseReleaseEvent(self, e):
        if self._arrastre is not None and self._movido:
            self.movida.emit(self.clave, self.pos())
            self._actualizar_zona()
        self._arrastre = None

    def moveEvent(self, e):
        super().moveEvent(e)
        if self._arrastre is None:
            self._actualizar_zona()

    def contextMenuEvent(self, e):
        menu = QMenu(self)
        menu.setFont(fuentes.fuente(13))
        menu.setStyleSheet(
            "QMenu { background: rgb(24,24,26); border: 1px solid rgba(255,255,255,30);"
            " padding: 6px; color: white; } QMenu::item { padding: 6px 18px; border-radius: 6px; }"
            "QMenu::item:selected { background: rgba(255,255,255,30); }")
        accion = QAction("Quitar del escritorio", menu)
        accion.triggered.connect(lambda: self.quitar.emit(self.clave))
        menu.addAction(accion)
        menu.exec(e.globalPos())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        forma = self._forma()
        if self._fondo is not None:
            p.save()
            p.setClipPath(forma)
            p.drawPixmap(QRectF(self.rect()), self._fondo, QRectF(self._fondo.rect()))
            p.restore()
            p.fillPath(forma, qcolor(config.CRISTAL_CAPA))
        else:
            p.fillPath(forma, QColor(16, 16, 18, 235))
        p.setPen(qcolor(config.CONTORNO))
        p.drawPath(self._forma(-0.5))
        p.end()


class GestorEscritorio(QObject):
    """Crea, guarda y quita los widgets fijados (escritorio.json)."""
    cambiado = Signal()

    def __init__(self):
        super().__init__()
        self._ventanas: dict[str, VentanaWidget] = {}
        self._posiciones = {d["clave"]: QPoint(d["x"], d["y"])
                            for d in almacen.cargar("escritorio", []) if d.get("clave") in POR_CLAVE}

    def restaurar(self) -> None:
        for clave, pos in list(self._posiciones.items()):
            self._crear(clave, pos)

    def fijado(self, clave: str) -> bool:
        return clave in self._ventanas

    def alternar(self, clave: str) -> None:
        if self.fijado(clave):
            self.quitar(clave)
        else:
            self._crear(clave, self._posicion_libre())
            self._guardar()

    def quitar(self, clave: str) -> None:
        v = self._ventanas.pop(clave, None)
        self._posiciones.pop(clave, None)
        if v is not None:
            v.close()
            v.deleteLater()
        self._guardar()

    def _crear(self, clave: str, pos: QPoint) -> None:
        v = VentanaWidget(clave, pos)
        v.quitar.connect(self.quitar)
        v.movida.connect(self._al_mover)
        self._ventanas[clave] = v
        self._posiciones[clave] = pos
        v.show()

    def _posicion_libre(self) -> QPoint:
        """Columna a la derecha del escritorio, uno debajo de otro."""
        zona = QGuiApplication.primaryScreen().availableGeometry()
        n = len(self._ventanas)
        filas = max(1, (zona.height() - 80) // (TAM[1] + 16))
        x = zona.right() - 24 - (n // filas + 1) * (TAM[0] + 16) + 16
        y = zona.top() + 80 + (n % filas) * (TAM[1] + 16)
        return QPoint(x, y)

    def _al_mover(self, clave: str, pos: QPoint) -> None:
        self._posiciones[clave] = pos
        self._guardar()

    def _guardar(self) -> None:
        almacen.guardar("escritorio", [{"clave": c, "x": p.x(), "y": p.y()}
                                       for c, p in self._posiciones.items()])
        self.cambiado.emit()


_instancia: GestorEscritorio | None = None


def gestor() -> GestorEscritorio:
    global _instancia
    if _instancia is None:
        _instancia = GestorEscritorio()
    return _instancia
