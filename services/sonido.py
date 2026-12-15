"""Sonido de aviso del sistema (sin archivos propios)."""
import sys


def avisar() -> None:
    if sys.platform == "win32":
        import winsound
        winsound.MessageBeep(winsound.MB_ICONASTERISK)
