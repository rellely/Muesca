"""
Ventanas abiertas "reales" (las que saldrían en la barra de Windows),
activarlas y minimizarlas. Todo con ctypes.

Una ventana cuenta si: es visible, no tiene dueño, tiene título, no es una
ventana de herramientas (salvo que se marque como de app), no está "oculta"
por DWM (apps de la Tienda suspendidas, otros escritorios virtuales) y no es
de la propia Muesca.
"""
import ctypes
import os
import sys
from ctypes import wintypes
from dataclasses import dataclass

ES_WINDOWS = sys.platform == "win32"
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_NOACTIVATE = 0x80, 0x40000, 0x08000000
GW_OWNER = 4
DWMWA_CLOAKED = 14
SW_RESTORE, SW_MINIMIZE = 9, 6

if ES_WINDOWS:
    user32 = ctypes.WinDLL("user32")
    dwmapi = ctypes.WinDLL("dwmapi")
    kernel32 = ctypes.WinDLL("kernel32")
    ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    for nombre, args in (("IsWindowVisible", [wintypes.HWND]), ("IsIconic", [wintypes.HWND]),
                         ("GetWindowTextLengthW", [wintypes.HWND]), ("SetForegroundWindow", [wintypes.HWND]),
                         ("ShowWindow", [wintypes.HWND, ctypes.c_int]), ("IsWindow", [wintypes.HWND]),
                         ("BringWindowToTop", [wintypes.HWND]), ("SwitchToThisWindow", [wintypes.HWND, wintypes.BOOL]),
                         ("AttachThreadInput", [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL])):
        getattr(user32, nombre).argtypes = args
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetWindow.restype = wintypes.HWND
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.EnumChildWindows.argtypes = [wintypes.HWND, ENUM, wintypes.LPARAM]
    dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                    ctypes.POINTER(wintypes.DWORD)]


@dataclass
class Ventana:
    hwnd: int
    titulo: str
    exe: str          # ruta del ejecutable ("" si no se pudo leer)
    pid: int


def _pid(hwnd) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def ruta_exe(pid: int) -> str:
    h = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        tam = wintypes.DWORD(1024)
        return buf.value if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(tam)) else ""
    finally:
        kernel32.CloseHandle(h)


def _clase(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def oculta_por_dwm(hwnd) -> bool:
    """Ventana "camuflada" por Windows (existe pero no se ve: p. ej. el menú Inicio cerrado)."""
    return _oculta_por_dwm(hwnd)


def _oculta_por_dwm(hwnd) -> bool:
    v = wintypes.DWORD()
    dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(v), ctypes.sizeof(v))
    return bool(v.value)


def _proceso_real(hwnd) -> int:
    """Las apps de la Tienda viven dentro de ApplicationFrameHost: buscar el proceso de la app."""
    propio = _pid(hwnd)
    encontrado = [propio]

    def cb(hijo, _):
        pid = _pid(hijo)
        if pid != propio:
            encontrado[0] = pid
            return False
        return True
    user32.EnumChildWindows(hwnd, ENUM(cb), 0)
    return encontrado[0]


def listar() -> list[Ventana]:
    if not ES_WINDOWS:
        return []
    mio = os.getpid()
    resultado: list[Ventana] = []

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, GW_OWNER):
            return True
        ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if (ex & WS_EX_TOOLWINDOW or ex & WS_EX_NOACTIVATE) and not ex & WS_EX_APPWINDOW:
            return True
        largo = user32.GetWindowTextLengthW(hwnd)
        if not largo or _oculta_por_dwm(hwnd):
            return True
        pid = _pid(hwnd)
        if pid == mio:
            return True
        if _clase(hwnd) == "ApplicationFrameWindow":
            pid = _proceso_real(hwnd)
        buf = ctypes.create_unicode_buffer(largo + 1)
        user32.GetWindowTextW(hwnd, buf, largo + 1)
        resultado.append(Ventana(int(hwnd), buf.value, ruta_exe(pid), pid))
        return True
    user32.EnumWindows(ENUM(cb), 0)
    return resultado


def pid_de(hwnd: int) -> int:
    return _pid(hwnd) if ES_WINDOWS else 0


def es_visible_y_normal(hwnd: int) -> bool:
    """Sigue existiendo, visible y sin minimizar."""
    return bool(user32.IsWindow(hwnd) and user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd))


def activa() -> int:
    return int(user32.GetForegroundWindow() or 0) if ES_WINDOWS else 0


def activar(hwnd: int) -> None:
    """Traer una ventana al frente (restaurándola si está minimizada)."""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    # Truco habitual: una pulsación de Alt permite a nuestro proceso cambiar la ventana activa
    user32.keybd_event(0x12, 0, 0, 0)
    user32.keybd_event(0x12, 0, 2, 0)
    user32.BringWindowToTop(hwnd)
    if user32.SetForegroundWindow(hwnd) and user32.GetForegroundWindow() == hwnd:
        return
    # Plan B: unirse un momento a la cola de entrada de la ventana que está delante
    # (Windows deja entonces cambiar el foco) y, si aun así no, SwitchToThisWindow.
    delante = user32.GetForegroundWindow()
    hilo_delante = user32.GetWindowThreadProcessId(delante, None) if delante else 0
    mio = kernel32.GetCurrentThreadId()
    if hilo_delante and hilo_delante != mio:
        user32.AttachThreadInput(mio, hilo_delante, True)
        try:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            user32.AttachThreadInput(mio, hilo_delante, False)
    if user32.GetForegroundWindow() != hwnd:
        user32.SwitchToThisWindow(hwnd, True)


def cerrar_menu_sistema() -> None:
    """Cerrar el menú Inicio / buscador que esté delante (tecla Esc)."""
    user32.keybd_event(0x1B, 0, 0, 0)
    user32.keybd_event(0x1B, 0, 2, 0)


def minimizar(hwnd: int) -> None:
    user32.ShowWindow(hwnd, SW_MINIMIZE)


def cerrar(hwnd: int) -> None:
    user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE: la app puede preguntar si guardar
