"""
Efecto cristal: desenfoque en tiempo real de lo que hay detrás del notch.

Por qué NO se usa Acrylic/Mica de Windows
-----------------------------------------
Acrylic (SetWindowCompositionAttribute) siempre desenfoca el RECTÁNGULO
completo de la ventana: ignora la región de SetWindowRgn (comprobado en
Windows 10 y 11). Mica solo muestrea el fondo de escritorio. Con ninguno
se puede tener la forma del notch.

Cómo se hace
------------
1. La ventana se excluye de las capturas de pantalla
   (SetWindowDisplayAffinity + WDA_EXCLUDEFROMCAPTURE, Windows 10 2004+).
   Así, al capturar la pantalla, se ve lo que hay DEBAJO del notch.
2. Un hilo aparte captura con GDI (BitBlt) solo el rectángulo de la forma,
   15-30 veces por segundo, y lo desenfoca (reducción + ampliación suave en
   varios pasos, < 1 ms). La ventana lo pinta recortado a la forma, con
   bordes suavizados.
   El hilo es necesario porque BitBlt de la pantalla espera al siguiente
   fotograma de Windows (~16 ms): en el hilo principal entrecortaría las
   animaciones. Esa espera no gasta CPU.

Efecto secundario: el notch no aparece en capturas, grabaciones ni al
compartir pantalla. Si falla la exclusión, se usa negro sólido (capturar
sin excluirse se vería a sí mismo).
"""
import ctypes
import logging
import threading
import time

from PySide6.QtCore import QRect, QThread, Qt, Signal
from PySide6.QtGui import QImage

import config
from services import win32

log = logging.getLogger(__name__)

WDA_EXCLUDEFROMCAPTURE = 0x11


def preparar(hwnd: int) -> str:
    """Prepara la ventana. Devuelve "desenfoque" o "solido". Nunca lanza excepciones."""
    if config.MODO_FONDO == "solido" or not win32.ES_WINDOWS:
        return "solido"
    if not win32.transparencia_activada():
        log.info("Efectos de transparencia desactivados en Windows: fondo sólido")
        return "solido"
    if win32.build_windows() < 19041:
        log.info("Windows anterior a 2004: no se puede excluir de capturas, fondo sólido")
        return "solido"
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.SetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        if user32.SetWindowDisplayAffinity(ctypes.c_void_p(hwnd), WDA_EXCLUDEFROMCAPTURE):
            return "desenfoque"
        log.warning("SetWindowDisplayAffinity falló (error %s)", ctypes.get_last_error())
    except Exception:  # noqa: BLE001
        log.exception("No se pudo preparar el desenfoque")
    return "solido"


def quitar(hwnd: int) -> None:
    """Deshacer preparar(): la ventana vuelve a salir en capturas y grabaciones."""
    if win32.ES_WINDOWS:
        user32 = ctypes.WinDLL("user32")
        user32.SetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        user32.SetWindowDisplayAffinity(ctypes.c_void_p(hwnd), 0)  # WDA_NONE


