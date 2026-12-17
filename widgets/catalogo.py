"""Lista de widgets disponibles: clave, nombre, icono, miniatura y vista de detalle."""
from dataclasses import dataclass

from widgets.w_bateria import DetalleBateria, MiniBateria
from widgets.w_clima import DetalleClima, MiniClima
from widgets.w_fotos import DetalleFotos, MiniFotos
from widgets.w_mundial import DetalleMundial, MiniMundial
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
    icono: str
    descripcion: str


CATALOGO = [
    Entrada("reloj", "Reloj", MiniReloj, DetalleReloj, "reloj", "Reloj analógico con la fecha"),
    Entrada("mundial", "Reloj mundial", MiniMundial, DetalleMundial, "mundo", "La hora en otras ciudades"),
    Entrada("clima", "Clima", MiniClima, DetalleClima, "sol_nube", "Tiempo actual y previsión"),
    Entrada("tareas", "Tareas", MiniTareas, DetalleTareas, "check", "Tu lista de cosas por hacer"),
    Entrada("fotos", "Fotos", MiniFotos, DetalleFotos, "foto", "Fotos de tu carpeta Imágenes"),
    Entrada("bateria", "Batería", MiniBateria, DetalleBateria, "bateria_icono", "Carga y tiempo restante"),
    Entrada("temporizador", "Temporizador", MiniTemporizador, DetalleTemporizador, "temporizador",
            "Cuenta atrás con aviso"),
    Entrada("sistema", "Sistema", MiniSistema, DetalleSistema, "chip", "Uso de CPU, GPU y RAM"),
]

POR_CLAVE = {e.clave: e for e in CATALOGO}
