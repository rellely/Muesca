"""
Tiempo de Open-Meteo (gratis, sin cuenta ni clave). La ubicación es fija
(config.CLIMA_*). Se actualiza cada 15 min en un hilo aparte; el último
resultado se guarda para mostrarlo al arrancar aunque no haya red.
"""
import json
import logging
import threading
import urllib.parse
import urllib.request
from dataclasses import dataclass

from PySide6.QtCore import QObject, QTimer, Signal

import config
from services import almacen

log = logging.getLogger(__name__)

URL = "https://api.open-meteo.com/v1/forecast"


@dataclass
class Clima:
    temperatura: float
    codigo: int
    es_de_dia: bool
    maxima: float
    minima: float
    horas: list   # [(hora "14", temp, codigo, es_de_dia)] próximas 8 horas
    dias: list    # [(fecha ISO, max, min, codigo)] próximos 4 días


# Códigos WMO -> (descripción, tipo de icono)
CODIGOS = {
    0: ("Despejado", "sol"), 1: ("Casi despejado", "sol"), 2: ("Parcialmente nuboso", "sol_nube"),
    3: ("Nublado", "nube"), 45: ("Niebla", "niebla"), 48: ("Niebla", "niebla"),
    51: ("Llovizna", "lluvia"), 53: ("Llovizna", "lluvia"), 55: ("Llovizna", "lluvia"),
    56: ("Llovizna helada", "lluvia"), 57: ("Llovizna helada", "lluvia"),
    61: ("Lluvia débil", "lluvia"), 63: ("Lluvia", "lluvia"), 65: ("Lluvia fuerte", "lluvia"),
    66: ("Lluvia helada", "lluvia"), 67: ("Lluvia helada", "lluvia"),
    71: ("Nieve débil", "nieve"), 73: ("Nieve", "nieve"), 75: ("Nieve fuerte", "nieve"),
    77: ("Granizo fino", "nieve"), 80: ("Chubascos", "lluvia"), 81: ("Chubascos", "lluvia"),
    82: ("Chubascos fuertes", "lluvia"), 85: ("Chubascos de nieve", "nieve"),
    86: ("Chubascos de nieve", "nieve"), 95: ("Tormenta", "tormenta"),
    96: ("Tormenta con granizo", "tormenta"), 99: ("Tormenta con granizo", "tormenta"),
}


def descripcion(codigo: int) -> str:
    return CODIGOS.get(codigo, ("—", "nube"))[0]


def tipo_icono(codigo: int) -> str:
    return CODIGOS.get(codigo, ("—", "nube"))[1]


def _descargar() -> dict:
    params = {
        "latitude": config.CLIMA_LATITUD, "longitude": config.CLIMA_LONGITUD,
        "current": "temperature_2m,weather_code,is_day",
        "hourly": "temperature_2m,weather_code,is_day",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min",
        "timezone": "auto", "forecast_days": 5,
    }
    url = URL + "?" + urllib.parse.urlencode(params)
    peticion = urllib.request.Request(url, headers={"User-Agent": f"{config.NOMBRE_APP}/1.0"})
    with urllib.request.urlopen(peticion, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def _interpretar(d: dict) -> Clima:
    act = d["current"]
    hor = d["hourly"]
    # Primera hora de la previsión igual o posterior a la hora actual
    inicio = next((i for i, t in enumerate(hor["time"]) if t >= act["time"][:13]), 0)
    horas = [(hor["time"][i][11:13], hor["temperature_2m"][i], hor["weather_code"][i],
              bool(hor["is_day"][i]))
             for i in range(inicio + 1, min(inicio + 9, len(hor["time"])))]
    dia = d["daily"]
    dias = list(zip(dia["time"], dia["temperature_2m_max"], dia["temperature_2m_min"],
                    dia["weather_code"]))
    return Clima(act["temperature_2m"], act["weather_code"], bool(act["is_day"]),
                 dia["temperature_2m_max"][0], dia["temperature_2m_min"][0], horas, dias[:5])


class ServicioClima(QObject):
    cambiado = Signal()
    _resultado = Signal(object)  # dict descargado o None (desde el hilo)

    def __init__(self):
        super().__init__()
        self.clima: Clima | None = None
        guardado = almacen.cargar("clima", None)
        if guardado:
            try:
                self.clima = _interpretar(guardado)
            except (KeyError, IndexError, TypeError, ValueError):
                pass
        self._resultado.connect(self._al_descargar)
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self.actualizar)
        self._reloj.start(15 * 60 * 1000)
        self._ocupado = False
        self.actualizar()

    def actualizar(self) -> None:
        if self._ocupado:
            return
        self._ocupado = True

        def trabajo():
            try:
                self._resultado.emit(_descargar())
            except Exception as e:  # noqa: BLE001 - sin red, servidor caído...
                log.info("Clima no disponible: %s", e)
                self._resultado.emit(None)
        threading.Thread(target=trabajo, daemon=True).start()

    def _al_descargar(self, datos) -> None:
        self._ocupado = False
        if datos is None:
            QTimer.singleShot(2 * 60 * 1000, self.actualizar)  # reintentar pronto
            return
        try:
            self.clima = _interpretar(datos)
            almacen.guardar("clima", datos)
        except (KeyError, IndexError, TypeError, ValueError):
            log.exception("Respuesta de Open-Meteo inesperada")
        self.cambiado.emit()


_instancia: ServicioClima | None = None


def servicio() -> ServicioClima:
    global _instancia
    if _instancia is None:
        _instancia = ServicioClima()
    return _instancia
