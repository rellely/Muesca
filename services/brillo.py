"""
Brillo de la pantalla.

- Portátiles (pantalla integrada): WMI (WmiMonitorBrightness /
  WmiSetBrightness), llamado con PowerShell porque WMI no tiene una API C
  sencilla. Solo usa cmdlets CIM, que funcionan aunque PowerShell esté en
  modo restringido (Control inteligente de aplicaciones).
- Monitores externos: DDC/CI con la API de configuración de monitores
  (dxva2.dll). Solo funciona si el monitor tiene DDC/CI activado en su menú.

Las llamadas son lentas (50-300 ms), así que van en un hilo y el valor
pedido se aplica cuando el anterior termina (sin hacer cola).
"""
import ctypes
import logging
import subprocess
import threading
from ctypes import wintypes

from PySide6.QtCore import QObject, Signal

from services import win32

log = logging.getLogger(__name__)
SIN_VENTANA = 0x08000000


def _powershell(orden: str) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", orden],
                       capture_output=True, text=True, timeout=10, creationflags=SIN_VENTANA)
    if r.returncode != 0:
        raise OSError(r.stderr.strip()[:300])
    return r.stdout.strip()


class _Wmi:
    nombre = "WMI"

    def leer(self) -> int:
        return int(_powershell("(Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness "
                               "-ErrorAction Stop | Select-Object -First 1).CurrentBrightness"))

    def poner(self, valor: int) -> None:
        _powershell("Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods "
                    "-ErrorAction Stop | Invoke-CimMethod -MethodName WmiSetBrightness "
                    f"-Arguments @{{Timeout=0; Brightness={int(valor)}}} | Out-Null")


class _PHYSICAL_MONITOR(ctypes.Structure):
    _fields_ = [("hPhysicalMonitor", wintypes.HANDLE), ("szPhysicalMonitorDescription", ctypes.c_wchar * 128)]


class _Ddc:
    nombre = "DDC/CI"

    def __init__(self):
        self.dxva2 = ctypes.WinDLL("dxva2")
        self.user32 = ctypes.WinDLL("user32")
        d = self.dxva2
        d.GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [wintypes.HMONITOR, ctypes.POINTER(wintypes.DWORD)]
        d.GetPhysicalMonitorsFromHMONITOR.argtypes = [wintypes.HMONITOR, wintypes.DWORD,
                                                      ctypes.POINTER(_PHYSICAL_MONITOR)]
        d.DestroyPhysicalMonitors.argtypes = [wintypes.DWORD, ctypes.POINTER(_PHYSICAL_MONITOR)]
        d.GetMonitorBrightness.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.DWORD)] * 3
        d.SetMonitorBrightness.argtypes = [wintypes.HANDLE, wintypes.DWORD]

    def _monitores(self):
        handles = []
        PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                  ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

        def cb(hmon, *_):
            n = wintypes.DWORD()
            if self.dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, ctypes.byref(n)) and n.value:
                arr = (_PHYSICAL_MONITOR * n.value)()
                if self.dxva2.GetPhysicalMonitorsFromHMONITOR(hmon, n.value, arr):
                    handles.append((arr, n.value))
            return True
        self.user32.EnumDisplayMonitors(None, None, PROC(cb), 0)
        return handles

    def _cada_monitor(self, funcion):
        resultados = []
        for arr, n in self._monitores():
            try:
                for i in range(n):
                    r = funcion(arr[i].hPhysicalMonitor)
                    if r is not None:
                        resultados.append(r)
            finally:
                self.dxva2.DestroyPhysicalMonitors(n, arr)
        return resultados

    def leer(self) -> int:
        def uno(h):
            mn, act, mx = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
            if self.dxva2.GetMonitorBrightness(h, ctypes.byref(mn), ctypes.byref(act), ctypes.byref(mx)) \
                    and mx.value > mn.value:
                return round(100 * (act.value - mn.value) / (mx.value - mn.value))
            return None
        valores = self._cada_monitor(uno)
        if not valores:
            raise OSError("ningún monitor responde por DDC/CI")
        return valores[0]

    def poner(self, valor: int) -> None:
        def uno(h):
            mn, act, mx = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
            if self.dxva2.GetMonitorBrightness(h, ctypes.byref(mn), ctypes.byref(act), ctypes.byref(mx)):
                self.dxva2.SetMonitorBrightness(h, mn.value + round((mx.value - mn.value) * valor / 100))
            return True
        self._cada_monitor(uno)


class ServicioBrillo(QObject):
    cambiado = Signal()

    def __init__(self):
        super().__init__()
        self.valor: int | None = None    # None = no se puede controlar
        self._metodo = None
        self._pendiente: int | None = None
        self._ocupado = False
        self._cerrojo = threading.Lock()
        if win32.ES_WINDOWS:
            threading.Thread(target=self._detectar, daemon=True).start()

    @property
    def disponible(self) -> bool:
        return self._metodo is not None

    def _detectar(self) -> None:
        for clase in (_Wmi, _Ddc):
            try:
                metodo = clase()
                self.valor = metodo.leer()
                self._metodo = metodo
                log.info("Brillo controlado por %s (%s %%)", metodo.nombre, self.valor)
                break
            except Exception as e:  # noqa: BLE001
                log.info("Brillo por %s no disponible: %s", clase.nombre, e)
        self.cambiado.emit()

    def refrescar(self) -> None:
        if self._metodo is None or self._ocupado:
            return

        def trabajo():
            try:
                self.valor = self._metodo.leer()
                self.cambiado.emit()
            except Exception:  # noqa: BLE001
                pass
        threading.Thread(target=trabajo, daemon=True).start()

    def poner(self, valor: int) -> None:
        if self._metodo is None:
            return
        self.valor = int(valor)
        with self._cerrojo:
            self._pendiente = int(valor)
            if self._ocupado:
                return  # el hilo en marcha recogerá el último valor
            self._ocupado = True
        threading.Thread(target=self._aplicar, daemon=True).start()

    def _aplicar(self) -> None:
        while True:
            with self._cerrojo:
                valor, self._pendiente = self._pendiente, None
                if valor is None:
                    self._ocupado = False
                    return
            try:
                self._metodo.poner(valor)
            except Exception:  # noqa: BLE001
                log.exception("No se pudo cambiar el brillo")


_instancia: ServicioBrillo | None = None


def servicio() -> ServicioBrillo:
    global _instancia
    if _instancia is None:
        _instancia = ServicioBrillo()
    return _instancia
