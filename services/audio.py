"""
Volumen y silencio de los dispositivos de audio predeterminados (Core Audio,
vía ctypes): altavoces (render) y micrófono (capture).

Interfaces COM usadas (IID y posición de los métodos según las definiciones
oficiales de Windows):
  IMMDeviceEnumerator  {a95664d2-9614-4f35-a746-de8db63617e6}: GetDefaultAudioEndpoint = 4
  IMMDevice            {d666063f-1587-4e43-81f1-b948e807363f}: Activate = 3
  IAudioEndpointVolume {5cdf2c82-841e-4546-9722-0cf74078229a}:
      SetMasterVolumeLevelScalar = 7, GetMasterVolumeLevelScalar = 9, SetMute = 14, GetMute = 15
Cada llamada abre el dispositivo predeterminado de ese momento: así se sigue
al dispositivo aunque cambies de auriculares a altavoces.
"""
import ctypes
import logging
import time

from services import win32

log = logging.getLogger(__name__)

CLSID_ENUMERADOR = "bcde0395-e52f-467c-8e3d-c4579291692e"
IID_ENUMERADOR = "a95664d2-9614-4f35-a746-de8db63617e6"
IID_VOLUMEN = "5cdf2c82-841e-4546-9722-0cf74078229a"
E_RENDER, E_CAPTURE = 0, 1           # EDataFlow
E_CONSOLE, E_COMMUNICATIONS = 0, 2   # ERole
CLSCTX_ALL = 0x17

if win32.ES_WINDOWS:
    ole32 = ctypes.WinDLL("ole32")
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    ole32.CoCreateInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
                                       ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    ole32.CoCreateInstance.restype = ctypes.c_long
    ole32.PropVariantClear.argtypes = [ctypes.c_void_p]
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]


