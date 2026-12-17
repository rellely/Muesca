"""Reiniciar Muesca (p. ej. tras cambiar la letra), soltando antes el bloqueo de instancia única."""
import os
import sys

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication

_bloqueo = None


def registrar_bloqueo(bloqueo) -> None:
    global _bloqueo
    _bloqueo = bloqueo


def reiniciar() -> None:
    if _bloqueo is not None:
        _bloqueo.unlock()  # si no, la nueva copia vería otra "en marcha" y se cerraría
    if getattr(sys, "frozen", False):  # Muesca.exe: se vuelve a abrir el propio .exe
        argumentos = sys.argv[1:]
    else:
        argumentos = [os.path.abspath(sys.argv[0])] + sys.argv[1:]
    QProcess.startDetached(sys.executable, argumentos, os.getcwd())
    QApplication.instance().quit()
