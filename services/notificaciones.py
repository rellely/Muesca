"""
Notificaciones de Windows mostradas en el notch, con UserNotificationListener
(WinRT, vía ctypes). Windows pide permiso la primera vez; si se deniega, se
activa en Configuración > Privacidad y seguridad > Notificaciones.

Se consultan cada 1,5 s las notificaciones del centro de actividades y se
avisa de las nuevas (las que ya estaban al arrancar no se muestran).

IUserNotificationListenerStatics {ff6123cf-4386-4aa3-b73d-b804e5b63b23}: Current = 6
IUserNotificationListener: RequestAccessAsync = 6, GetAccessStatus = 7, GetNotificationsAsync = 10
IUserNotification: Notification = 6, AppInfo = 7, Id = 8
INotification: Visual = 8 · INotificationVisual: GetBinding = 9
INotificationBinding: GetTextElements = 11 · IAdaptiveNotificationText: Text = 6
IAppInfo: DisplayInfo = 8 · IAppDisplayInfo: DisplayName = 6
"""
import ctypes
import logging
import threading
import time
from dataclasses import asdict, dataclass, field

from PySide6.QtCore import QObject, Signal

from services import almacen, win32

log = logging.getLogger(__name__)
CLASE = "Windows.UI.Notifications.Management.UserNotificationListener"
IID_ESTATICAS = "ff6123cf-4386-4aa3-b73d-b804e5b63b23"
TOAST = 1
PERMITIDO = 1


@dataclass
class Notificacion:
    id: int
    app: str
    titulo: str
    texto: str
    fecha: float = field(default_factory=time.time)


HISTORIAL_MAX = 50


class ServicioNotificaciones(QObject):
    nueva = Signal(object)    # Notificacion
    estado = Signal(str)      # "permitido" | "denegado" | "no_disponible"
    cambiado = Signal()       # el historial ha cambiado

    def __init__(self):
        super().__init__()
        self.acceso = "desconocido"
        self.historial: list[Notificacion] = []
        for d in almacen.cargar("notificaciones", []):
            try:
                self.historial.append(Notificacion(**d))
            except TypeError:
                pass
        self.nueva.connect(self._guardar_en_historial)  # en el hilo de la interfaz
        if win32.ES_WINDOWS:
            threading.Thread(target=self._hilo, name="notificaciones", daemon=True).start()

    def _guardar_en_historial(self, nota: Notificacion) -> None:
        self.historial.insert(0, nota)
        del self.historial[HISTORIAL_MAX:]
        almacen.guardar("notificaciones", [asdict(n) for n in self.historial])
        self.cambiado.emit()

    def borrar_historial(self) -> None:
        self.historial = []
        almacen.guardar("notificaciones", [])
        self.cambiado.emit()

    def _leer(self, wr, n) -> Notificacion | None:
        id_ = n.valor(8, ctypes.c_uint32)
        app = ""
        try:
            app = n.objeto(7).objeto(8).cadena(6)  # AppInfo.DisplayInfo.DisplayName
        except Exception:  # noqa: BLE001
            pass
        textos = []
        try:
            visual = n.objeto(6).objeto(8)
            plantilla = wr.hstring("ToastGeneric")
            try:
                salida = ctypes.c_void_p()
                visual.llamar(9, plantilla, ctypes.byref(salida),
                              argtypes=(ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)))
            finally:
                wr.combase.WindowsDeleteString(plantilla)
            if salida.value:
                for t in wr.vector(wr.Objeto(salida.value).objeto(11)):
                    textos.append(t.cadena(6))
        except Exception:  # noqa: BLE001
            log.debug("Notificación sin texto legible", exc_info=True)
        textos = [t.strip() for t in textos if t and t.strip()]
        return Notificacion(id_, app, textos[0] if textos else app, " ".join(textos[1:]))

    def _hilo(self) -> None:
        from services import winrt_ctypes as wr
        try:
            wr.inicializar_hilo()
            oyente = wr.fabrica(CLASE, wr.GUID.de(IID_ESTATICAS)).objeto(6)
            acceso = oyente.valor(7, ctypes.c_int)
            if acceso != PERMITIDO:
                acceso = wr.esperar_valor(oyente.objeto(6), limite_s=120)  # puede mostrar la pregunta
        except Exception:  # noqa: BLE001
            log.exception("No se puede acceder a las notificaciones de Windows")
            self.acceso = "no_disponible"
            self.estado.emit(self.acceso)
            return
        self.acceso = "permitido" if acceso == PERMITIDO else "denegado"
        log.info("Acceso a notificaciones: %s", self.acceso)
        self.estado.emit(self.acceso)
        if acceso != PERMITIDO:
            return
        vistas: set[int] | None = None
        while True:
            try:
                salida = ctypes.c_void_p()
                oyente.llamar(10, ctypes.c_uint32(TOAST), ctypes.byref(salida),
                              argtypes=(ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)))
                lista = wr.vector(wr.esperar(wr.Objeto(salida.value)))
                ids = {n.valor(8, ctypes.c_uint32): n for n in lista}
                if vistas is not None:
                    for id_, n in ids.items():
                        if id_ not in vistas:
                            nota = self._leer(wr, n)
                            if nota is not None:
                                self.nueva.emit(nota)
                vistas = set(ids)
            except Exception:  # noqa: BLE001
                log.debug("Lectura de notificaciones fallida", exc_info=True)
            time.sleep(1.5)


_instancia: ServicioNotificaciones | None = None


def servicio() -> ServicioNotificaciones:
    global _instancia
    if _instancia is None:
        _instancia = ServicioNotificaciones()
    return _instancia
