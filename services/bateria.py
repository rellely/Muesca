"""Lectura de la batería con psutil (None en equipos sin batería)."""
from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class EstadoBateria:
    porcentaje: int
    cargando: bool


def leer_bateria() -> EstadoBateria | None:
    try:
        b = psutil.sensors_battery()
    except Exception:  # noqa: BLE001 - algunos drivers fallan al consultar
        return None
    if b is None:
        return None
    return EstadoBateria(int(round(b.percent)), bool(b.power_plugged))
