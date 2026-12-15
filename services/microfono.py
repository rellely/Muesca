"""
Micrófono: silenciar/activar (también con Ctrl+Alt+M desde cualquier app) y
contador de llamada.

- Silencio: Core Audio sobre el micrófono predeterminado de comunicaciones.
- Atajo global: RegisterHotKey en un hilo con su propio bucle de mensajes.
- Llamada: se combinan dos fuentes:
  1) Las sesiones de audio de captura ACTIVAS de todos los micrófonos (lo que
     ve el mezclador de volumen): qué proceso graba ahora mismo. Es la más
     directa (p. ej. Discord).
  2) Lo que Windows apunta para su icono de privacidad en el registro:
  HKCU\\...\\CapabilityAccessManager\\ConsentStore\\microphone
  Una app lo usa ahora si LastUsedTimeStop = 0 y LastUsedTimeStart > 0.
  El contador cuenta desde que la primera app empezó a usarlo.
"""
import ctypes
import ctypes.wintypes
import logging
import os
import threading
import time

import psutil

from PySide6.QtCore import QObject, QTimer, Signal

from services import win32
from services.audio import microfono, procesos_capturando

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
        self._vistos: dict[str, float] = {}
        self._resumen = None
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

    def _apps_por_sesiones(self) -> list[tuple[str, float]]:
        """Apps con sesión de captura activa; el inicio es cuando se vieron por primera vez."""
        try:
            pids = procesos_capturando()
        except OSError:
            log.debug("No se pudieron leer las sesiones de captura", exc_info=True)
            return []
        nombres = set()
        for pid in pids:
            if pid == os.getpid():
                continue  # la propia Muesca (prueba del micrófono)
            try:
                nombres.add(psutil.Process(pid).name().removesuffix(".exe").removesuffix(".EXE"))
            except (psutil.Error, OSError):
                continue
        ahora = time.time()
        for n in list(self._vistos):
            if n not in nombres:
                del self._vistos[n]
        for n in nombres:
            self._vistos.setdefault(n, ahora)
        return [(n, self._vistos[n]) for n in nombres]

    def refrescar(self) -> None:
        silenciado = microfono.silenciado()
        por_registro = _apps_usando_microfono()
        por_sesiones = self._apps_por_sesiones()
        # Unir las dos fuentes (por nombre, sin distinguir mayúsculas), con el inicio más antiguo
        inicios: dict[str, tuple[str, float]] = {}
        for nombre, t in por_registro + por_sesiones:
            clave = nombre.lower()
            if clave not in inicios or t < inicios[clave][1]:
                inicios[clave] = (nombre, t)
        apps = list(inicios.values())
        resumen = (sorted(n for n, _ in por_registro), sorted(n for n, _ in por_sesiones))
        if resumen != self._resumen:
            self._resumen = resumen
            log.info("Micrófono en uso según el registro: %s · según las sesiones de audio: %s", *resumen)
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
