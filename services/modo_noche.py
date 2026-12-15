"""
Modo noche PROPIO: filtro cálido de pantalla con SetDeviceGammaRamp (gdi32).

La "Luz nocturna" de Windows no tiene API pública, así que no se puede
encender de forma fiable desde otra app. Este filtro es la alternativa:
- Se guarda la rampa original de cada monitor antes de cambiarla, también
  en disco, para poder restaurarla aunque la app se cierre de golpe (al
  volver a arrancar se restaura).
- Se quita siempre al salir de la app.
- No tiene efecto en monitores con HDR activado (Windows ignora la rampa).
"""
import ctypes
import json
import logging
from ctypes import wintypes

from PySide6.QtCore import QObject, Signal

import config
from services import win32
from services.rutas import carpeta_datos

log = logging.getLogger(__name__)
_ARCHIVO = "gamma_original.json"


class _RAMPA(ctypes.Structure):
    _fields_ = [("rojo", wintypes.WORD * 256), ("verde", wintypes.WORD * 256), ("azul", wintypes.WORD * 256)]


class _MONITORINFOEX(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", ctypes.c_wchar * 32)]


def _pantallas() -> list[str]:
    user32 = ctypes.WinDLL("user32")
    nombres = []
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                              ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFOEX)]

    def cb(hmon, *_):
        info = _MONITORINFOEX()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            nombres.append(info.szDevice)
        return True
    user32.EnumDisplayMonitors(None, None, PROC(cb), 0)
    return nombres


def _con_dc(pantalla: str, funcion):
    gdi32 = ctypes.WinDLL("gdi32")
    gdi32.CreateDCW.restype = wintypes.HDC
    gdi32.CreateDCW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.GetDeviceGammaRamp.argtypes = [wintypes.HDC, ctypes.c_void_p]
    gdi32.SetDeviceGammaRamp.argtypes = [wintypes.HDC, ctypes.c_void_p]
    dc = gdi32.CreateDCW(None, pantalla, None, None)
    if not dc:
        return None
    try:
        return funcion(gdi32, dc)
    finally:
        gdi32.DeleteDC(dc)


class ServicioModoNoche(QObject):
    cambiado = Signal()

    def __init__(self):
        super().__init__()
        self.activo = False
        self._originales: dict[str, list[list[int]]] = {}
        self._restaurar_pendiente()

    def _restaurar_pendiente(self) -> None:
        """Si la app se cerró de golpe con el filtro puesto, quitarlo ahora."""
        ruta = carpeta_datos() / _ARCHIVO
        if not ruta.exists() or not win32.ES_WINDOWS:
            return
        try:
            self._originales = json.loads(ruta.read_text())
            self._aplicar_originales()
            log.info("Restaurada la rampa de color tras un cierre inesperado")
        except (OSError, ValueError):
            log.exception("No se pudo restaurar la rampa de color guardada")
        ruta.unlink(missing_ok=True)
        self._originales = {}

    def alternar(self) -> None:
        self.desactivar() if self.activo else self.activar()

    def activar(self) -> None:
        if not win32.ES_WINDOWS or self.activo:
            return
        self._originales = {}
        for pantalla in _pantallas():
            def leer(gdi32, dc):
                r = _RAMPA()
                return [list(r.rojo), list(r.verde), list(r.azul)] if gdi32.GetDeviceGammaRamp(dc, ctypes.byref(r)) else None
            original = _con_dc(pantalla, leer)
            if original:
                self._originales[pantalla] = original
        if not self._originales:
            log.warning("No se pudo leer la rampa de color de ninguna pantalla")
            return
        (carpeta_datos() / _ARCHIVO).write_text(json.dumps(self._originales))
        ok = False
        for pantalla, (r, g, b) in self._originales.items():
            for intensidad in (config.MODO_NOCHE_INTENSIDAD, config.MODO_NOCHE_INTENSIDAD * 0.6):
                rampa = _RAMPA()
                for i in range(256):
                    rampa.rojo[i] = r[i]
                    rampa.verde[i] = int(g[i] * (1 - 0.35 * intensidad))
                    rampa.azul[i] = int(b[i] * (1 - 0.75 * intensidad))
                # Windows rechaza rampas "demasiado extremas": si falla, se prueba más suave
                if _con_dc(pantalla, lambda gdi32, dc: gdi32.SetDeviceGammaRamp(dc, ctypes.byref(rampa))):
                    ok = True
                    break
        self.activo = ok
        if not ok:
            log.warning("Windows no aceptó el filtro de color (¿HDR activado?)")
            self.desactivar()
        self.cambiado.emit()

    def _aplicar_originales(self) -> None:
        for pantalla, (r, g, b) in self._originales.items():
            rampa = _RAMPA()
            for i in range(256):
                rampa.rojo[i], rampa.verde[i], rampa.azul[i] = r[i], g[i], b[i]
            _con_dc(pantalla, lambda gdi32, dc: gdi32.SetDeviceGammaRamp(dc, ctypes.byref(rampa)))

    def desactivar(self) -> None:
        if self._originales:
            self._aplicar_originales()
        self._originales = {}
        (carpeta_datos() / _ARCHIVO).unlink(missing_ok=True)
        if self.activo:
            self.activo = False
            self.cambiado.emit()


_instancia: ServicioModoNoche | None = None


def servicio() -> ServicioModoNoche:
    global _instancia
    if _instancia is None:
        _instancia = ServicioModoNoche()
    return _instancia
