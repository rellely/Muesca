"""
Captura de pantalla completa (todos los monitores) al portapapeles.

En Windows se copia el escritorio virtual entero con BitBlt en píxeles reales
(la app es consciente del DPI de cada monitor). Fuera de Windows se usa la
captura de Qt del monitor principal.
"""
import ctypes
import logging

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication, QImage

from services import win32

log = logging.getLogger(__name__)
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79


def pantalla_completa() -> QImage | None:
    try:
        if win32.ES_WINDOWS:
            from services.cristal import _CapturaGDI
            u = ctypes.WinDLL("user32")
            zona = QRect(u.GetSystemMetrics(SM_XVIRTUALSCREEN), u.GetSystemMetrics(SM_YVIRTUALSCREEN),
                         u.GetSystemMetrics(SM_CXVIRTUALSCREEN), u.GetSystemMetrics(SM_CYVIRTUALSCREEN))
            gdi = _CapturaGDI()
            try:
                return gdi.capturar(zona)
            finally:
                gdi.cerrar()
        pantalla = QGuiApplication.primaryScreen()
        return pantalla.grabWindow(0).toImage()
    except Exception:  # noqa: BLE001
        log.exception("No se pudo hacer la captura de pantalla")
        return None


def al_portapapeles() -> bool:
    img = pantalla_completa()
    if img is None or img.isNull():
        return False
    QGuiApplication.clipboard().setImage(img)
    log.info("Captura de pantalla copiada (%d × %d)", img.width(), img.height())
    return True