def _volumen(flujo: int, rol: int):
    """IAudioEndpointVolume del dispositivo predeterminado (o None)."""
    from services.winrt_ctypes import GUID, Objeto, _comprobar
    ole32.CoInitializeEx(None, 0)  # COINIT_MULTITHREADED; si ya estaba, no pasa nada
    salida = ctypes.c_void_p()
    _comprobar(ole32.CoCreateInstance(ctypes.byref(GUID.de(CLSID_ENUMERADOR)), None, CLSCTX_ALL,
                                      ctypes.byref(GUID.de(IID_ENUMERADOR)), ctypes.byref(salida)),
               "CoCreateInstance(MMDeviceEnumerator)")
    enumerador = Objeto(salida.value)
    disp = ctypes.c_void_p()
    hr = enumerador._fn(4, ctypes.c_long, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(
        enumerador.p, flujo, rol, ctypes.byref(disp))
    if hr < 0 or not disp.value:
        return None  # p. ej. no hay micrófono
    dispositivo = Objeto(disp.value)
    vol = ctypes.c_void_p()
    _comprobar(dispositivo._fn(3, ctypes.c_long, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p,
                               ctypes.POINTER(ctypes.c_void_p))(
        dispositivo.p, ctypes.byref(GUID.de(IID_VOLUMEN)), CLSCTX_ALL, None, ctypes.byref(vol)),
        "IMMDevice.Activate")
    return Objeto(vol.value)


IID_PROPIEDADES = "886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"   # IPropertyStore
IID_MEDIDOR = "c02216f6-8c67-4b5b-9d00-d008e73e0064"       # IAudioMeterInformation: GetPeakValue = 3
IID_CLIENTE = "1cb9ad4c-dbfa-4c32-b178-c2f568a703b2"       # IAudioClient
IID_CAPTURA = "c8adbd64-e71e-48a0-a4de-185c395cd317"       # IAudioCaptureClient


def _activar(flujo: int, rol: int, iid: str):
    """Activa una interfaz en el dispositivo predeterminado (o None si no hay)."""
    from services.winrt_ctypes import GUID, Objeto, _comprobar
    ole32.CoInitializeEx(None, 0)
    salida = ctypes.c_void_p()
    _comprobar(ole32.CoCreateInstance(ctypes.byref(GUID.de(CLSID_ENUMERADOR)), None, CLSCTX_ALL,
                                      ctypes.byref(GUID.de(IID_ENUMERADOR)), ctypes.byref(salida)), "enumerador")
    enumerador = Objeto(salida.value)
    disp = ctypes.c_void_p()
    if enumerador._fn(4, ctypes.c_long, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(
            enumerador.p, flujo, rol, ctypes.byref(disp)) < 0 or not disp.value:
        return None
    dispositivo = Objeto(disp.value)
    obj = ctypes.c_void_p()
    _comprobar(dispositivo._fn(3, ctypes.c_long, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p,
                               ctypes.POINTER(ctypes.c_void_p))(
        dispositivo.p, ctypes.byref(GUID.de(iid)), CLSCTX_ALL, None, ctypes.byref(obj)), "Activate")
    return Objeto(obj.value)
PKEY_NOMBRE = ("a45c254e-df1c-4efd-8020-67d146a850e0", 14)  # PKEY_Device_FriendlyName


def _nombre(flujo: int, rol: int) -> str:
    """Nombre del dispositivo predeterminado, p. ej. 'Altavoces (Realtek(R) Audio)'."""
    from services.winrt_ctypes import GUID, Objeto, _comprobar
    ole32.CoInitializeEx(None, 0)
    salida = ctypes.c_void_p()
    _comprobar(ole32.CoCreateInstance(ctypes.byref(GUID.de(CLSID_ENUMERADOR)), None, CLSCTX_ALL,
                                      ctypes.byref(GUID.de(IID_ENUMERADOR)), ctypes.byref(salida)), "enumerador")
    enumerador = Objeto(salida.value)
    disp = ctypes.c_void_p()
    if enumerador._fn(4, ctypes.c_long, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(
            enumerador.p, flujo, rol, ctypes.byref(disp)) < 0 or not disp.value:
        return ""
    dispositivo = Objeto(disp.value)
    almacen = ctypes.c_void_p()
    # IMMDevice.OpenPropertyStore(STGM_READ) = método 4
    _comprobar(dispositivo._fn(4, ctypes.c_long, ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p))(
        dispositivo.p, 0, ctypes.byref(almacen)), "OpenPropertyStore")
    props = Objeto(almacen.value)

    class PROPERTYKEY(ctypes.Structure):
        _fields_ = [("fmtid", GUID), ("pid", ctypes.c_uint32)]

    class PROPVARIANT(ctypes.Structure):
        _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort),
                    ("r3", ctypes.c_ushort), ("puntero", ctypes.c_void_p), ("extra", ctypes.c_void_p)]

    clave = PROPERTYKEY(GUID.de(PKEY_NOMBRE[0]), PKEY_NOMBRE[1])
    valor = PROPVARIANT()
    # IPropertyStore.GetValue = método 5
    _comprobar(props._fn(5, ctypes.c_long, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))(
        props.p, ctypes.byref(clave), ctypes.byref(valor)), "GetValue")
    try:
        return ctypes.wstring_at(valor.puntero) if valor.vt == 31 and valor.puntero else ""  # VT_LPWSTR
    finally:
        ole32.PropVariantClear(ctypes.byref(valor))


