"""
Selección de tipografías: Segoe UI Variable si existe (Windows 11),
si no Segoe UI (Windows 10). Iconos: Segoe Fluent Icons (Windows 11) o
Segoe MDL2 Assets (Windows 10), que comparten los mismos códigos.
"""
from PySide6.QtGui import QFont, QFontDatabase

_cache: dict[str, str | None] = {}


def _primera_disponible(candidatas: list[str]) -> str | None:
    familias = set(QFontDatabase.families())
    for nombre in candidatas:
        if nombre in familias:
            return nombre
    return None


def inicializar() -> None:
    """Llamar una vez tras crear QApplication."""
    _cache["texto"] = _primera_disponible(
        ["Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI"]) or "Sans Serif"
    _cache["display"] = _primera_disponible(
        ["Segoe UI Variable Display", "Segoe UI Variable", "Segoe UI"]) or _cache["texto"]
    _cache["iconos"] = _primera_disponible(["Segoe Fluent Icons", "Segoe MDL2 Assets"])


def fuente(px: float, peso: QFont.Weight = QFont.Weight.Normal, display: bool = False) -> QFont:
    """Fuente de texto con tamaño en píxeles lógicos."""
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
