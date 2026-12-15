"""
Micrófono: silenciar/activar (también con Ctrl+Alt+M desde cualquier app) y
contador de llamada.

- Silencio: Core Audio sobre el micrófono predeterminado de comunicaciones.
- Atajo global: RegisterHotKey en un hilo con su propio bucle de mensajes.
- Llamada: Windows apunta qué app está usando el micrófono (es lo que usa su
  icono de privacidad) en el registro:
  HKCU\\...\\CapabilityAccessManager\\ConsentStore\\microphone
  Una app lo usa ahora si LastUsedTimeStop = 0 y LastUsedTimeStart > 0.
  El contador cuenta desde que la primera app empezó a usarlo.
"""
import ctypes
import ctypes.wintypes
import logging
import threading
import time

from PySide6.QtCore import QObject, QTimer, Signal

from services import win32
from services.audio import microfono

log = logging.getLogger(__name__)

CLAVE = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
_DE_1601_A_1970 = 116_444_736_000_000_000
MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x1, 0x2, 0x4000
WM_HOTKEY = 0x0312


def _apps_usando_microfono() -> list[tuple[str, float]]:
    """[(nombre de la app, inicio en segundos desde 1970)] de las apps que lo usan ahora."""
    if not win32.ES_WINDOWS:
        return []
    import winreg
    resultado = []

    def revisar(ruta: str, nombre_de) -> None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ruta) as k:
                i = 0
                while True:
                    try:
                        sub = winreg.EnumKey(k, i)
                    except OSError:
                        break
                    i += 1
                    if sub == "NonPackaged":
                        continue
                    try:
                        with winreg.OpenKey(k, sub) as app:
                            inicio = winreg.QueryValueEx(app, "LastUsedTimeStart")[0]
                            fin = winreg.QueryValueEx(app, "LastUsedTimeStop")[0]
                    except OSError:
                        continue
                    nombre = nombre_de(sub)
                    if nombre.lower() in ("python", "pythonw"):
                        continue  # la propia Muesca (prueba del micrófono)
                    if inicio and not fin:
                        resultado.append((nombre, (inicio - _DE_1601_A_1970) / 1e7))
        except OSError:
            pass

    # Apps de la Tienda: "MicrosoftTeams_8wekyb3d8bbwe" -> "MicrosoftTeams"
    revisar(CLAVE, lambda s: s.split("_")[0])
    # Programas clásicos: "C:#Program Files#Zoom#bin#Zoom.exe" -> "Zoom"
    revisar(CLAVE + r"\NonPackaged", lambda s: s.split("#")[-1].removesuffix(".exe").removesuffix(".EXE"))
    return resultado


class ServicioMicrofono(QObject):
    cambiado = Signal()
    _atajo = Signal()

    def __init__(self):
        super().__init__()
        self.silenciado: bool | None = None   # None = no hay micrófono
        self.en_uso = False
        self.apps: list[str] = []
        self.desde = 0.0
        self._atajo.connect(self.alternar)
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self.refrescar)
        self._reloj.start(2000)
        self.refrescar()
        if win32.ES_WINDOWS:
            threading.Thread(target=self._hilo_atajo, name="atajo-microfono", daemon=True).start()

    def alternar(self) -> None:
        actual = microfono.silenciado()
        if actual is None:
            return
        microfono.set_silencio(not actual)
        self.refrescar()

    def refrescar(self) -> None:
        silenciado = microfono.silenciado()
        apps = _apps_usando_microfono()
        en_uso = bool(apps)
        desde = min(t for _, t in apps) if apps else 0.0
        nombres = sorted({n for n, _ in apps})
        if (silenciado, en_uso, nombres, desde) != (self.silenciado, self.en_uso, self.apps, self.desde):
            self.silenciado, self.en_uso, self.apps, self.desde = silenciado, en_uso, nombres, desde
            self.cambiado.emit()

    def duracion(self) -> float:
        return max(0.0, time.time() - self.desde) if self.en_uso else 0.0

    def _hilo_atajo(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        if not user32.RegisterHotKey(None, 1, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("M")):
            log.warning("No se pudo registrar Ctrl+Alt+M (¿lo usa otra aplicación?)")
            return
        log.info("Atajo Ctrl+Alt+M registrado")
        msg = ctypes.wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                log.info("Ctrl+Alt+M pulsado")
                self._atajo.emit()


_instancia: ServicioMicrofono | None = None


def servicio() -> ServicioMicrofono:
    global _instancia
    if _instancia is None:
        _instancia = ServicioMicrofono()
    return _instancia
