"""
Barra de tareas de Windows: ocultarla, restaurarla y registrar la nuestra
como AppBar. TODO lo que se cambia se puede deshacer desde fuera (vigilante
y restaurar_barra.py) gracias al archivo de estado.

Cómo se oculta la barra de Windows:
  1. Se guarda su estado original (¿"ocultar automáticamente" activado?) en
     %LOCALAPPDATA%\\Muesca\\barra_estado.json.
  2. Se activa su "ocultar automáticamente": así deja libre el hueco que
     reserva abajo (si no, las ventanas maximizadas dejarían dos huecos).
  3. Se esconde su ventana (Shell_TrayWnd y las Shell_SecondaryTrayWnd de
     otros monitores) con ShowWindow. Si Explorer la vuelve a mostrar, se
     vuelve a esconder (comprobar_oculta, cada 300 ms).
Para restaurar se hace lo contrario y se borra el archivo de estado.

Este módulo solo usa ctypes y la biblioteca estándar (sin Qt) para que el
vigilante y el script de emergencia puedan usarlo aunque Qt falle.
"""
import ctypes
import json
import logging
import os
import sys
from ctypes import wintypes
from pathlib import Path

log = logging.getLogger(__name__)
ES_WINDOWS = sys.platform == "win32"

ABM_NEW, ABM_REMOVE, ABM_QUERYPOS, ABM_SETPOS = 0, 1, 2, 3
ABM_GETSTATE, ABM_SETSTATE = 4, 10
ABS_AUTOHIDE, ABS_ALWAYSONTOP = 0x1, 0x2
ABE_BOTTOM = 3
SW_HIDE, SW_SHOW = 0, 5


class APPBARDATA(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uCallbackMessage", wintypes.UINT),
                ("uEdge", wintypes.UINT), ("rc", wintypes.RECT), ("lParam", wintypes.LPARAM)]


if ES_WINDOWS:
    shell32 = ctypes.WinDLL("shell32")
    user32 = ctypes.WinDLL("user32")
    shell32.SHAppBarMessage.argtypes = [wintypes.DWORD, ctypes.POINTER(APPBARDATA)]
    shell32.SHAppBarMessage.restype = ctypes.c_size_t
    user32.FindWindowW.restype = wintypes.HWND
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowExW.restype = wintypes.HWND
    user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]


def archivo_estado() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    carpeta = Path(base) / "Muesca"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / "barra_estado.json"


# ------------------------------------------------------------------ barras de Windows
def barras_windows() -> list:
    """Ventanas de la barra de Windows: la principal y las de otros monitores."""
    if not ES_WINDOWS:
        return []
    barras = []
    principal = user32.FindWindowW("Shell_TrayWnd", None)
    if principal:
        barras.append(principal)
    h = None
    while True:
        h = user32.FindWindowExW(None, h, "Shell_SecondaryTrayWnd", None)
        if not h:
            break
        barras.append(h)
    return barras


def _abd(hwnd=None) -> APPBARDATA:
    d = APPBARDATA()
    d.cbSize = ctypes.sizeof(APPBARDATA)
    d.hWnd = hwnd
    return d


def estado_autoocultar() -> int:
    """Estado de la barra de Windows (bits ABS_AUTOHIDE / ABS_ALWAYSONTOP)."""
    return int(shell32.SHAppBarMessage(ABM_GETSTATE, ctypes.byref(_abd(user32.FindWindowW("Shell_TrayWnd", None)))))


def poner_autoocultar(estado: int) -> None:
    d = _abd(user32.FindWindowW("Shell_TrayWnd", None))
    d.lParam = estado
    shell32.SHAppBarMessage(ABM_SETSTATE, ctypes.byref(d))


def ocultar_windows() -> None:
    """Ocultar la barra de Windows guardando antes cómo estaba."""
    if not ES_WINDOWS:
        return
    ruta = archivo_estado()
    if not ruta.exists():  # si ya existe, es de una sesión anterior: conservar el ORIGINAL
        ruta.write_text(json.dumps({"autoocultar": estado_autoocultar()}))
    original = json.loads(ruta.read_text()).get("autoocultar", 0)
    poner_autoocultar(original | ABS_AUTOHIDE)  # libera el hueco que reserva abajo
    for h in barras_windows():
        user32.ShowWindow(h, SW_HIDE)
    log.info("Barra de Windows oculta (estado original: %s)", original)


def comprobar_oculta() -> None:
    """Explorer a veces la vuelve a mostrar (p. ej. al reiniciarse): esconderla otra vez."""
    ruta = archivo_estado()
    if not ruta.exists() or ruta.with_name("barra_parar").exists():
        return  # ya se restauró (vigilante o restaurar_barra.py): no volver a esconderla
    for h in barras_windows():
        if user32.IsWindowVisible(h):
            user32.ShowWindow(h, SW_HIDE)


def restaurar_windows() -> bool:
    """Volver a dejar la barra de Windows como estaba. Se puede llamar varias veces."""
    if not ES_WINDOWS:
        return False
    ruta = archivo_estado()
    original = 0
    if ruta.exists():
        try:
            original = int(json.loads(ruta.read_text()).get("autoocultar", 0))
        except (OSError, ValueError):
            original = 0
    for h in barras_windows():
        user32.ShowWindow(h, SW_SHOW)
    if ruta.exists():
        poner_autoocultar(original)
        ruta.unlink(missing_ok=True)
    log.info("Barra de Windows restaurada")
    return bool(barras_windows())


# ---------------------------------------------------------------------- nuestra AppBar
def registrar_appbar(hwnd: int, mensaje: int) -> None:
    d = _abd(hwnd)
    d.uCallbackMessage = mensaje
    shell32.SHAppBarMessage(ABM_NEW, ctypes.byref(d))


def colocar_appbar(hwnd: int, monitor: tuple[int, int, int, int], alto: int) -> tuple[int, int, int, int]:
    """Reservar `alto` píxeles (físicos) abajo del monitor. Devuelve el rectángulo concedido."""
    izq, arr, der, aba = monitor
    d = _abd(hwnd)
    d.uEdge = ABE_BOTTOM
    d.rc = wintypes.RECT(izq, aba - alto, der, aba)
    shell32.SHAppBarMessage(ABM_QUERYPOS, ctypes.byref(d))
    d.rc.top = d.rc.bottom - alto
    shell32.SHAppBarMessage(ABM_SETPOS, ctypes.byref(d))
    return d.rc.left, d.rc.top, d.rc.right, d.rc.bottom


def quitar_appbar(hwnd: int) -> None:
    if ES_WINDOWS:
        shell32.SHAppBarMessage(ABM_REMOVE, ctypes.byref(_abd(hwnd)))
