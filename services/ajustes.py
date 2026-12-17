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

# Apartados (pestañas) que se pueden ocultar: (clave, nombre, descripción, icono)
# Inicio y Configuración están siempre visibles.
APARTADOS = [
    ("controles", "Controles", "Volumen, brillo, Wi-Fi, Bluetooth, energía", "deslizadores"),
    ("microfono", "Micrófono y llamada", "Silenciar, contador y niveles de sonido", "auriculares"),
    ("notificaciones", "Notificaciones", "Historial de notificaciones de Windows", "notificacion"),
    ("widgets", "Widgets", "Reloj, clima, tareas, fotos, sistema...", "widgets"),
    ("recordatorios", "Recordatorios", "Avisos con hora y repetición", "calendario"),
    ("portapapeles", "Portapapeles", "Historial de lo que copias", "portapapeles"),
    ("bandeja", "Bandeja", "Arrastrar archivos al notch", "carpeta"),
]

# Ajustes que solo se aplican del todo al reiniciar la app
NECESITAN_REINICIO = {"letra_gruesa", "motor_letras"}


def _predeterminados() -> dict:
    return {
        "forma": config.FORMA,
        "fondo": "cristal" if config.MODO_FONDO == "auto" else "negro",
        "letra_gruesa": config.LETRA_MAS_GRUESA,
        "motor_letras": config.MOTOR_LETRAS,
        "apartados_ocultos": [],
        "widgets_ocultos": [],
        "barra_tareas": config.BARRA_TAREAS,
        "barra_forma": config.BARRA_FORMA,
        "arrancar_con_windows": config.ARRANCAR_CON_WINDOWS,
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

    def apartado_visible(self, clave: str) -> bool:
        return clave not in self.valores["apartados_ocultos"]

    def mostrar_apartado(self, clave: str, si: bool) -> None:
        ocultos = [c for c in self.valores["apartados_ocultos"] if c != clave]
        if not si:
            ocultos.append(clave)
        self.poner("apartados_ocultos", ocultos)

    def widget_visible(self, clave: str) -> bool:
        return clave not in self.valores["widgets_ocultos"]

    def mostrar_widget(self, clave: str, si: bool) -> None:
        ocultos = [c for c in self.valores["widgets_ocultos"] if c != clave]
        if not si:
            ocultos.append(clave)
        self.poner("widgets_ocultos", ocultos)

    def reinicio_pendiente(self) -> bool:
        return any(self.valores[k] != self._al_arrancar[k] for k in NECESITAN_REINICIO)


def aplicar_a_config(srv: "ServicioAjustes | None" = None) -> None:
    """Vuelca los ajustes guardados sobre config (llamar al arrancar, antes de crear la interfaz)."""
    v = (srv or servicio()).valores
    color = COLORES.get(v["fondo"])
    config.MODO_FONDO = "auto" if color is None else "solido"
    if color is not None:
        config.FONDO_SOLIDO = (*color, 255)
    config.FORMA = "isla" if v["forma"] == "isla" else "notch"
    config.BARRA_FORMA = "unida" if v["barra_forma"] == "unida" else "isla"
    config.LETRA_MAS_GRUESA = bool(v["letra_gruesa"])
    config.MOTOR_LETRAS = v["motor_letras"]


_instancia: ServicioAjustes | None = None


def servicio() -> ServicioAjustes:
    global _instancia
    if _instancia is None:
        _instancia = ServicioAjustes()
    return _instancia
