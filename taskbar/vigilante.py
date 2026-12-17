"""
Proceso vigilante de la barra de tareas.

Se lanza aparte (y desvinculado) al activar la barra de Muesca. Cada segundo
comprueba que Muesca sigue viva y respondiendo; si se cierra de golpe, la
matan o se cuelga más de 8 s, vuelve a mostrar la barra de Windows tal como
estaba. Termina cuando Muesca termina.

Uso: pythonw vigilante.py <pid de Muesca> <hwnd de la barra de Muesca>
Solo usa la biblioteca estándar y ctypes (sin Qt), por si Qt es lo que falla.
"""
import ctypes
import logging
import os
import sys
import time
from ctypes import wintypes

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from taskbar import shell  # noqa: E402

COLGADA_S = 8
STILL_ACTIVE = 259
kernel32 = ctypes.WinDLL("kernel32")
user32 = ctypes.WinDLL("user32")
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
user32.IsHungAppWindow.argtypes = [wintypes.HWND]
user32.IsWindow.argtypes = [wintypes.HWND]


def viva(pid: int) -> bool:
    h = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        codigo = wintypes.DWORD()
        return bool(kernel32.GetExitCodeProcess(h, ctypes.byref(codigo))) and codigo.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(h)


def main(args: list[str] | None = None) -> None:
    args = sys.argv[1:] if args is None else args
    pid, hwnd = int(args[0]), int(args[1])
    logging.basicConfig(filename=str(shell.archivo_estado().with_name("vigilante.log")), level=logging.INFO,
                        format="%(asctime)s %(message)s")
    logging.info("Vigilando Muesca (pid %s)", pid)
    colgada_desde = None
    while True:
        time.sleep(1)
        if not viva(pid):
            logging.info("Muesca ya no está en marcha: restaurando la barra de Windows")
            shell.restaurar_windows()
            return
        if not shell.archivo_estado().exists():
            continue  # la barra de Windows ya está restaurada (p. ej. se desactivó la de Muesca)
        if user32.IsWindow(hwnd) and user32.IsHungAppWindow(hwnd):
            colgada_desde = colgada_desde or time.monotonic()
            if time.monotonic() - colgada_desde > COLGADA_S:
                logging.info("Muesca no responde: restaurando la barra de Windows")
                shell.restaurar_windows()
                colgada_desde = None
        else:
            colgada_desde = None


if __name__ == "__main__":
    main()
