"""
Menú de iconos ocultos de la bandeja (Discord, OneDrive, Steam...).

Los iconos de la bandeja de otras apps no se pueden leer de forma fiable,
pero sí se puede pedir a Windows que abra SU menú de iconos ocultos: se
pulsa por UI Automation el botón "^" de la barra de Windows (aunque esté
oculta) y luego se mueve el menú encima de nuestra flecha.

- El botón se busca mientras la barra de Windows aún está visible (oculta,
  UI Automation no lo ve) y se guarda.
- Si ese botón guardado deja de valer (p. ej. se reinició el Explorador),
  se muestra la barra de Windows 60 ms, se busca de nuevo y se vuelve a ocultar.
"""
import ctypes
import logging
from ctypes import wintypes

from PySide6.QtCore import QTimer

from taskbar import shell, uia

log = logging.getLogger(__name__)
CLASE_MENU = "TopLevelWindowForOverflowXamlIsland"
_guardado: uia.Elemento | None = None
_todos: list[uia.Elemento] = []


def _buscar() -> uia.Elemento | None:
    """Buscar el botón "^" en la barra de Windows (tiene que estar visible)."""
    global _guardado, _todos
    uia.soltar_todos(_todos)
    _todos, _guardado = [], None
    tray = shell.user32.FindWindowW("Shell_TrayWnd", None)
    if not tray:
        return None
    _todos = uia.elementos(tray)
    for e in _todos:
        # AutomationId "SystemTrayIcon" lo comparten varios botones: el de iconos
        # ocultos es un NormalButton cuyo nombre habla de iconos ocultos (en cualquier idioma)
        if e.id == "SystemTrayIcon" and e.clase == "SystemTray.NormalButton":
            _guardado = e
            break
    log.info("Botón de iconos ocultos de Windows: %s", _guardado)
    return _guardado


def preparar() -> None:
    """Llamar ANTES de ocultar la barra de Windows."""
    try:
        _buscar()
    except Exception:  # noqa: BLE001
        log.exception("No se pudo preparar el menú de iconos ocultos")


def menu_abierto() -> int:
    h = shell.user32.FindWindowW(CLASE_MENU, None)
    return h if h and shell.user32.IsWindowVisible(h) else 0


def _pulsar() -> bool:
    ok = _guardado is not None and _guardado.invocar()
    if not ok:
        tray = shell.user32.FindWindowW("Shell_TrayWnd", None)
        shell.user32.ShowWindow(tray, 4)  # SW_SHOWNOACTIVATE, un instante
        try:
            e = _buscar()
            ok = e is not None and e.invocar()
        finally:
            shell.user32.ShowWindow(tray, 0)
    return ok


def abrir(centro_x: int, arriba_y: int, estaba_abierto: bool = False) -> bool:
    """Abrir el menú y colocarlo centrado en centro_x con su borde inferior en
    arriba_y (píxeles físicos). Si ya estaba abierto al pulsar, cerrarlo."""
    if estaba_abierto:
        if menu_abierto():
            _pulsar()  # el botón de Windows abre y cierra
        return True
    if not _pulsar():
        log.warning("No se pudo abrir el menú de iconos ocultos de Windows")
        return False
    _colocar(centro_x, arriba_y, 0, 0)
    return True


def _colocar(centro_x: int, arriba_y: int, intento: int, colocado: int) -> None:
    h = menu_abierto()
    if not h:
        if intento < 25 and not colocado:  # aparece al cabo de unos ms
            QTimer.singleShot(20, lambda: _colocar(centro_x, arriba_y, intento + 1, 0))
        return
    r = wintypes.RECT()
    shell.user32.GetWindowRect(wintypes.HWND(h), ctypes.byref(r))
    ancho, alto = r.right - r.left, r.bottom - r.top
    x, y = centro_x - ancho // 2, arriba_y - alto
    if (r.left, r.top) != (x, y):
        shell.user32.SetWindowPos(wintypes.HWND(h), None, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010)
    if colocado < 4:  # Windows a veces lo recoloca justo después de abrirlo
        QTimer.singleShot(40, lambda: _colocar(centro_x, arriba_y, intento, colocado + 1))
