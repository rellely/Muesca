"""
Estado de la ventana activa en el monitor del notch:
  "normal"             ventana normal, escritorio o nada
  "maximizada"         ventana maximizada        -> el notch se reduce a una barrita
  "pantalla_completa"  vídeo, juego, F11...      -> el notch se esconde

Se consulta cada 0,4 s con la API de Windows (ctypes). Las ventanas de la
propia Muesca y las del shell que aparecen un momento (menú Inicio, Alt+Tab,
buscador) no cambian el estado, para que el notch no parpadee al usarlas.
"""
import ctypes
import logging
import os
from ctypes import wintypes

from PySide6.QtCore import QObject, QTimer, Signal

from services import win32

log = logging.getLogger(__name__)

NORMAL, MAXIMIZADA, COMPLETA = "normal", "maximizada", "pantalla_completa"
WS_CAPTION = 0x00C00000
GWL_STYLE = -16
MONITOR_DEFAULTTONEAREST = 2

# Escritorio: cuenta como "normal"
CLASES_ESCRITORIO = {"Progman", "WorkerW"}
# Elementos del shell que salen un momento: no cambian el estado
CLASES_IGNORADAS = {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow",
                    "XamlExplorerHostIslandWindow", "MultitaskingViewFrame", "TaskListThumbnailWnd",
                    "ForegroundStaging", "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland"}


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def _cubre(r: wintypes.RECT, m: wintypes.RECT) -> bool:
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


class ServicioVentanaActiva(QObject):
    cambiado = Signal(str)

    def __init__(self, hwnd_notch: int):
        super().__init__()
        self.estado = NORMAL
        self._hwnd_notch = hwnd_notch
        if not win32.ES_WINDOWS:
            return
        u = self._u = ctypes.WinDLL("user32")
        u.GetForegroundWindow.restype = wintypes.HWND
        u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.IsZoomed.argtypes = [wintypes.HWND]
        u.IsIconic.argtypes = [wintypes.HWND]
        u.IsWindowVisible.argtypes = [wintypes.HWND]
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.MonitorFromWindow.restype = wintypes.HMONITOR
        u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        u.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFO)]
        u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self.comprobar)
        self._reloj.start(400)

    def _clase(self, hwnd) -> str:
        buf = ctypes.create_unicode_buffer(256)
        self._u.GetClassNameW(hwnd, buf, 256)
        return buf.value

    def _calcular(self) -> str | None:
        """Estado nuevo, o None si hay que dejar el que había."""
        u = self._u
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return NORMAL
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == os.getpid():
            return None  # la propia Muesca (p. ej. al pulsar el notch)
        clase = self._clase(hwnd)
        if clase in CLASES_IGNORADAS:
            return None
        if clase in CLASES_ESCRITORIO or not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
            return NORMAL
        monitor = u.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
        if monitor != u.MonitorFromWindow(self._hwnd_notch, MONITOR_DEFAULTTONEAREST):
            return NORMAL  # está en otro monitor: no tapa el notch
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(info)
        if not u.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return NORMAL
        r = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        estilo = u.GetWindowLongW(hwnd, GWL_STYLE)
        maximizada = bool(u.IsZoomed(hwnd))
        if maximizada and estilo & WS_CAPTION:
            return MAXIMIZADA  # maximizada normal (aunque la barra de tareas esté oculta)
        if _cubre(r, info.rcMonitor):
            return COMPLETA    # sin marco y ocupando todo el monitor
        return MAXIMIZADA if maximizada else NORMAL

    def comprobar(self) -> None:
        try:
            nuevo = self._calcular()
        except Exception:  # noqa: BLE001
            log.debug("No se pudo leer la ventana activa", exc_info=True)
            return
        if nuevo is not None and nuevo != self.estado:
            self.estado = nuevo
            log.info("Ventana activa: %s", nuevo)
            self.cambiado.emit(nuevo)