class Dispositivo:
    """Altavoces o micrófono predeterminados."""

    def __init__(self, flujo: int, rol: int):
        self._flujo, self._rol = flujo, rol
        self._medidor = None
        self._medidor_hasta = 0.0

    def pico(self) -> float:
        """Nivel de sonido instantáneo (0..1). En el micrófono solo hay nivel si alguna app lo usa."""
        if not win32.ES_WINDOWS:
            return 0.0
        try:
            # Se reutiliza el medidor 2 s (por si cambia el dispositivo predeterminado)
            if self._medidor is None or time.monotonic() > self._medidor_hasta:
                self._medidor = _activar(self._flujo, self._rol, IID_MEDIDOR)
                self._medidor_hasta = time.monotonic() + 2
            return float(self._medidor.valor(3, ctypes.c_float)) if self._medidor else 0.0
        except OSError:
            self._medidor = None
            return 0.0

    def disponible(self) -> bool:
        try:
            return win32.ES_WINDOWS and _volumen(self._flujo, self._rol) is not None
        except OSError:
            return False

    def volumen(self) -> float | None:
        """0..1, o None si no hay dispositivo."""
        try:
            v = _volumen(self._flujo, self._rol) if win32.ES_WINDOWS else None
            return None if v is None else float(v.valor(9, ctypes.c_float))
        except OSError:
            log.debug("No se pudo leer el volumen", exc_info=True)
            return None

    def set_volumen(self, nivel: float) -> None:
        try:
            v = _volumen(self._flujo, self._rol) if win32.ES_WINDOWS else None
            if v is not None:
                v.llamar(7, ctypes.c_float(max(0.0, min(1.0, nivel))), None,
                         argtypes=(ctypes.c_float, ctypes.c_void_p))
        except OSError:
            log.exception("No se pudo cambiar el volumen")

    def nombre(self) -> str:
        try:
            return _nombre(self._flujo, self._rol) if win32.ES_WINDOWS else ""
        except OSError:
            log.debug("No se pudo leer el nombre del dispositivo", exc_info=True)
            return ""

    def silenciado(self) -> bool | None:
        try:
            v = _volumen(self._flujo, self._rol) if win32.ES_WINDOWS else None
            return None if v is None else bool(v.valor(15, ctypes.c_int))
        except OSError:
            return None

    def set_silencio(self, si: bool) -> None:
        try:
            v = _volumen(self._flujo, self._rol) if win32.ES_WINDOWS else None
            if v is not None:
                v.llamar(14, ctypes.c_int(1 if si else 0), None, argtypes=(ctypes.c_int, ctypes.c_void_p))
        except OSError:
            log.exception("No se pudo cambiar el silencio")


altavoces = Dispositivo(E_RENDER, E_CONSOLE)
microfono = Dispositivo(E_CAPTURE, E_COMMUNICATIONS)


class PruebaMicrofono:
    """
    Abre el micrófono unos segundos (como la prueba de Configuración de Windows)
    para que haya nivel que medir. Mientras está abierto, Windows muestra su
    icono de micrófono en uso. Los datos se leen y se descartan.
    IAudioClient: Initialize = 3, GetMixFormat = 8, Start = 10, Stop = 11, GetService = 14
    IAudioCaptureClient: GetBuffer = 3, ReleaseBuffer = 4, GetNextPacketSize = 5
    """

    def __init__(self):
        self._cliente = None
        self._captura = None

    @property
    def activa(self) -> bool:
        return self._cliente is not None

    def empezar(self) -> bool:
        if not win32.ES_WINDOWS or self.activa:
            return self.activa
        from services.winrt_ctypes import GUID, Objeto
        try:
            cliente = _activar(E_CAPTURE, E_COMMUNICATIONS, IID_CLIENTE)
            if cliente is None:
                return False
            formato = ctypes.c_void_p()
            cliente.llamar(8, ctypes.byref(formato), argtypes=(ctypes.POINTER(ctypes.c_void_p),))
            try:
                cliente.llamar(3, 0, 0, ctypes.c_int64(2_000_000), ctypes.c_int64(0), formato, None,
                               argtypes=(ctypes.c_int, ctypes.c_uint, ctypes.c_int64, ctypes.c_int64,
                                         ctypes.c_void_p, ctypes.c_void_p))
            finally:
                ole32.CoTaskMemFree(formato)
            salida = ctypes.c_void_p()
            cliente.llamar(14, ctypes.byref(GUID.de(IID_CAPTURA)), ctypes.byref(salida),
                           argtypes=(ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)))
            self._captura = Objeto(salida.value)
            cliente.llamar(10)
            self._cliente = cliente
            return True
        except OSError:
            log.exception("No se pudo abrir el micrófono para la prueba")
            self.parar()
            return False

    def vaciar(self) -> None:
        """Descartar lo grabado (si no, el búfer se llena)."""
        if self._captura is None:
            return
        try:
            for _ in range(20):
                paquete = self._captura.valor(5, ctypes.c_uint32)
                if not paquete:
                    break
                datos, marcos, banderas = ctypes.c_void_p(), ctypes.c_uint32(), ctypes.c_uint32()
                self._captura.llamar(3, ctypes.byref(datos), ctypes.byref(marcos), ctypes.byref(banderas), None, None,
                                     argtypes=(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                               ctypes.c_void_p, ctypes.c_void_p))
                self._captura.llamar(4, marcos, argtypes=(ctypes.c_uint32,))
        except OSError:
            pass

    def parar(self) -> None:
        if self._cliente is not None:
            try:
                self._cliente.llamar(11)
            except OSError:
                pass
        self._cliente = None
        self._captura = None


