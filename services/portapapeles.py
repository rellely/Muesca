"""
Historial del portapapeles: texto, enlaces, imágenes y archivos.

- Se vigila con QClipboard.dataChanged (Windows avisa de cada cambio).
- Se respeta la marca que ponen los gestores de contraseñas para no ser
  guardados en historiales ("ExcludeClipboardContentFromMonitorProcessing"
  y "CanIncludeInClipboardHistory" = 0).
- Se guardan como mucho PORTAPAPELES_MAX elementos no fijados; los fijados
  no caducan. Las imágenes se guardan como PNG en la carpeta de datos.
"""
import logging
import re
import struct
import time
import uuid
from dataclasses import asdict, dataclass, field

from PySide6.QtCore import QMimeData, QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QGuiApplication, QImage

import config
from services import almacen
from services.rutas import carpeta_datos

log = logging.getLogger(__name__)
_ENLACE = re.compile(r"^(https?://|www\.)\S+$", re.IGNORECASE)
_MAX_TEXTO = 20_000


@dataclass
class Elemento:
    id: str
    tipo: str                    # texto | enlace | imagen | archivos
    texto: str = ""
    archivos: list[str] = field(default_factory=list)
    imagen: str = ""             # nombre del PNG en la carpeta de datos
    fijado: bool = False
    fecha: float = 0.0

    def firma(self) -> tuple:
        """Para detectar duplicados."""
        return (self.tipo, self.texto, tuple(self.archivos), self.imagen if self.tipo == "imagen" else "")


def _excluido(datos: QMimeData) -> bool:
    for formato in datos.formats():
        if "ExcludeClipboardContentFromMonitorProcessing" in formato:
            return True
        if "CanIncludeInClipboardHistory" in formato:
            valor = bytes(datos.data(formato))
            if len(valor) >= 4 and struct.unpack("<I", valor[:4])[0] == 0:
                return True
    return False


class ServicioPortapapeles(QObject):
    cambiado = Signal()

    def __init__(self):
        super().__init__()
        self._carpeta = carpeta_datos("portapapeles")
        self._lista: list[Elemento] = []
        for d in almacen.cargar("portapapeles", []):
            try:
                self._lista.append(Elemento(**d))
            except TypeError:
                pass
        self._ignorar_hasta = 0.0
        self._clip = QGuiApplication.clipboard()
        self._clip.dataChanged.connect(self._al_cambiar)
        # Guardado agrupado: copiar muchas veces seguidas no escribe en disco cada vez
        self._t_guardar = QTimer(self)
        self._t_guardar.setSingleShot(True)
        self._t_guardar.setInterval(1500)
        self._t_guardar.timeout.connect(self._guardar)

    # ------------------------------------------------------------------ lista
    def lista(self, filtro: str = "") -> list[Elemento]:
        elementos = sorted(self._lista, key=lambda e: (not e.fijado, -e.fecha))
        if filtro:
            f = filtro.lower()
            elementos = [e for e in elementos
                         if f in e.texto.lower() or any(f in a.lower() for a in e.archivos)]
        return elementos

    def ruta_imagen(self, e: Elemento) -> str:
        return str(self._carpeta / e.imagen)

    # --------------------------------------------------------------- captura
    def _al_cambiar(self) -> None:
        if time.monotonic() < self._ignorar_hasta:
            return
        from services import ajustes
        if not ajustes.servicio().apartado_visible("portapapeles"):
            return  # Portapapeles desactivado: no se guarda nada de lo que se copia
        try:
            datos = self._clip.mimeData()
            if datos is None or _excluido(datos):
                return
            nuevo = self._leer(datos)
        except Exception:  # noqa: BLE001 - otras apps pueden dejar datos raros
            log.exception("No se pudo leer el portapapeles")
            return
        if nuevo is not None:
            self._anadir(nuevo)

    def _leer(self, datos: QMimeData) -> Elemento | None:
        ahora = time.time()
        if datos.hasUrls():
            archivos = [u.toLocalFile() for u in datos.urls() if u.isLocalFile()]
            if archivos:
                return Elemento(uuid.uuid4().hex, "archivos", archivos=archivos, fecha=ahora)
        if datos.hasImage():
            img = QImage(datos.imageData())
            if not img.isNull():
                id_ = uuid.uuid4().hex
                nombre = f"{id_}.png"
                if img.save(str(self._carpeta / nombre), "PNG"):
                    return Elemento(id_, "imagen", texto=f"Imagen {img.width()} × {img.height()}",
                                    imagen=nombre, fecha=ahora)
        if datos.hasText():
            texto = datos.text()
            if texto.strip():
                texto = texto[:_MAX_TEXTO]
                tipo = "enlace" if _ENLACE.match(texto.strip()) else "texto"
                return Elemento(uuid.uuid4().hex, tipo, texto=texto, fecha=ahora)
        return None

    def _anadir(self, nuevo: Elemento) -> None:
        # Si ya estaba, solo se sube arriba
        for e in self._lista:
            if e.tipo == nuevo.tipo and e.firma()[:3] == nuevo.firma()[:3] and nuevo.tipo != "imagen":
                e.fecha = nuevo.fecha
                self._cambio()
                return
        self._lista.append(nuevo)
        sueltos = [e for e in self.lista() if not e.fijado]
        for viejo in sueltos[config.PORTAPAPELES_MAX:]:
            self._eliminar(viejo)
        self._cambio()

    # -------------------------------------------------------------- acciones
    def copiar(self, id_: str) -> None:
        e = next((x for x in self._lista if x.id == id_), None)
        if e is None:
            return
        datos = QMimeData()
        if e.tipo == "archivos":
            datos.setUrls([QUrl.fromLocalFile(a) for a in e.archivos])
        elif e.tipo == "imagen":
            datos.setImageData(QImage(self.ruta_imagen(e)))
        else:
            datos.setText(e.texto)
        self._ignorar_hasta = time.monotonic() + 0.5  # no registrar nuestra propia copia
        self._clip.setMimeData(datos)
        e.fecha = time.time()
        self._cambio()

    def alternar_fijado(self, id_: str) -> None:
        for e in self._lista:
            if e.id == id_:
                e.fijado = not e.fijado
        self._cambio()

    def borrar(self, id_: str) -> None:
        e = next((x for x in self._lista if x.id == id_), None)
        if e is not None:
            self._eliminar(e)
            self._cambio()

    def borrar_no_fijados(self) -> None:
        for e in [x for x in self._lista if not x.fijado]:
            self._eliminar(e)
        self._cambio()

    def _eliminar(self, e: Elemento) -> None:
        self._lista.remove(e)
        if e.imagen:
            try:
                (self._carpeta / e.imagen).unlink(missing_ok=True)
            except OSError:
                pass

    def _cambio(self) -> None:
        self.cambiado.emit()
        self._t_guardar.start()

    def _guardar(self) -> None:
        almacen.guardar("portapapeles", [asdict(e) for e in self._lista])


_instancia: ServicioPortapapeles | None = None


def servicio() -> ServicioPortapapeles:
    global _instancia
    if _instancia is None:
        _instancia = ServicioPortapapeles()
    return _instancia
