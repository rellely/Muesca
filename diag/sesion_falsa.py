"""Crea una sesión de medios de Windows de prueba (como si fuera un reproductor)."""
import sys
import time
from datetime import timedelta
TITULO = sys.argv[1] if len(sys.argv) > 1 else "Canción de prueba"
SONANDO = (sys.argv[2] != "pausa") if len(sys.argv) > 2 else True

from winrt.windows.media import (MediaPlaybackStatus, MediaPlaybackType,
                                 SystemMediaTransportControlsButton as Boton,
                                 SystemMediaTransportControlsTimelineProperties)
from winrt.windows.media.playback import MediaPlayer

jugador = MediaPlayer()
jugador.command_manager.is_enabled = False
smtc = jugador.system_media_transport_controls
smtc.is_enabled = True
for attr in ("is_play_enabled", "is_pause_enabled", "is_next_enabled", "is_previous_enabled"):
    setattr(smtc, attr, True)
du = smtc.display_updater
du.type = MediaPlaybackType.MUSIC
du.music_properties.title = TITULO
du.music_properties.artist = "Artista de prueba"
try:
    from winrt.windows.storage.streams import (DataWriter, InMemoryRandomAccessStream,
                                               RandomAccessStreamReference)
    import asyncio, base64
    PNG = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGP4z8DwHwyBNIj9/z8DAwB/ewn3VgAeYwAAAABJRU5ErkJggg==")
    async def miniatura():
        flujo = InMemoryRandomAccessStream()
        w = DataWriter(flujo)
        w.write_bytes(PNG)
        await w.store_async()
        w.detach_stream()
        flujo.seek(0)
        return RandomAccessStreamReference.create_from_stream(flujo)
    du.thumbnail = asyncio.run(miniatura())
    print("FALSA: miniatura puesta", flush=True)
except Exception as e:  # noqa: BLE001
    print("FALSA: sin miniatura:", repr(e), flush=True)
du.update()

estado = {"pos": 30.0, "t": time.monotonic(), "play": SONANDO}


def linea():
    tl = SystemMediaTransportControlsTimelineProperties()
    tl.start_time = timedelta(0)
    tl.min_seek_time = timedelta(0)
    tl.end_time = timedelta(seconds=200)
    tl.max_seek_time = timedelta(seconds=200)
    tl.position = timedelta(seconds=estado["pos"])
    smtc.update_timeline_properties(tl)
    smtc.playback_status = MediaPlaybackStatus.PLAYING if estado["play"] else MediaPlaybackStatus.PAUSED


def pos_actual():
    return estado["pos"] + (time.monotonic() - estado["t"] if estado["play"] else 0)


def boton(_, args):
    print("FALSA", TITULO, "botón", args.button, flush=True)
    estado["pos"], estado["t"] = pos_actual(), time.monotonic()
    if args.button == Boton.PLAY:
        estado["play"] = True
    elif args.button == Boton.PAUSE:
        estado["play"] = False
    linea()


def buscar(_, args):
    print("FALSA", TITULO, "buscar", args.requested_playback_position, flush=True)
    estado["pos"], estado["t"] = args.requested_playback_position.total_seconds(), time.monotonic()
    linea()


smtc.add_button_pressed(boton)
smtc.add_playback_position_change_requested(buscar)
linea()
print("FALSA: lista", flush=True)
while True:
    time.sleep(1)