# --- Quién está usando el micrófono ahora mismo -------------------------------------
IID_GESTOR_SESIONES = "77aa99a0-1bd6-484f-8bc7-2c654c9a9b6f"   # IAudioSessionManager2
IID_SESION2 = "bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"           # IAudioSessionControl2
SESION_ACTIVA = 1                                               # AudioSessionStateActive


def procesos_capturando() -> set[int]:
    """
    PID de los procesos con una sesión de captura ACTIVA en cualquier micrófono
    (lo mismo que ve el mezclador de volumen). Métodos usados:
      IMMDeviceEnumerator.EnumAudioEndpoints = 3 · IMMDeviceCollection: GetCount = 3, Item = 4
      IAudioSessionManager2.GetSessionEnumerator = 5 · IAudioSessionEnumerator: GetCount = 3, GetSession = 4
      IAudioSessionControl.GetState = 3 · IAudioSessionControl2.GetProcessId = 14
    """
    if not win32.ES_WINDOWS:
        return set()
    from services.winrt_ctypes import GUID, Objeto, _comprobar
    pids: set[int] = set()
    ole32.CoInitializeEx(None, 0)
    salida = ctypes.c_void_p()
    _comprobar(ole32.CoCreateInstance(ctypes.byref(GUID.de(CLSID_ENUMERADOR)), None, CLSCTX_ALL,
                                      ctypes.byref(GUID.de(IID_ENUMERADOR)), ctypes.byref(salida)), "enumerador")
    enumerador = Objeto(salida.value)
    col = ctypes.c_void_p()
    _comprobar(enumerador._fn(3, ctypes.c_long, ctypes.c_int, ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p))(
        enumerador.p, E_CAPTURE, 1, ctypes.byref(col)), "EnumAudioEndpoints")  # 1 = DEVICE_STATE_ACTIVE
    coleccion = Objeto(col.value)
    for i in range(coleccion.valor(3, ctypes.c_uint)):
        try:
            disp = ctypes.c_void_p()
            coleccion.llamar(4, ctypes.c_uint(i), ctypes.byref(disp),
                             argtypes=(ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p)))
            dispositivo = Objeto(disp.value)
            gest = ctypes.c_void_p()
            _comprobar(dispositivo._fn(3, ctypes.c_long, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p,
                                       ctypes.POINTER(ctypes.c_void_p))(
                dispositivo.p, ctypes.byref(GUID.de(IID_GESTOR_SESIONES)), CLSCTX_ALL, None, ctypes.byref(gest)),
                "Activate(IAudioSessionManager2)")
            gestor = Objeto(gest.value)
            sesiones = gestor.objeto(5)
            if sesiones is None:
                continue
            for j in range(sesiones.valor(3, ctypes.c_int)):
                s = ctypes.c_void_p()
                sesiones.llamar(4, ctypes.c_int(j), ctypes.byref(s),
                                argtypes=(ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)))
                if not s.value:
                    continue
                control = Objeto(s.value)
                if control.valor(3, ctypes.c_int) != SESION_ACTIVA:
                    continue
                pid = control.consultar(GUID.de(IID_SESION2)).valor(14, ctypes.c_uint32)
                if pid:
                    pids.add(pid)
        except OSError:
            log.debug("No se pudieron leer las sesiones de un micrófono", exc_info=True)
    return pids
