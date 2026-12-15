"""
Utilidades Win32 mediante ctypes (sin dependencias extra).

Todas las funciones son seguras fuera de Windows: simplemente no hacen nada.
Así la app se puede abrir en otro sistema para probar el diseño.
"""
import ctypes
import logging
import sys

ES_WINDOWS = sys.platform == "win32"
log = logging.getLogger(__name__)

if ES_WINDOWS:
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    dwmapi = ctypes.WinDLL("dwmapi")

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    gdi32.CreatePolygonRgn.argtypes = [ctypes.POINTER(POINT), ctypes.c_int, ctypes.c_int]
    gdi32.CreatePolygonRgn.restype = wintypes.HRGN
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
    user32.SetWindowRgn.restype = ctypes.c_int
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    dwmapi.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD,
                                             ctypes.c_void_p, wintypes.DWORD]

    HWND_TOPMOST = wintypes.HWND(-1)
    SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
    WINDING = 2

    # Atributos DWM de Windows 11 (en Windows 10 fallan sin consecuencias)
    DWMWA_WINDOW_CORNER_PREFERENCE = 33
    DWMWCP_DONOTROUND = 1
    DWMWA_BORDER_COLOR = 34
    DWMWA_COLOR_NONE = 0xFFFFFFFE


def build_windows() -> int:
    """Número de compilación de Windows (0 si no es Windows)."""
    if not ES_WINDOWS:
        return 0
    return sys.getwindowsversion().build


def aplicar_region(hwnd: int, puntos: list[tuple[int, int]]) -> bool:
    """
    Recorta la ventana a un polígono (coordenadas en píxeles FÍSICOS,
    relativas a la esquina de la ventana). Fuera del polígono la ventana
    no existe: no se pinta, no se desenfoca y los clics pasan a lo de debajo.
    """
    if not ES_WINDOWS or len(puntos) < 3:
        return False
    arr = (POINT * len(puntos))(*[POINT(x, y) for x, y in puntos])
    hrgn = gdi32.CreatePolygonRgn(arr, len(puntos), WINDING)
    if not hrgn:
        return False
    # Si SetWindowRgn tiene éxito, Windows se queda la región: no hay que borrarla.
    if user32.SetWindowRgn(hwnd, hrgn, True) == 0:
        gdi32.DeleteObject(hrgn)
        return False
    return True


def forzar_encima(hwnd: int) -> None:
    """Reafirma la ventana como 'siempre encima' sin robar el foco."""
    if ES_WINDOWS:
        user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)


def quitar_adornos_dwm(hwnd: int) -> None:
    """En Windows 11: sin esquinas redondeadas ni borde automáticos de DWM."""
    if not ES_WINDOWS:
        return
    for attr, valor in ((DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_DONOTROUND),
                        (DWMWA_BORDER_COLOR, DWMWA_COLOR_NONE)):
        v = ctypes.c_uint(valor)
        dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))


def transparencia_activada() -> bool:
    """Lee 'Efectos de transparencia' de Configuración > Personalización > Colores."""
    if not ES_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            valor, _ = winreg.QueryValueEx(k, "EnableTransparency")
            return bool(valor)
    except OSError:
        return True  # si no existe la clave, Windows la trata como activada
