"""Guardado de datos en JSON dentro de %LOCALAPPDATA%\\Muesca (escritura atómica)."""
import json
import logging
import os

from services.rutas import carpeta_datos

log = logging.getLogger(__name__)


def cargar(nombre: str, defecto):
    ruta = carpeta_datos() / f"{nombre}.json"
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return defecto
    except (OSError, ValueError):
        log.exception("No se pudo leer %s; se usa el valor por defecto", ruta)
        return defecto


def guardar(nombre: str, datos) -> None:
    ruta = carpeta_datos() / f"{nombre}.json"
    temporal = ruta.with_suffix(".tmp")
    try:
        with open(temporal, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1)
        os.replace(temporal, ruta)  # si se corta la luz, el archivo anterior sigue intacto
    except OSError:
        log.exception("No se pudo guardar %s", ruta)
