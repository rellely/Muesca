"""
Modo concentración PROPIO.

El "No molestar" de Windows no tiene API pública para otras apps. Este modo
afecta solo a Muesca: no muestra las notificaciones de Windows en el notch y
los avisos (recordatorios, temporizador) aparecen sin sonido. Se recuerda
entre sesiones.
"""
from PySide6.QtCore import QObject, Signal

from services import almacen


class ServicioConcentracion(QObject):
    cambiado = Signal()

    def __init__(self):
        super().__init__()
        self.activo = bool(almacen.cargar("concentracion", False))

    def alternar(self) -> None:
        self.activo = not self.activo
        almacen.guardar("concentracion", self.activo)
        self.cambiado.emit()


_instancia: ServicioConcentracion | None = None


def servicio() -> ServicioConcentracion:
    global _instancia
    if _instancia is None:
        _instancia = ServicioConcentracion()
    return _instancia
