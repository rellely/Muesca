"""
Recordatorios con fecha y hora, repetición, posponer y completar.
Se guardan en recordatorios.json. Cada 10 s se comprueba si vence alguno.
"""
import calendar
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer, Signal

from services import almacen

REPETICIONES = {
    "no": "Una vez",
    "diario": "Cada día",
    "laborables": "Laborables",
    "semanal": "Cada semana",
    "mensual": "Cada mes",
}


@dataclass
class Recordatorio:
    id: str
    texto: str
    cuando: str              # fecha y hora local en ISO ("2026-12-15T18:00:00")
    repetir: str = "no"
    avisado: bool = False    # ya se mostró el aviso y espera respuesta

    @property
    def fecha(self) -> datetime:
        return datetime.fromisoformat(self.cuando)


def _sumar_mes(d: datetime) -> datetime:
    anio, mes = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    dia = min(d.day, calendar.monthrange(anio, mes)[1])
    return d.replace(year=anio, month=mes, day=dia)


def siguiente(d: datetime, repetir: str) -> datetime:
    """Siguiente repetición posterior a ahora."""
    ahora = datetime.now()
    while d <= ahora:
        if repetir == "diario":
            d += timedelta(days=1)
        elif repetir == "laborables":
            d += timedelta(days=1)
            while d.weekday() >= 5:  # sábado o domingo
                d += timedelta(days=1)
        elif repetir == "semanal":
            d += timedelta(weeks=1)
        elif repetir == "mensual":
            d = _sumar_mes(d)
        else:
            break
    return d


class ServicioRecordatorios(QObject):
    cambiado = Signal()
    vencido = Signal(object)  # Recordatorio

    def __init__(self):
        super().__init__()
        self._lista = [Recordatorio(**r) for r in almacen.cargar("recordatorios", [])]
        # Los que se avisaron y no se contestaron (p. ej. se cerró la app) vuelven a avisar
        for r in self._lista:
            r.avisado = False
        self._reloj = QTimer(self)
        self._reloj.setInterval(10_000)
        self._reloj.timeout.connect(self.comprobar)
        self._reloj.start()

    def lista(self) -> list[Recordatorio]:
        return sorted(self._lista, key=lambda r: r.cuando)

    def anadir(self, texto: str, cuando: datetime, repetir: str = "no") -> None:
        texto = texto.strip()
        if not texto:
            return
        self._lista.append(Recordatorio(uuid.uuid4().hex, texto,
                                        cuando.replace(microsecond=0).isoformat(), repetir))
        self._guardar()
        self.comprobar()

    def _buscar(self, id_: str) -> Recordatorio | None:
        return next((r for r in self._lista if r.id == id_), None)

    def completar(self, id_: str) -> None:
        r = self._buscar(id_)
        if r is None:
            return
        if r.repetir == "no":
            self._lista.remove(r)
        else:
            r.cuando = siguiente(r.fecha, r.repetir).isoformat()
            r.avisado = False
        self._guardar()

    def posponer(self, id_: str, minutos: int) -> None:
        r = self._buscar(id_)
        if r is not None:
            r.cuando = (datetime.now() + timedelta(minutes=minutos)).replace(microsecond=0).isoformat()
            r.avisado = False
            self._guardar()

    def borrar(self, id_: str) -> None:
        self._lista = [r for r in self._lista if r.id != id_]
        self._guardar()

    def comprobar(self) -> None:
        ahora = datetime.now()
        for r in self.lista():
            if not r.avisado and r.fecha <= ahora:
                r.avisado = True
                self.vencido.emit(r)
        self.cambiado.emit()

    def _guardar(self) -> None:
        almacen.guardar("recordatorios", [asdict(r) for r in self._lista])
        self.cambiado.emit()


_instancia: ServicioRecordatorios | None = None


def servicio() -> ServicioRecordatorios:
    global _instancia
    if _instancia is None:
        _instancia = ServicioRecordatorios()
    return _instancia
