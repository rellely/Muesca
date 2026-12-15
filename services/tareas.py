"""Lista de tareas, guardada en tareas.json."""
import time
import uuid
from dataclasses import asdict, dataclass

from PySide6.QtCore import QObject, Signal

from services import almacen


@dataclass
class Tarea:
    id: str
    texto: str
    hecha: bool = False
    creada: float = 0.0


class ServicioTareas(QObject):
    cambiado = Signal()

    def __init__(self):
        super().__init__()
        self._tareas = [Tarea(**t) for t in almacen.cargar("tareas", [])]

    def lista(self) -> list[Tarea]:
        # Pendientes primero (las más nuevas arriba), luego las hechas
        return sorted(self._tareas, key=lambda t: (t.hecha, -t.creada))

    def pendientes(self) -> list[Tarea]:
        return [t for t in self.lista() if not t.hecha]

    def anadir(self, texto: str) -> None:
        texto = texto.strip()
        if texto:
            self._tareas.append(Tarea(uuid.uuid4().hex, texto, False, time.time()))
            self._guardar()

    def alternar(self, id_: str) -> None:
        for t in self._tareas:
            if t.id == id_:
                t.hecha = not t.hecha
        self._guardar()

    def borrar(self, id_: str) -> None:
        self._tareas = [t for t in self._tareas if t.id != id_]
        self._guardar()

    def _guardar(self) -> None:
        almacen.guardar("tareas", [asdict(t) for t in self._tareas])
        self.cambiado.emit()


_instancia: ServicioTareas | None = None


def servicio() -> ServicioTareas:
    global _instancia
    if _instancia is None:
        _instancia = ServicioTareas()
    return _instancia
