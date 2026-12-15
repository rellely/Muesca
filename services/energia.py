"""
Modo de energía de Windows (Mejor eficiencia / Equilibrado / Mejor rendimiento):
el mismo control que Configuración > Sistema > Energía.

Usa PowerGetEffectiveOverlayScheme / PowerSetActiveOverlayScheme de
powrprof.dll. No están documentadas oficialmente pero son las que usa el
propio Windows desde 2017. Si el plan de energía activo no admite modos
(p. ej. "Alto rendimiento" en algunos sobremesa), se muestra no disponible.
"""
import ctypes
import logging

from PySide6.QtCore import QObject, QTimer, Signal

from services import win32

log = logging.getLogger(__name__)

MODOS = [
    ("eficiencia", "Ahorro de energía", "961cc777-2547-4f9d-8174-7d86181b8a7a"),
    ("equilibrado", "Equilibrado", "00000000-0000-0000-0000-000000000000"),
    ("rendimiento", "Máximo rendimiento", "ded574b5-45a0-4f42-8737-46345c09c238"),
]


class ServicioEnergia(QObject):
    cambiado = Signal()

    def __init__(self):
        super().__init__()
        self.modo: str | None = None
        self._pp = None
        if win32.ES_WINDOWS:
            try:
                pp = ctypes.WinDLL("powrprof")
                pp.PowerGetEffectiveOverlayScheme  # noqa: B018 - comprobar que existe
                pp.PowerSetActiveOverlayScheme  # noqa: B018
                self._pp = pp
            except (OSError, AttributeError):
                log.info("Modos de energía no disponibles en este Windows")
        self.refrescar()
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self.refrescar)
        self._reloj.start(10_000)

    def refrescar(self) -> None:
        if self._pp is None:
            return
        from services.winrt_ctypes import GUID
        actual = GUID()
        if self._pp.PowerGetEffectiveOverlayScheme(ctypes.byref(actual)) != 0:
            modo = None
        else:
            modo = next((m for m, _, g in MODOS if bytes(actual.bytes) == bytes(GUID.de(g).bytes)),
                        "equilibrado")
        if modo != self.modo:
            self.modo = modo
            self.cambiado.emit()

    def poner(self, modo: str) -> None:
        if self._pp is None:
            return
        from services.winrt_ctypes import GUID
        guid = GUID.de(next(g for m, _, g in MODOS if m == modo))
        r = self._pp.PowerSetActiveOverlayScheme(guid)  # el GUID se pasa por valor
        if r != 0:
            log.warning("No se pudo cambiar el modo de energía (código %s)", r)
        self.refrescar()


_instancia: ServicioEnergia | None = None


def servicio() -> ServicioEnergia:
    global _instancia
    if _instancia is None:
        _instancia = ServicioEnergia()
    return _instancia
