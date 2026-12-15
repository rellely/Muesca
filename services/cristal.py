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
2. Unas 30 veces por segundo se captura solo el rectángulo de la forma,
   se desenfoca (reducción + ampliación suave en varios pasos, muy barato)
   y se pinta recortado a la forma, con bordes suavizados.

Efecto secundario: el notch no aparece en capturas, grabaciones ni al
compartir pantalla. Si falla la exclusión, se usa negro sólido (capturar
sin excluirse se vería a sí mismo).
"""
import ctypes
import logging

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPixmap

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


def _desenfocar(img: QImage) -> QImage:
    """Desenfoque aproximado: reducir mucho y ampliar en pasos con filtrado bilineal."""
    w, h = img.width(), img.height()
    f = config.DESENFOQUE_FACTOR
    peq = img.scaled(max(1, w // f), max(1, h // f), Qt.AspectRatioMode.IgnoreAspectRatio,
                     Qt.TransformationMode.SmoothTransformation)
    # Ampliar de 2 en 2 suaviza mucho mejor que de golpe (sin "cuadros")
    while peq.width() * 2 < w:
        peq = peq.scaled(peq.width() * 2, peq.height() * 2, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    return peq.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                      Qt.TransformationMode.SmoothTransformation)


def capturar_desenfocado(rect_global: QRect) -> QPixmap | None:
    """Captura el rectángulo (coordenadas lógicas globales) y lo devuelve desenfocado."""
    pantalla = QGuiApplication.screenAt(rect_global.center()) or QGuiApplication.primaryScreen()
    g = pantalla.geometry()
    r = rect_global.translated(-g.topLeft())  # grabWindow(0) usa coordenadas de la pantalla
    pix = pantalla.grabWindow(0, r.x(), r.y(), r.width(), r.height())
    if pix.isNull():
        return None
    resultado = QPixmap.fromImage(_desenfocar(pix.toImage()))
    resultado.setDevicePixelRatio(pix.devicePixelRatio())
    return resultado
