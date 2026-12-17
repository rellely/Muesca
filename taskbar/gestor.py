"""
Activar / desactivar la barra de tareas de Muesca con todas las salvaguardas:

- Al activarla: se restaura antes cualquier resto de un cierre raro, se
  oculta la barra de Windows (guardando su estado), se crea nuestra barra
  y se lanza el proceso vigilante (desvinculado de Muesca).
- Al desactivarla o al salir de Muesca: se quita nuestra barra y se
  restaura la de Windows.
- Si se ejecuta restaurar_barra.py, deja un aviso ("barra_parar") que aquí se
  detecta: la barra de Muesca se desactiva y gana siempre el script.
"""
import atexit
import logging
import os
import subprocess
import sys

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication

from taskbar import shell

log = logging.getLogger(__name__)


class GestorBarra(QObject):
    desactivada_por_emergencia = Signal()

    def __init__(self):
        super().__init__()
        self.barra = None
        self._vigilante: subprocess.Popen | None = None
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self._comprobar_emergencia)
        self._reloj.start(1000)
        app = QApplication.instance()
        app.aboutToQuit.connect(self.desactivar)
        # Cerrar sesión / apagar: Windows avisa antes de cerrar las apps
        app.commitDataRequest.connect(lambda _m: self._restaurar_al_salir())
        atexit.register(self._restaurar_al_salir)
        # Si la sesión anterior terminó mal, dejar la barra de Windows como estaba
        if shell.ES_WINDOWS and shell.archivo_estado().exists():
            log.info("Quedaba la barra de Windows oculta de una sesión anterior: restaurando")
            shell.restaurar_windows()

    @property
    def activa(self) -> bool:
        return self.barra is not None

    def activar(self, abrir_controles=None, abrir_ajustes=None) -> None:
        if self.barra is not None or not shell.ES_WINDOWS:
            return
        from taskbar.barra import VentanaBarra
        try:
            from taskbar import ocultos
            ocultos.preparar()  # el botón "^" de Windows solo se encuentra con su barra visible
            shell.ocultar_windows()
            self.barra = VentanaBarra()
            if abrir_controles is not None:
                self.barra.abrir_controles.connect(abrir_controles)
            if abrir_ajustes is not None:
                self.barra.abrir_ajustes.connect(abrir_ajustes)
            self.barra.show()
            self._lanzar_vigilante()
            log.info("Barra de tareas de Muesca activada")
        except Exception:  # noqa: BLE001 - ante cualquier fallo, volver a la de Windows
            log.exception("No se pudo activar la barra de tareas: se restaura la de Windows")
            self.desactivar()

    def desactivar(self) -> None:
        if self.barra is not None:
            try:
                self.barra.quitar()
            except Exception:  # noqa: BLE001
                log.exception("Error al quitar la barra de Muesca")
            self.barra = None
        shell.restaurar_windows()

    def _restaurar_al_salir(self) -> None:
        try:
            if self.barra is not None or shell.archivo_estado().exists():
                shell.restaurar_windows()
        except Exception:  # noqa: BLE001
            pass

    def _lanzar_vigilante(self) -> None:
        if self._vigilante is not None and self._vigilante.poll() is None:
            return  # ya hay uno vigilando
        exe = sys.executable
        if getattr(sys, "frozen", False):  # .exe empaquetado: el propio exe hace de vigilante
            orden = [exe, "--vigilante"]
        else:
            sin_consola = exe[:-len("python.exe")] + "pythonw.exe" if exe.lower().endswith("python.exe") else exe
            if os.path.exists(sin_consola):
                exe = sin_consola
            orden = [exe, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vigilante.py")]
        banderas = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        for extra in (0x01000000, 0):         # CREATE_BREAKAWAY_FROM_JOB si se puede
            try:
                self._vigilante = subprocess.Popen(orden + [str(os.getpid()), str(int(self.barra.winId()))],
                                                   creationflags=banderas | extra, close_fds=True)
                log.info("Vigilante de la barra en marcha (pid %s)", self._vigilante.pid)
                return
            except OSError:
                continue
        log.error("No se pudo lanzar el vigilante de la barra")

    def _comprobar_emergencia(self) -> None:
        aviso = shell.archivo_estado().with_name("barra_parar")
        if aviso.exists():
            aviso.unlink(missing_ok=True)
            log.warning("restaurar_barra.py pidió soltar la barra: se desactiva la barra de Muesca")
            self.desactivar()
            self.desactivada_por_emergencia.emit()
            return
        if self.barra is None:
            return
        # Alguien (el vigilante, por un cuelgue) restauró la de Windows: no tener dos barras
        if not shell.archivo_estado().exists():
            log.warning("La barra de Windows se restauró desde fuera: se quita la de Muesca")
            self.desactivar()
            return
        # Si han cerrado el vigilante, lanzar otro
        if self._vigilante is None or self._vigilante.poll() is not None:
            log.warning("El vigilante no está en marcha: se lanza otro")
            self._lanzar_vigilante()
        if not shell.hay_runonce():
            shell.poner_runonce()


_instancia: GestorBarra | None = None


def gestor() -> GestorBarra:
    global _instancia
    if _instancia is None:
        _instancia = GestorBarra()
    return _instancia
