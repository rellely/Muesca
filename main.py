"""
Punto de entrada.

Uso:
    python main.py          # arranca el notch
    python main.py --demo   # además, enciende/apaga indicadores para probar
"""
import argparse
import logging
import os
import sys
from pathlib import Path

from PySide6.QtCore import QDir, QLockFile
from PySide6.QtWidgets import QApplication

import config
from widgets import fuentes


def _carpeta_datos() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    carpeta = Path(base) / config.NOMBRE_APP
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def _manejadores() -> list[logging.Handler]:
    manejadores: list[logging.Handler] = [
        logging.FileHandler(_carpeta_datos() / "registro.log", encoding="utf-8")]
    # En el .exe sin consola sys.stderr es None: solo se registra en archivo
    if sys.stderr is not None:
        manejadores.append(logging.StreamHandler())
    return manejadores


def _configurar_registro() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=_manejadores(),
    )

    # Que un error inesperado quede en el registro en vez de perderse
    def _excepcion(tipo, valor, tb):
        logging.getLogger("main").critical("Error no controlado", exc_info=(tipo, valor, tb))
    sys.excepthook = _excepcion


def main() -> int:
    parser = argparse.ArgumentParser(description=config.NOMBRE_APP)
    parser.add_argument("--demo", action="store_true", help="prueba de indicadores")
    args = parser.parse_args()

    _configurar_registro()
    app = QApplication(sys.argv)
    app.setApplicationName(config.NOMBRE_APP)
    app.setQuitOnLastWindowClosed(False)

    # Una sola instancia: si ya hay un notch abierto, salir sin hacer nada
    bloqueo = QLockFile(QDir.temp().filePath(f"{config.NOMBRE_APP}.lock"))
    if not bloqueo.tryLock(100):
        logging.info("Ya hay una instancia en marcha")
        return 0

    fuentes.inicializar()
    from notch.ventana import VentanaNotch  # tras inicializar las fuentes
    notch = VentanaNotch(demo=args.demo)
    notch.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