def desenfocar(img: QImage) -> QImage:
    """Desenfoque aproximado: reducir mucho y ampliar en pasos con filtrado bilineal."""
    w, h = img.width(), img.height()
    f = config.DESENFOQUE_FACTOR
    suave = Qt.TransformationMode.SmoothTransformation
    libre = Qt.AspectRatioMode.IgnoreAspectRatio
    peq = img.scaled(max(1, w // f), max(1, h // f), libre, suave)
    # Ampliar de 2 en 2 suaviza mucho mejor que de golpe (sin "cuadros")
    while peq.width() * 2 < w:
        peq = peq.scaled(peq.width() * 2, peq.height() * 2, libre, suave)
    return peq.scaled(w, h, libre, suave)


class _CapturaGDI:
    """Captura de una zona de la pantalla con BitBlt en un DIB reutilizable."""

    def __init__(self):
        from ctypes import wintypes
        self.u = ctypes.WinDLL("user32")
        self.g = ctypes.WinDLL("gdi32")
        self.u.GetDC.restype = wintypes.HDC
        self.u.GetDC.argtypes = [wintypes.HWND]
        self.u.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        self.g.CreateCompatibleDC.restype = wintypes.HDC
        self.g.CreateCompatibleDC.argtypes = [wintypes.HDC]
        self.g.CreateDIBSection.restype = wintypes.HBITMAP
        self.g.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, ctypes.c_uint,
                                            ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE,
                                            wintypes.DWORD]
        self.g.SelectObject.restype = wintypes.HGDIOBJ
        self.g.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        self.g.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        self.g.DeleteDC.argtypes = [wintypes.HDC]
        self.g.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, wintypes.HDC, ctypes.c_int, ctypes.c_int,
                                  wintypes.DWORD]
        self.pantalla = self.u.GetDC(None)
        self.memoria = self.g.CreateCompatibleDC(self.pantalla)
        self.bmp = None
        self.bits = ctypes.c_void_p()
        self.tam = (0, 0)

    def _preparar_dib(self, w: int, h: int) -> None:
        if self.tam == (w, h):
            return
        if self.bmp:
            self.g.DeleteObject(self.bmp)
        # BITMAPINFOHEADER de 32 bits, de arriba abajo (altura negativa)
        datos = bytearray(40)
        datos[0:4] = (40).to_bytes(4, "little")
        datos[4:8] = w.to_bytes(4, "little", signed=True)
        datos[8:12] = (-h).to_bytes(4, "little", signed=True)
        datos[12:14] = (1).to_bytes(2, "little")
        datos[14:16] = (32).to_bytes(2, "little")
        info = (ctypes.c_char * 44).from_buffer_copy(bytes(datos) + bytes(4))
        self.bmp = self.g.CreateDIBSection(self.memoria, ctypes.byref(info), 0,
                                           ctypes.byref(self.bits), None, 0)
        self.g.SelectObject(self.memoria, self.bmp)
        self.tam = (w, h)

    def capturar(self, r: QRect) -> QImage:
        w, h = r.width(), r.height()
        self._preparar_dib(w, h)
        self.g.BitBlt(self.memoria, 0, 0, w, h, self.pantalla, r.x(), r.y(), 0x00CC0020)
        self.g.GdiFlush()
        crudo = ctypes.string_at(self.bits, w * h * 4)
        return QImage(crudo, w, h, w * 4, QImage.Format.Format_RGB32).copy()

    def cerrar(self) -> None:
        if self.bmp:
            self.g.DeleteObject(self.bmp)
        self.g.DeleteDC(self.memoria)
        self.u.ReleaseDC(None, self.pantalla)


class HiloCristal(QThread):
    """
    Captura y desenfoca en segundo plano la zona que se le indique.
    Emite `listo(imagen, zona)`: `zona` es el mismo objeto que se pasó a
    `set_zona`, para que la ventana sepa dónde pintar la imagen.
    """

    listo = Signal(QImage, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cerrojo = threading.Lock()
        self._zona_fisica: QRect | None = None
        self._etiqueta = None
        self._fps = config.FPS_CRISTAL_CERRADO
        self._seguir = True
        self.cpu_ms_por_captura = 0.0

    def set_zona(self, zona_fisica: QRect, etiqueta) -> None:
        with self._cerrojo:
            self._zona_fisica, self._etiqueta = QRect(zona_fisica), etiqueta

    def set_fps(self, fps: int) -> None:
        self._fps = fps

    def detener(self) -> None:
        self._seguir = False
        self.wait(1000)

    def run(self) -> None:
        gdi = _CapturaGDI()
        medidas: list[float] = []
        try:
            while self._seguir:
                inicio = time.perf_counter()
                with self._cerrojo:
                    zona, etiqueta = self._zona_fisica, self._etiqueta
                if zona is not None and zona.width() > 0 and zona.height() > 0:
                    cpu0 = time.thread_time()
                    img = desenfocar(gdi.capturar(zona))
                    self.listo.emit(img, etiqueta)
                    if len(medidas) < 60:
                        medidas.append((time.thread_time() - cpu0) * 1000)
                        if len(medidas) == 60:
                            self.cpu_ms_por_captura = sum(medidas) / 60
                            log.info("Cristal: %.1f ms de CPU por captura", self.cpu_ms_por_captura)
                espera = 1.0 / max(1, self._fps) - (time.perf_counter() - inicio)
                if espera > 0:
                    time.sleep(espera)
        except Exception:  # noqa: BLE001
            log.exception("El hilo del cristal ha fallado")
        finally:
            gdi.cerrar()
