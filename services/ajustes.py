"""
Ajustes que el usuario cambia desde el menú de configuración (engranaje).

Se guardan en ajustes.json. Los valores de config.py son los predeterminados:
si un ajuste no se ha tocado nunca, manda config.py. Al arrancar,
aplicar_a_config() vuelca los ajustes guardados sobre config para que el
resto de la app los use sin cambios.
"""
from PySide6.QtCore import QObject, Signal

import config
from services import almacen

# Fondos disponibles: (clave, nombre, color RGB o None si es el cristal desenfocado)
FONDOS = [
    ("cristal", "Cristal", None),
    ("negro", "Negro", (0, 0, 0)),
    ("grafito", "Grafito", (30, 30, 33)),
    ("azul", "Azul noche", (11, 24, 52)),
    ("berenjena", "Berenjena", (36, 17, 50)),
    ("bosque", "Bosque", (11, 36, 26)),
]
COLORES = {clave: color for clave, _, color in FONDOS}

# Ajustes que solo se aplican del todo al reiniciar la app
NECESITAN_REINICIO = {"letra_gruesa", "motor_letras"}


def _predeterminados() -> dict:
    return {
        "fondo": "cristal" if config.MODO_FONDO == "auto" else "negro",
        "letra_gruesa": config.LETRA_MAS_GRUESA,
        "motor_letras": config.MOTOR_LETRAS,
    }


class ServicioAjustes(QObject):
    cambiado = Signal(str)  # clave del ajuste

    def __init__(self):
        super().__init__()
        self.valores = _predeterminados()
        guardados = almacen.cargar("ajustes", {})
        if isinstance(guardados, dict):
            self.valores.update({k: v for k, v in guardados.items() if k in self.valores})
        if self.valores["fondo"] not in COLORES:
            self.valores["fondo"] = "negro"
        self._al_arrancar = dict(self.valores)  # para saber si hace falta reiniciar

    def get(self, clave: str):
        return self.valores[clave]

    def poner(self, clave: str, valor) -> None:
        if self.valores.get(clave) == valor:
            return
        self.valores[clave] = valor
        almacen.guardar("ajustes", self.valores)
        aplicar_a_config(self)
        self.cambiado.emit(clave)

    def reinicio_pendiente(self) -> bool:
        return any(self.valores[k] != self._al_arrancar[k] for k in NECESITAN_REINICIO)


def aplicar_a_config(srv: "ServicioAjustes | None" = None) -> None:
    """Vuelca los ajustes guardados sobre config (llamar al arrancar, antes de crear la interfaz)."""
    v = (srv or servicio()).valores
    color = COLORES.get(v["fondo"])
    config.MODO_FONDO = "auto" if color is None else "solido"
    if color is not None:
        config.FONDO_SOLIDO = (*color, 255)
    config.LETRA_MAS_GRUESA = bool(v["letra_gruesa"])
    config.MOTOR_LETRAS = v["motor_letras"]


_instancia: ServicioAjustes | None = None


def servicio() -> ServicioAjustes:
    global _instancia
    if _instancia is None:
        _instancia = ServicioAjustes()
    return _instancia
