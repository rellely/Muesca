"""
Uso de CPU, RAM (psutil) y GPU.

GPU: se lee el contador de rendimiento de Windows
"\\GPU Engine(*)\\Utilization Percentage" (el mismo que usa el Administrador
de tareas) con la API PDH vía ctypes. Se suma el uso de todos los procesos
por motor de la GPU y se toma el motor más ocupado. Si el equipo no expone
ese contador, la GPU se muestra como no disponible.
"""
import ctypes
import logging
import re
import time
from dataclasses import dataclass

import psutil
from PySide6.QtCore import QObject, QTimer, Signal

from services import win32

log = logging.getLogger(__name__)


@dataclass
class Uso:
    cpu: float
    gpu: float | None
    ram: float
    ram_usada_gb: float
    ram_total_gb: float
    encendido_s: float


class _GpuPdh:
    PDH_FMT_DOUBLE = 0x00000200
    PDH_MORE_DATA = 0x800007D2

    class _Valor(ctypes.Structure):
        _fields_ = [("CStatus", ctypes.c_uint32), ("doubleValue", ctypes.c_double)]

    class _Elemento(ctypes.Structure):
        pass

    _Elemento._fields_ = [("szName", ctypes.c_wchar_p), ("FmtValue", _Valor)]

    def __init__(self):
        self.pdh = ctypes.WinDLL("pdh")
        self.consulta = ctypes.c_void_p()
        self.contador = ctypes.c_void_p()
        if self.pdh.PdhOpenQueryW(None, None, ctypes.byref(self.consulta)) != 0:
            raise OSError("PdhOpenQuery")
        r = self.pdh.PdhAddEnglishCounterW(self.consulta,
                                           "\\GPU Engine(*)\\Utilization Percentage",
                                           None, ctypes.byref(self.contador))
        if r != 0:
            raise OSError(f"PdhAddEnglishCounter {r:#x}")
        self.pdh.PdhCollectQueryData(self.consulta)

    def leer(self) -> float | None:
        if self.pdh.PdhCollectQueryData(self.consulta) != 0:
            return None
        tam, n = ctypes.c_uint32(0), ctypes.c_uint32(0)
        r = self.pdh.PdhGetFormattedCounterArrayW(self.contador, self.PDH_FMT_DOUBLE,
                                                  ctypes.byref(tam), ctypes.byref(n), None)
        if r & 0xFFFFFFFF != self.PDH_MORE_DATA or tam.value == 0:
            return None
        buf = (ctypes.c_byte * tam.value)()
        r = self.pdh.PdhGetFormattedCounterArrayW(self.contador, self.PDH_FMT_DOUBLE,
                                                  ctypes.byref(tam), ctypes.byref(n), buf)
        if r != 0:
            return None
        elementos = ctypes.cast(buf, ctypes.POINTER(self._Elemento))
        por_motor: dict[str, float] = {}
        for i in range(n.value):
            e = elementos[i]
            if e.FmtValue.CStatus not in (0, 1):  # PDH_CSTATUS_VALID_DATA / NEW_DATA
                continue
            # "pid_123_luid_0x0_0xD1B5_phys_0_eng_3_engtype_3D" -> motor "luid_..._eng_3"
            motor = re.sub(r"^pid_\d+_", "", e.szName or "")
            motor = motor.split("_engtype_")[0]
            por_motor[motor] = por_motor.get(motor, 0.0) + e.FmtValue.doubleValue
        return min(100.0, max(por_motor.values())) if por_motor else 0.0


class ServicioSistema(QObject):
    cambiado = Signal()

    def __init__(self):
        super().__init__()
        self._gpu = None
        if win32.ES_WINDOWS:
            try:
                self._gpu = _GpuPdh()
            except Exception as e:  # noqa: BLE001
                log.info("Uso de GPU no disponible: %s", e)
        psutil.cpu_percent(None)  # la primera lectura siempre es 0
        self.uso = self._medir()
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self._tic)
        self._reloj.start(2000)

    def _medir(self) -> Uso:
        mem = psutil.virtual_memory()
        gpu = None
        if self._gpu is not None:
            try:
                gpu = self._gpu.leer()
            except Exception:  # noqa: BLE001
                log.debug("Lectura de GPU fallida", exc_info=True)
        return Uso(psutil.cpu_percent(None), gpu, mem.percent, mem.used / 2**30,
                   mem.total / 2**30, time.time() - psutil.boot_time())

    def _tic(self) -> None:
        self.uso = self._medir()
        self.cambiado.emit()


_instancia: ServicioSistema | None = None


def servicio() -> ServicioSistema:
    global _instancia
    if _instancia is None:
        _instancia = ServicioSistema()
    return _instancia
