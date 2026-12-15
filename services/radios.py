"""
Wi-Fi y Bluetooth: encender/apagar la radio con la API WinRT
Windows.Devices.Radios (vía ctypes, sin paquetes). Es el mismo interruptor
que el de los ajustes rápidos de Windows: no desconecta redes ni
dispositivos concretos.

IRadioStatics {5fb6a12e-67cb-46ae-aae9-65919f86eff4}: GetRadiosAsync = 6, RequestAccessAsync = 9
IRadio        {252118df-b33e-416a-875f-1cf38ae2d83e}: SetStateAsync = 6, State = 9, Name = 10, Kind = 11
"""
import ctypes
import logging
import queue
import threading

from PySide6.QtCore import QObject, Signal

from services import win32

log = logging.getLogger(__name__)
WIFI, BLUETOOTH = 1, 3          # RadioKind
ENCENDIDA, APAGADA = 1, 2       # RadioState
CLASE = "Windows.Devices.Radios.Radio"
IID_ESTATICAS = "5fb6a12e-67cb-46ae-aae9-65919f86eff4"


class ServicioRadios(QObject):
    cambiado = Signal()

    def __init__(self):
        super().__init__()
        self.estados: dict[int, bool] = {}    # tipo -> encendida (solo los que existen)
        self._cola: queue.Queue = queue.Queue()
        if win32.ES_WINDOWS:
            threading.Thread(target=self._hilo, name="radios", daemon=True).start()

    def existe(self, tipo: int) -> bool:
        return tipo in self.estados

    def encendida(self, tipo: int) -> bool:
        return self.estados.get(tipo, False)

    def alternar(self, tipo: int) -> None:
        self._cola.put(("poner", tipo, not self.encendida(tipo)))

    def refrescar(self) -> None:
        self._cola.put(("leer",))

    def _hilo(self) -> None:
        from services import winrt_ctypes as wr
        try:
            wr.inicializar_hilo()
            estaticas = wr.fabrica(CLASE, wr.GUID.de(IID_ESTATICAS))
            acceso = wr.esperar_valor(estaticas.objeto(9))  # RequestAccessAsync
            log.info("Acceso a radios: %s (1 = permitido)", acceso)
        except Exception:  # noqa: BLE001
            log.exception("API de radios no disponible")
            return
        orden = ("leer",)
        while True:
            try:
                radios = wr.vector(wr.esperar(estaticas.objeto(6)))  # GetRadiosAsync
                if orden[0] == "poner":
                    _, tipo, encender = orden
                    for r in radios:
                        if r.valor(11, ctypes.c_int) == tipo:
                            salida = ctypes.c_void_p()
                            r.llamar(6, ctypes.c_int(ENCENDIDA if encender else APAGADA), ctypes.byref(salida),
                                     argtypes=(ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)))
                            resultado = wr.esperar_valor(wr.Objeto(salida.value), limite_s=10)
                            if resultado != 1:
                                log.warning("Windows no permitió cambiar la radio (estado %s)", resultado)
                estados = {}
                for r in radios:
                    tipo = r.valor(11, ctypes.c_int)
                    if tipo in (WIFI, BLUETOOTH):
                        estados[tipo] = estados.get(tipo, False) or r.valor(9, ctypes.c_int) == ENCENDIDA
                if estados != self.estados:
                    self.estados = estados
                    self.cambiado.emit()
            except Exception:  # noqa: BLE001
                log.exception("Error con las radios")
            try:
                orden = self._cola.get(timeout=5)  # releer cada 5 s por si cambian fuera
            except queue.Empty:
                orden = ("leer",)


_instancia: ServicioRadios | None = None


def servicio() -> ServicioRadios:
    global _instancia
    if _instancia is None:
        _instancia = ServicioRadios()
    return _instancia
