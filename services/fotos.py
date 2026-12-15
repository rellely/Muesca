"""
Fotos de la carpeta Imágenes del usuario (con subcarpetas). Se busca en un
hilo aparte y se pasa a otra foto al azar cada 30 s.
"""
import logging
import os
import random
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, QTimer, Signal

log = logging.getLogger(__name__)
EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
MAXIMO = 3000


def carpeta() -> Path:
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation))


class ServicioFotos(QObject):
    cambiado = Signal()
    _encontradas = Signal(list)

    def __init__(self):
        super().__init__()
        self._fotos: list[str] = []
        self._historial: list[str] = []
        self._indice = -1
        self.actual: str | None = None
        self._encontradas.connect(self._al_encontrar)
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self.siguiente)
        self._reloj.start(30_000)
        self._buscar()
        QTimer.singleShot(10 * 60 * 1000, self._buscar)

    def _buscar(self) -> None:
        def trabajo():
            fotos = []
            try:
                for raiz, carpetas, archivos in os.walk(carpeta()):
                    carpetas[:] = [c for c in carpetas if not c.startswith(".")]
                    for a in archivos:
                        if os.path.splitext(a)[1].lower() in EXTENSIONES:
                            fotos.append(os.path.join(raiz, a))
                    if len(fotos) >= MAXIMO:
                        break
            except OSError:
                log.exception("No se pudo leer la carpeta de imágenes")
            self._encontradas.emit(fotos)
        threading.Thread(target=trabajo, daemon=True).start()

    def _al_encontrar(self, fotos: list) -> None:
        self._fotos = fotos
        if self.actual is None:
            self.siguiente()

    def siguiente(self) -> None:
        if self._indice < len(self._historial) - 1:
            self._indice += 1
        elif self._fotos:
            self._historial.append(random.choice(self._fotos))
            self._historial = self._historial[-50:]
            self._indice = len(self._historial) - 1
        else:
            return
        self.actual = self._historial[self._indice]
        self.cambiado.emit()

    def anterior(self) -> None:
        if self._indice > 0:
            self._indice -= 1
            self.actual = self._historial[self._indice]
            self.cambiado.emit()

    @property
    def hay_fotos(self) -> bool:
        return bool(self._fotos)


_instancia: ServicioFotos | None = None


def servicio() -> ServicioFotos:
    global _instancia
    if _instancia is None:
        _instancia = ServicioFotos()
    return _instancia
