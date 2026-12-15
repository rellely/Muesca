"""
Efecto cristal: desenfoque en tiempo real de lo que hay detrás de la ventana.

Se usa SetWindowCompositionAttribute (API no documentada pero estable desde
Windows 10 1803) con ACCENT_ENABLE_ACRYLICBLURBEHIND. Es el único método
que desenfoca EN TIEMPO REAL lo que hay detrás:
  - Mica (DwmSetWindowAttribute DWMWA_SYSTEMBACKDROP_TYPE) solo muestrea el
    fondo de escritorio, no las ventanas de detrás, y exige marco DWM.
  - DwmEnableBlurBehindWindow ya no desenfoca desde Windows 8.

Devuelve el modo conseguido: "acrylic", "blur" o "solido".
"""
import ctypes
import logging

import config
from services import win32

log = logging.getLogger(__name__)

ACCENT_ENABLE_BLURBEHIND = 3          # desenfoque clásico (Windows 10 antiguo)
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4   # Acrylic (Windows 10 1803+ y Windows 11)
WCA_ACCENT_POLICY = 19


class _ACCENT_POLICY(ctypes.Structure):
    _fields_ = [("AccentState", ctypes.c_int),
                ("AccentFlags", ctypes.c_int),
                ("GradientColor", ctypes.c_uint),   # 0xAABBGGRR
                ("AnimationId", ctypes.c_int)]


class _WINCOMPATTRDATA(ctypes.Structure):
    _fields_ = [("Attribute", ctypes.c_int),
                ("Data", ctypes.POINTER(_ACCENT_POLICY)),
                ("SizeOfData", ctypes.c_size_t)]


def _aplicar_accent(hwnd: int, estado: int, color: int) -> bool:
    user32 = ctypes.WinDLL("user32")
    fn = getattr(user32, "SetWindowCompositionAttribute", None)
    if fn is None:
        return False
    politica = _ACCENT_POLICY(estado, 0, color, 0)
    datos = _WINCOMPATTRDATA(WCA_ACCENT_POLICY, ctypes.pointer(politica),
                             ctypes.sizeof(politica))
    return bool(fn(ctypes.c_void_p(hwnd), ctypes.byref(datos)))


def aplicar_cristal(hwnd: int) -> str:
    """Intenta activar el cristal en la ventana. Nunca lanza excepciones."""
    if config.MODO_FONDO == "solido" or not win32.ES_WINDOWS:
        return "solido"
    if not win32.transparencia_activada():
        log.info("Efectos de transparencia desactivados en Windows: fondo sólido")
        return "solido"
    try:
        build = win32.build_windows()
        if build >= 17134 and _aplicar_accent(hwnd, ACCENT_ENABLE_ACRYLICBLURBEHIND,
                                              config.ACRYLIC_TINTE):
            return "acrylic"
        if _aplicar_accent(hwnd, ACCENT_ENABLE_BLURBEHIND, 0):
            return "blur"
    except Exception:  # noqa: BLE001 - cualquier fallo => negro sólido
        log.exception("No se pudo activar el cristal")
    return "solido"
