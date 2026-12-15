"""
Tipografías.

- Texto: Inter (licencia SIL Open Font License), incluida en assets/fuentes
  para que se vea igual en cualquier equipo. Para los números grandes se
  usa su variante "Inter Display". Si no se pudiera cargar, se recurre a
  Segoe UI Variable (Windows 11) o Segoe UI (Windows 10).
- Iconos: Segoe Fluent Icons (Windows 11) o Segoe MDL2 Assets (Windows 10),
  que comparten los mismos códigos.
"""
import logging
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase

log = logging.getLogger(__name__)
CARPETA = Path(__file__).resolve().parent.parent / "assets" / "fuentes"

_cache: dict[str, str | None] = {}


def _primera_disponible(candidatas: list[str]) -> str | None:
    familias = set(QFontDatabase.families())
    for nombre in candidatas:
        if nombre in familias:
            return nombre
    return None


def _cargar_incluidas() -> None:
    for archivo in sorted(CARPETA.glob("*.ttf")):
        if QFontDatabase.addApplicationFont(str(archivo)) < 0:
            log.warning("No se pudo cargar la fuente %s", archivo.name)


def inicializar() -> None:
    """Llamar una vez tras crear QApplication."""
    _cargar_incluidas()
    _cache["texto"] = _primera_disponible(
        ["Inter", "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI"]) or "Sans Serif"
    _cache["display"] = _primera_disponible(
        ["Inter Display", "Inter", "Segoe UI Variable Display", "Segoe UI Variable", "Segoe UI"]) \
        or _cache["texto"]
    log.info("Tipografía: %s / %s", _cache["texto"], _cache["display"])
    _cache["iconos"] = _primera_disponible(["Segoe Fluent Icons", "Segoe MDL2 Assets"])


# Un grado más de grosor (config.LETRA_MAS_GRUESA), como la letra de los iPhone
_MAS_GRUESA = {
    QFont.Weight.Light: QFont.Weight.Normal,
    QFont.Weight.Normal: QFont.Weight.Medium,
    QFont.Weight.Medium: QFont.Weight.DemiBold,
    QFont.Weight.DemiBold: QFont.Weight.Bold,
}


def fuente(px: float, peso: QFont.Weight = QFont.Weight.Normal, display: bool = False) -> QFont:
    """Fuente de texto con tamaño en píxeles lógicos."""
    import config
    if config.LETRA_MAS_GRUESA:
        peso = _MAS_GRUESA.get(peso, peso)
    f = QFont(_cache.get("display" if display else "texto", "Segoe UI"))
    f.setPixelSize(max(1, round(px)))
    f.setWeight(peso)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return f


def fuente_iconos(px: float) -> QFont | None:
    """Fuente de iconos, o None si el sistema no la tiene."""
    familia = _cache.get("iconos")
    if not familia:
        return None
    f = QFont(familia)
    f.setPixelSize(max(1, round(px)))
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return f
