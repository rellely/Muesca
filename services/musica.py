"""
Música de cualquier app mediante los controles de medios de Windows
(GlobalSystemMediaTransportControlsSessionManager): Spotify, navegadores,
reproductores... Todo lo que aparece en el panel de volumen de Windows.

Se usa pywinrt (paquetes `winrt-*`), sucesor de `winsdk`, que ya no se
mantiene ni tiene versiones para Python 3.13.

Funcionamiento: un hilo con su propio bucle asyncio consulta la sesión
actual cada 0,5 s y emite `cambiado(EstadoMusica | None)`. La posición se
manda con la marca de tiempo en que se midió, y la interfaz la extrapola
para que la barra y la letra avancen con suavidad.
"""
import asyncio
import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from PySide6.QtCore import QObject, Signal

from services import win32

log = logging.getLogger(__name__)

INTERVALO_S = 0.5
_EPOCA_WINDOWS = 1700  # last_updated_time sin valor llega como el año 1601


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
        self._loop: asyncio.AbstractEventLoop | None = None
        self._gestor = None
        self._seguir = True
        self._caratula: tuple[tuple, bytes | None, int] = ((), None, 0)  # clave, datos, intentos
        self._inicio_s = 0.0  # start_time de la línea de tiempo (para buscar)
        self._sesion = None   # sesión mostrada (a ella van los botones)
        self._resumen = None  # para registrar solo cuando cambian las sesiones
        self._errores: set[str] = set()
        if win32.ES_WINDOWS:
            threading.Thread(target=self._hilo, name="musica", daemon=True).start()

    def detener(self) -> None:
        self._seguir = False

    # ----------------------------------------------------------- comandos
    def anterior(self) -> None:
        self._enviar("anterior")

    def play_pausa(self) -> None:
        self._enviar("play_pausa")

    def siguiente(self) -> None:
        self._enviar("siguiente")

    def buscar(self, segundos: float) -> None:
        self._enviar("buscar", segundos)

    def _enviar(self, accion: str, *args) -> None:
        if self._loop is not None:
            asyncio.run_coroutine_threadsafe(self._comando(accion, *args), self._loop)

    async def _comando(self, accion: str, *args) -> None:
        try:
            sesion = self._sesion
            if sesion is None:
                return
            if accion == "anterior":
                await sesion.try_skip_previous_async()
            elif accion == "siguiente":
                await sesion.try_skip_next_async()
            elif accion == "play_pausa":
                await sesion.try_toggle_play_pause_async()
            elif accion == "buscar":
                ticks = int((args[0] + self._inicio_s) * 10_000_000)  # unidades de 100 ns
                await sesion.try_change_playback_position_async(ticks)
            await asyncio.sleep(0.15)
            await self._publicar()  # reflejar el cambio enseguida
        except Exception:  # noqa: BLE001
            log.exception("Comando de música '%s' fallido", accion)

    # -------------------------------------------------------------- lectura
    def _hilo(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._principal())
        except Exception:  # noqa: BLE001
            log.exception("El servicio de música se ha detenido")

    async def _principal(self) -> None:
        try:
            from winrt.windows.media.control import \
                GlobalSystemMediaTransportControlsSessionManager as Gestor
        except ImportError:
            log.exception("No se pueden cargar los paquetes winrt: no habrá música")
            return
        self._gestor = await Gestor.request_async()
        log.info("Servicio de música listo")
        while self._seguir:
            await self._publicar()
            await asyncio.sleep(INTERVALO_S)

    async def _publicar(self) -> None:
        try:
            estado = await self._leer()
        except Exception as e:  # noqa: BLE001 - la app de origen puede cerrarse a mitad
            clave = repr(e)
            if clave not in self._errores:  # registrar cada error distinto una sola vez
                self._errores.add(clave)
                log.warning("Lectura de música fallida", exc_info=True)
            estado = None
        self.cambiado.emit(estado)

    async def _elegir_sesion(self):
        """
        Elige qué sesión mostrar entre TODAS las de Windows: primero la que está
        sonando (dando prioridad a la "actual" de Windows); si ninguna suena,
        la actual o la primera con título. Devuelve (sesion, propiedades) o (None, None).
        """
        from winrt.windows.media.control import \
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as Reproduccion
        actual = self._gestor.get_current_session()
        todas = list(self._gestor.get_sessions())
        if actual is not None:
            id_actual = actual.source_app_user_model_id
            todas = [actual] + [x for x in todas if x.source_app_user_model_id != id_actual]
        candidatas, resumen = [], []
        for ses in todas:
            try:
                props = await ses.try_get_media_properties_async()
                titulo = (props.title or "").strip() if props is not None else ""
                sonando = ses.get_playback_info().playback_status == Reproduccion.PLAYING
            except Exception:  # noqa: BLE001 - una sesión rota no debe tapar a las demás
                continue
            resumen.append((ses.source_app_user_model_id, titulo[:40], sonando))
            if titulo:
                candidatas.append((sonando, ses, props))
        if resumen != self._resumen:
            self._resumen = resumen
            log.info("Sesiones de medios: %s", resumen or "ninguna")
        for sonando, ses, props in candidatas:
            if sonando:
                return ses, props
        return (candidatas[0][1], candidatas[0][2]) if candidatas else (None, None)

    async def _leer(self) -> EstadoMusica | None:
        from winrt.windows.media.control import \
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as Reproduccion
        sesion, props = await self._elegir_sesion()
        self._sesion = sesion
        if sesion is None:
            return None
        info = sesion.get_playback_info()
        linea = sesion.get_timeline_properties()
        reproduciendo = info.playback_status == Reproduccion.PLAYING

        inicio = linea.start_time.total_seconds()
        self._inicio_s = inicio
        duracion = max(0.0, linea.end_time.total_seconds() - inicio)
        posicion = linea.position.total_seconds() - inicio
        # La app actualiza la posición de vez en cuando: sumar lo que ha pasado desde entonces
        actualizado = linea.last_updated_time
        if reproduciendo and actualizado is not None and actualizado.year > _EPOCA_WINDOWS:
            transcurrido = (datetime.now(timezone.utc) - actualizado).total_seconds()
            if 0 < transcurrido < 24 * 3600:
                try:
                    velocidad = float(info.playback_rate or 1.0)
                except (TypeError, ValueError):
                    velocidad = 1.0
                posicion += transcurrido * velocidad

        controles = info.controls
        clave = (props.title, props.artist, props.album_title, sesion.source_app_user_model_id)
        return EstadoMusica(
            titulo=props.title.strip(),
            artista=(props.artist or props.album_artist or "").strip(),
            album=(props.album_title or "").strip(),
            app=nombre_app(sesion.source_app_user_model_id),
            reproduciendo=reproduciendo,
            posicion=max(0.0, posicion),
            duracion=duracion,
            medido=time.monotonic(),
            puede_buscar=bool(controles.is_playback_position_enabled) and duracion > 0,
            puede_anterior=bool(controles.is_previous_enabled),
            puede_siguiente=bool(controles.is_next_enabled),
            caratula=await self._leer_caratula(clave, props.thumbnail),
            clave=clave,
        )

    async def _leer_caratula(self, clave: tuple, miniatura) -> bytes | None:
        """Lee la carátula una vez por canción (reintenta: algunas apps la mandan tarde)."""
        clave_ant, datos, intentos = self._caratula
        if clave == clave_ant and (datos is not None or intentos >= 6):
            return datos
        if clave != clave_ant:
            intentos = 0
        datos = None
        if miniatura is not None:
            try:
                datos = await self._bytes_de(miniatura)
            except Exception:  # noqa: BLE001
                log.debug("No se pudo leer la carátula", exc_info=True)
        self._caratula = (clave, datos, intentos + 1)
        return datos

    @staticmethod
    async def _bytes_de(miniatura) -> bytes | None:
        from winrt.windows.storage.streams import Buffer, InputStreamOptions
        flujo = await miniatura.open_read_async()
        tam = int(flujo.size)
        if tam <= 0:
            return None
        buf = Buffer(tam)
        leido = await flujo.read_async(buf, tam, InputStreamOptions.READ_AHEAD)
        return bytes(memoryview(leido))[: leido.length] or None
