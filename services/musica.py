"""
Música de cualquier app mediante los controles de medios de Windows
(GlobalSystemMediaTransportControlsSessionManager): Spotify, navegadores,
reproductores... Todo lo que aparece en el panel de volumen de Windows.

Se usa la API WinRT directamente con ctypes (services/winrt_ctypes.py) y
no los paquetes `winrt`/`winsdk`: su .pyd sin firmar lo bloquea el
"Control inteligente de aplicaciones" de Windows 11.

Funcionamiento: un hilo consulta todas las sesiones cada 0,5 s (o justo
después de un botón) y emite `cambiado(EstadoMusica | None)`. La posición
se manda con la marca de tiempo en que se midió, y la interfaz la
extrapola para que la barra avance con suavidad.
"""
import ctypes
import logging
import queue
import threading
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal

from services import win32

log = logging.getLogger(__name__)

INTERVALO_S = 0.5
_DE_1601_A_1970 = 116_444_736_000_000_000  # en unidades de 100 ns

# --- Interfaces WinRT (IID y posición de cada método en la vtable) ---------------
CLASE_GESTOR = "Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager"
IID_GESTOR_ESTATICAS = "2050c4ee-11a0-57de-aed7-c97c70338245"
G_REQUEST_ASYNC = 6                         # IGlobalSystemMediaTransportControlsSessionManagerStatics
G_SESION_ACTUAL, G_SESIONES = 6, 7          # ...SessionManager
S_APP, S_PROPIEDADES, S_LINEA, S_INFO = 6, 7, 8, 9   # ...Session
S_SIGUIENTE, S_ANTERIOR, S_PLAY_PAUSA, S_POSICION = 16, 17, 20, 24
P_TITULO, P_ARTISTA_ALBUM, P_ARTISTA, P_ALBUM, P_MINIATURA = 6, 8, 9, 10, 15  # ...MediaProperties
I_CONTROLES, I_ESTADO, I_VELOCIDAD = 6, 7, 10                                 # ...PlaybackInfo
C_SIGUIENTE, C_ANTERIOR, C_POSICION = 12, 13, 20                              # ...PlaybackControls
L_INICIO, L_FIN, L_POSICION, L_ACTUALIZADO = 6, 7, 10, 11                     # ...TimelineProperties
V_GET_AT, V_TAMANO = 6, 7                   # IVectorView<T>
REPRODUCIENDO = 4                           # GlobalSystemMediaTransportControlsSessionPlaybackStatus.Playing


@dataclass
class EstadoMusica:
    titulo: str
    artista: str
    album: str
    app: str                 # nombre legible de la app de origen
    reproduciendo: bool
    posicion: float          # segundos, en el instante `medido`
    duracion: float          # segundos (0 = desconocida)
    medido: float            # time.monotonic() de la medición
    puede_buscar: bool
    puede_anterior: bool
    puede_siguiente: bool
    caratula: bytes | None   # imagen (PNG/JPG) o None
    clave: tuple             # identifica la canción

    def posicion_actual(self) -> float:
        """Posición extrapolada a este instante."""
        pos = self.posicion
        if self.reproduciendo:
            pos += time.monotonic() - self.medido
        return max(0.0, min(pos, self.duracion)) if self.duracion > 0 else max(0.0, pos)


_NOMBRES_APP = {
    "spotify": "Spotify", "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox",
    "opera": "Opera", "brave": "Brave", "vlc": "VLC", "zunemusic": "Reproductor multimedia",
    "microsoft.media.player": "Reproductor multimedia", "applemusic": "Apple Music",
    "itunes": "iTunes", "foobar2000": "foobar2000", "musicbee": "MusicBee", "tidal": "TIDAL",
    "deezer": "Deezer", "amazonmusic": "Amazon Music",
}


def nombre_app(aumid: str) -> str:
    """'Spotify.exe' o 'SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify' -> 'Spotify'."""
    bajo = (aumid or "").lower()
    for clave, nombre in _NOMBRES_APP.items():
        if clave in bajo:
            return nombre
    base = (aumid or "").split("!")[-1].split("\\")[-1]
    return base.removesuffix(".exe").removesuffix(".EXE") or "Multimedia"


