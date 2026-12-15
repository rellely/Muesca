"""Lista de widgets disponibles: clave, nombre, icono, miniatura y vista de detalle."""
from dataclasses import dataclass

from widgets.w_bateria import DetalleBateria, MiniBateria
from widgets.w_clima import DetalleClima, MiniClima
from widgets.w_fotos import DetalleFotos, MiniFotos
from widgets.w_mundial import DetalleMundial, MiniMundial
from widgets.w_notificaciones import DetalleNotificaciones, MiniNotificaciones
from widgets.w_reloj import DetalleReloj, MiniReloj
from widgets.w_sistema import DetalleSistema, MiniSistema
from widgets.w_tareas import DetalleTareas, MiniTareas
from widgets.w_temporizador import DetalleTemporizador, MiniTemporizador


@dataclass(frozen=True)
class Entrada:
    clave: str
    nombre: str
    mini: type
    detalle: type


CATALOGO = [
    Entrada("reloj", "Reloj", MiniReloj, DetalleReloj),
    Entrada("mundial", "Reloj mundial", MiniMundial, DetalleMundial),
    Entrada("clima", "Clima", MiniClima, DetalleClima),
    Entrada("tareas", "Tareas", MiniTareas, DetalleTareas),
    Entrada("fotos", "Fotos", MiniFotos, DetalleFotos),
    Entrada("bateria", "Batería", MiniBateria, DetalleBateria),
    Entrada("temporizador", "Temporizador", MiniTemporizador, DetalleTemporizador),
    Entrada("sistema", "Sistema", MiniSistema, DetalleSistema),
    Entrada("notificaciones", "Notificaciones", MiniNotificaciones, DetalleNotificaciones),
]

POR_CLAVE = {e.clave: e for e in CATALOGO}
