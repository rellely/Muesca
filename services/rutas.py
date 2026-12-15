"""Carpetas de datos de la app (%LOCALAPPDATA%\\Muesca en Windows)."""
import os
from pathlib import Path

import config


def carpeta_datos(*sub: str) -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    carpeta = Path(base, config.NOMBRE_APP, *sub)
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta
