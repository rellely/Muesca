"""
Bandeja de archivos: un estante temporal donde soltar archivos y de donde
sacarlos arrastrando. Guarda REFERENCIAS (rutas), no copias: si se borra
el archivo original, desaparece de la bandeja.
"""
import os
import time

from PySide6.QtCore import QObject, Signal

from services import almacen


class ServicioBandeja(QObject):
    cambiado = Signal()

    def __init__(self):
        super().__init__()
        self._rutas: list[str] = [r for r in almacen.cargar("bandeja", []) if isinstance(r, str)]
        self.limpiar_desaparecidos()

    def rutas(self) -> list[str]:
        return list(self._rutas)

    def anadir(self, rutas: list[str]) -> None:
        nuevas = [os.path.normpath(r) for r in rutas if r and os.path.exists(r)]
        if not nuevas:
            return
        self._rutas = nuevas + [r for r in self._rutas if r not in nuevas]
        self._guardar()

    def quitar(self, ruta: str) -> None:
        self._rutas = [r for r in self._rutas if r != ruta]
        self._guardar()

    def vaciar(self) -> None:
        self._rutas = []
        self._guardar()

    def limpiar_desaparecidos(self) -> None:
        antes = len(self._rutas)
        self._rutas = [r for r in self._rutas if os.path.exists(r)]
        if len(self._rutas) != antes:
            self._guardar()

    def _guardar(self) -> None:
        almacen.guardar("bandeja", self._rutas)
        self.cambiado.emit()


_instancia: ServicioBandeja | None = None


def servicio() -> ServicioBandeja:
    global _instancia
    if _instancia is None:
        _instancia = ServicioBandeja()
    return _instancia


def hace_cuanto(fecha: float) -> str:
    s = max(0, time.time() - fecha)
    if s < 60:
        return "ahora"
    if s < 3600:
        return f"hace {int(s // 60)} min"
    if s < 86400:
        return f"hace {int(s // 3600)} h"
    return f"hace {int(s // 86400)} d"
