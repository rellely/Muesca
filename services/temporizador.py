"""Temporizador de cuenta atrás (uno a la vez)."""
import time

from PySide6.QtCore import QObject, QTimer, Signal


class ServicioTemporizador(QObject):
    cambiado = Signal()
    terminado = Signal()

    def __init__(self):
        super().__init__()
        self.estado = "parado"      # parado | activo | pausado
        self.total = 0.0
        self._fin = 0.0             # time.monotonic() en que termina (si activo)
        self._restante_pausa = 0.0
        self._ultimo_segundo = -1
        self._reloj = QTimer(self)
        self._reloj.setInterval(200)
        self._reloj.timeout.connect(self._tic)

    def restante(self) -> float:
        if self.estado == "activo":
            return max(0.0, self._fin - time.monotonic())
        if self.estado == "pausado":
            return self._restante_pausa
        return 0.0

    def fraccion(self) -> float:
        """Parte que queda (1 = recién empezado, 0 = terminado)."""
        return self.restante() / self.total if self.total > 0 else 0.0

    def iniciar(self, segundos: float) -> None:
        self.total = float(segundos)
        self._fin = time.monotonic() + segundos
        self.estado = "activo"
        self._reloj.start()
        self.cambiado.emit()

    def pausar(self) -> None:
        if self.estado == "activo":
            self._restante_pausa = self.restante()
            self.estado = "pausado"
            self._reloj.stop()
            self.cambiado.emit()

    def reanudar(self) -> None:
        if self.estado == "pausado":
            self._fin = time.monotonic() + self._restante_pausa
            self.estado = "activo"
            self._reloj.start()
            self.cambiado.emit()

    def cancelar(self) -> None:
        self.estado = "parado"
        self._reloj.stop()
        self.cambiado.emit()

    def sumar(self, segundos: float) -> None:
        if self.estado == "parado":
            self.iniciar(segundos)
            return
        self.total += segundos
        if self.estado == "activo":
            self._fin += segundos
        else:
            self._restante_pausa += segundos
        self.cambiado.emit()

    def _tic(self) -> None:
        r = self.restante()
        if r <= 0:
            self.estado = "parado"
            self._reloj.stop()
            self.cambiado.emit()
            self.terminado.emit()
            return
        if int(r) != self._ultimo_segundo:
            self._ultimo_segundo = int(r)
            self.cambiado.emit()


def formato(segundos: float) -> str:
    """'4:59', '1:02:03'. Redondea hacia arriba para que no se vea 0:00 antes de acabar."""
    s = int(segundos + 0.999)
    h, resto = divmod(s, 3600)
    m, s = divmod(resto, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


_instancia: ServicioTemporizador | None = None


def servicio() -> ServicioTemporizador:
    global _instancia
    if _instancia is None:
        _instancia = ServicioTemporizador()
    return _instancia