class ServicioMusica(QObject):
    cambiado = Signal(object)  # EstadoMusica | None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cola: queue.Queue = queue.Queue()
        self._seguir = True
        self._caratula: tuple[tuple, bytes | None, int] = ((), None, 0)  # clave, datos, intentos
        self._inicio_s = 0.0  # start_time de la línea de tiempo (para buscar)
        self._gestor = None
        self._sesion = None   # sesión mostrada (a ella van los botones)
        self._resumen = None  # para registrar solo cuando cambian las sesiones
        self._errores: set[str] = set()
        if win32.ES_WINDOWS:
            threading.Thread(target=self._hilo, name="musica", daemon=True).start()

    def detener(self) -> None:
        self._seguir = False

    # ----------------------------------------------------------- comandos
    def anterior(self) -> None:
        self._cola.put(("anterior",))

    def play_pausa(self) -> None:
        self._cola.put(("play_pausa",))

    def siguiente(self) -> None:
        self._cola.put(("siguiente",))

    def buscar(self, segundos: float) -> None:
        self._cola.put(("buscar", segundos))

    def _comando(self, accion: str, *args) -> None:
        from services import winrt_ctypes as wr
        sesion = self._sesion
        if sesion is None:
            return
        try:
            if accion == "buscar":
                ticks = int((args[0] + self._inicio_s) * 10_000_000)  # unidades de 100 ns
                salida = ctypes.c_void_p()
                sesion.llamar(S_POSICION, ctypes.c_int64(ticks), ctypes.byref(salida),
                              argtypes=(ctypes.c_int64, ctypes.POINTER(ctypes.c_void_p)))
                operacion = wr.Objeto(salida.value)
            else:
                indice = {"anterior": S_ANTERIOR, "siguiente": S_SIGUIENTE,
                          "play_pausa": S_PLAY_PAUSA}[accion]
                operacion = sesion.objeto(indice)
            wr.esperar_bool(operacion)
        except Exception:  # noqa: BLE001
            log.exception("Comando de música '%s' fallido", accion)

    # -------------------------------------------------------------- lectura
    def _hilo(self) -> None:
        try:
            from services import winrt_ctypes as wr
            wr.inicializar_hilo()
            estaticas = wr.fabrica(CLASE_GESTOR, wr.GUID.de(IID_GESTOR_ESTATICAS))
            self._gestor = wr.esperar(estaticas.objeto(G_REQUEST_ASYNC))
        except Exception:  # noqa: BLE001
            log.exception("No se pudo acceder a los controles de medios de Windows: no habrá música")
            return
        log.info("Servicio de música listo")
        while self._seguir:
            try:
                orden = self._cola.get(timeout=INTERVALO_S)
            except queue.Empty:
                orden = None
            if orden is not None:
                self._comando(*orden)
                time.sleep(0.15)  # dar tiempo a la app a aplicar el cambio
            self._publicar()

    def _publicar(self) -> None:
        try:
            estado = self._leer()
        except Exception as e:  # noqa: BLE001 - la app de origen puede cerrarse a mitad
            clave = repr(e)
            if clave not in self._errores:  # registrar cada error distinto una sola vez
                self._errores.add(clave)
                log.warning("Lectura de música fallida", exc_info=True)
            estado = None
        try:
            self.cambiado.emit(estado)
        except RuntimeError:  # la app se está cerrando
            self._seguir = False

    def _elegir_sesion(self):
        """
        Elige qué sesión mostrar entre TODAS las de Windows: primero la que está
        sonando (dando prioridad a la "actual" de Windows); si ninguna suena,
        la actual o la primera con título. Devuelve (sesion, propiedades).
        """
        from services import winrt_ctypes as wr
        sesiones = []
        actual = self._gestor.objeto(G_SESION_ACTUAL)
        id_actual = actual.cadena(S_APP) if actual is not None else None
        if actual is not None:
            sesiones.append(actual)
        vector = self._gestor.objeto(G_SESIONES)
        if vector is not None:
            for i in range(vector.valor(V_TAMANO, ctypes.c_uint32)):
                salida = ctypes.c_void_p()
                vector.llamar(V_GET_AT, ctypes.c_uint32(i), ctypes.byref(salida),
                              argtypes=(ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)))
                if salida.value:
                    ses = wr.Objeto(salida.value)
                    if ses.cadena(S_APP) != id_actual:
                        sesiones.append(ses)
        candidatas, resumen = [], []
        for ses in sesiones:
            try:
                props = wr.esperar(ses.objeto(S_PROPIEDADES))
                titulo = props.cadena(P_TITULO).strip() if props is not None else ""
                sonando = ses.objeto(S_INFO).valor(I_ESTADO, ctypes.c_int) == REPRODUCIENDO
                app = ses.cadena(S_APP)
            except Exception:  # noqa: BLE001 - una sesión rota no debe tapar a las demás
                continue
            resumen.append((app, titulo[:40], sonando))
            if titulo:
                candidatas.append((sonando, ses, props))
        if resumen != self._resumen:
            self._resumen = resumen
            log.info("Sesiones de medios: %s", resumen or "ninguna")
        for sonando, ses, props in candidatas:
            if sonando:
                return ses, props
        return (candidatas[0][1], candidatas[0][2]) if candidatas else (None, None)

    def _leer(self) -> EstadoMusica | None:
        sesion, props = self._elegir_sesion()
        self._sesion = sesion
        if sesion is None:
            return None
        info = sesion.objeto(S_INFO)
        linea = sesion.objeto(S_LINEA)
        reproduciendo = info.valor(I_ESTADO, ctypes.c_int) == REPRODUCIENDO

        inicio = linea.valor(L_INICIO, ctypes.c_int64) / 1e7
        self._inicio_s = inicio
        duracion = max(0.0, linea.valor(L_FIN, ctypes.c_int64) / 1e7 - inicio)
        posicion = linea.valor(L_POSICION, ctypes.c_int64) / 1e7 - inicio
        # La app actualiza la posición de vez en cuando: sumar lo que ha pasado desde entonces
        actualizado = linea.valor(L_ACTUALIZADO, ctypes.c_int64)
        if reproduciendo and actualizado > _DE_1601_A_1970:
            transcurrido = time.time() - (actualizado - _DE_1601_A_1970) / 1e7
            if 0 < transcurrido < 24 * 3600:
                velocidad = 1.0
                try:
                    ref = info.objeto(I_VELOCIDAD)  # IReference<double>
                    if ref is not None:
                        velocidad = ref.valor(6, ctypes.c_double) or 1.0
                except Exception:  # noqa: BLE001
                    pass
                posicion += transcurrido * velocidad

        controles = info.objeto(I_CONTROLES)
        titulo = props.cadena(P_TITULO).strip()
        artista = props.cadena(P_ARTISTA).strip() or props.cadena(P_ARTISTA_ALBUM).strip()
        album = props.cadena(P_ALBUM).strip()
        aumid = sesion.cadena(S_APP)
        clave = (titulo, artista, album, aumid)
        return EstadoMusica(
            titulo=titulo,
            artista=artista,
            album=album,
            app=nombre_app(aumid),
            reproduciendo=reproduciendo,
            posicion=max(0.0, posicion),
            duracion=duracion,
            medido=time.monotonic(),
            puede_buscar=bool(controles.valor(C_POSICION, ctypes.c_bool)) and duracion > 0,
            puede_anterior=bool(controles.valor(C_ANTERIOR, ctypes.c_bool)),
            puede_siguiente=bool(controles.valor(C_SIGUIENTE, ctypes.c_bool)),
            caratula=self._leer_caratula(clave, props),
            clave=clave,
        )

    def _leer_caratula(self, clave: tuple, props) -> bytes | None:
        """Lee la carátula una vez por canción (reintenta: algunas apps la mandan tarde)."""
        from services import winrt_ctypes as wr
        clave_ant, datos, intentos = self._caratula
        if clave == clave_ant and (datos is not None or intentos >= 6):
            return datos
        if clave != clave_ant:
            intentos = 0
        datos = None
        try:
            referencia = props.objeto(P_MINIATURA)
            if referencia is not None:
                flujo = wr.esperar(referencia.objeto(6))  # OpenReadAsync
                datos = wr.leer_flujo(flujo) or None
        except Exception:  # noqa: BLE001
            log.debug("No se pudo leer la carátula", exc_info=True)
        self._caratula = (clave, datos, intentos + 1)
        return datos
