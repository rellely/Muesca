"""
SCRIPT DE EMERGENCIA: vuelve a mostrar la barra de tareas de Windows.

Úsalo si la barra de Windows no aparece (por ejemplo, tras un cierre raro de
Muesca). Doble clic en este archivo, o desde una terminal:
    py restaurar_barra.py

Qué hace:
  1. Avisa a Muesca (si sigue abierta) para que deje de usar su barra.
  2. Muestra la barra de Windows en todos los monitores y le devuelve su
     estado original ("ocultar automáticamente" incluido).
  3. Si aun así no aparece, reinicia el Explorador de Windows (como último recurso).

Con --inicio (lo usa la entrada RunOnce del registro al iniciar sesión) va en
silencio: espera a que arranque el Explorador y solo restaura si quedó la
barra oculta de una sesión anterior y Muesca no la está usando ahora.
Solo usa la biblioteca estándar: funciona aunque no estén instaladas las librerías de Muesca.
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from taskbar import shell  # noqa: E402


def al_iniciar_sesion() -> None:
    """Modo --inicio: restaurar lo que quedara de una sesión anterior, sin preguntar."""
    for _ in range(120):  # el Explorador puede tardar en crear su barra
        if shell.barras_windows():
            break
        time.sleep(0.5)
    if shell.archivo_estado().exists() and not shell.muesca_sigue_usandola():
        shell.restaurar_windows()
    elif not shell.muesca_sigue_usandola():
        shell.quitar_runonce()


def main() -> None:
    if not shell.ES_WINDOWS:
        print("Este script es para Windows.")
        return
    # 1. Pedir a Muesca que suelte la barra (la desactiva en sus ajustes)
    aviso = shell.archivo_estado().with_name("barra_parar")
    aviso.parent.mkdir(parents=True, exist_ok=True)
    aviso.write_text("1")
    # Muesca borra el aviso al soltarla; si está colgada o cerrada, seguir a los 3 s
    for _ in range(30):
        if not aviso.exists():
            break
        time.sleep(0.1)
    aviso.unlink(missing_ok=True)
    # 2. Restaurar
    shell.restaurar_windows()
    time.sleep(0.5)
    visibles = [h for h in shell.barras_windows() if shell.user32.IsWindowVisible(h)]
    if visibles:
        print("La barra de tareas de Windows está visible de nuevo.")
        return
    # 3. Último recurso: reiniciar el Explorador
    print("La barra sigue sin aparecer: reiniciando el Explorador de Windows...")
    subprocess.run(["taskkill", "/f", "/im", "explorer.exe"], capture_output=True)
    time.sleep(1.0)
    subprocess.Popen(["explorer.exe"])
    print("Hecho. Si aún no aparece, reinicia el ordenador.")


if __name__ == "__main__":
    if "--inicio" in sys.argv:
        if shell.ES_WINDOWS:
            al_iniciar_sesion()
        sys.exit(0)
    main()
    if sys.stdout is not None and sys.stdin is not None and sys.stdin.isatty():
        try:
            input("Pulsa Intro para cerrar...")
        except EOFError:
            pass
