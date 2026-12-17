"""
Integración con Windows (fase 10). Funciona igual con Muesca.exe (empaquetado
con PyInstaller) que con el código fuente:

- Arranque con Windows: un valor "Muesca" en
  HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run que abre el lanzador
  Muesca.pyw con pythonw.exe (firmado por la Python Software Foundation, por
  eso lo acepta el Control inteligente de aplicaciones). Sale también en
  Configuración de Windows > Aplicaciones > Inicio; si se apaga allí, Windows
  lo apunta en StartupApproved y aquí se respeta.
- Acceso directo "Muesca" en el menú Inicio (y en el escritorio si se pide),
  con el icono de assets/muesca.ico.
- Si la carpeta de Muesca cambia (p. ej. al descargar un ZIP nuevo en otro
  sitio), al arrancar se actualizan la orden de inicio y el acceso directo.
"""
import logging
import os
import subprocess
import sys
import threading
from pathlib import Path

log = logging.getLogger(__name__)
ES_WINDOWS = sys.platform == "win32"
RAIZ = Path(__file__).resolve().parent.parent
LANZADOR = RAIZ / "Muesca.pyw"
ICONO = RAIZ / "assets" / "muesca.ico"
NOMBRE = "Muesca"
_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_APROBADOS = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
SIN_VENTANA = 0x08000000
EMPAQUETADO = bool(getattr(sys, "frozen", False))  # ¿es Muesca.exe?


def ubicacion() -> str:
    """Carpeta desde la que se ejecuta Muesca (la del .exe, o la del proyecto)."""
    return str(Path(sys.executable).parent if EMPAQUETADO else RAIZ)


def pythonw() -> str:
    """pythonw.exe del Python instalado (no el del entorno: el lanzador lo comprueba y lo repara)."""
    base = Path(getattr(sys, "_base_executable", "") or sys.executable)
    candidato = base.with_name("pythonw.exe")
    return str(candidato if candidato.exists() else base)


def orden_inicio() -> str:
    if EMPAQUETADO:
        return f'"{sys.executable}"'
    return f'"{pythonw()}" "{LANZADOR}"'


# ------------------------------------------------------------------ arranque con Windows
def arranque_activado() -> bool:
    """¿Se abre Muesca al iniciar sesión? (y no lo han apagado en Configuración de Windows)"""
    if not ES_WINDOWS:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as k:
            winreg.QueryValueEx(k, NOMBRE)
    except OSError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _APROBADOS) as k:
            datos, _ = winreg.QueryValueEx(k, NOMBRE)
            return not (isinstance(datos, bytes) and datos[:1] in (b"\x01", b"\x03"))  # 3 = apagado
    except OSError:
        return True


def apagado_en_windows() -> bool:
    """¿Está la entrada de inicio pero apagada desde Configuración de Windows > Aplicaciones > Inicio?"""
    return ES_WINDOWS and bool(_orden_guardada()) and not arranque_activado()


def poner_arranque(si: bool) -> None:
    if not ES_WINDOWS:
        return
    import winreg
    try:
        if si:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN) as k:
                winreg.SetValueEx(k, NOMBRE, 0, winreg.REG_SZ, orden_inicio())
            try:  # si estaba apagado en Configuración de Windows, volver a encenderlo
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _APROBADOS, 0, winreg.KEY_SET_VALUE) as k:
                    winreg.DeleteValue(k, NOMBRE)
            except OSError:
                pass
            log.info("Arranque con Windows activado: %s", orden_inicio())
        else:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, NOMBRE)
            log.info("Arranque con Windows desactivado")
    except OSError:
        log.exception("No se pudo cambiar el arranque con Windows")


def _orden_guardada() -> str:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as k:
            return str(winreg.QueryValueEx(k, NOMBRE)[0])
    except OSError:
        return ""


# ------------------------------------------------------------------------ accesos directos
def carpeta_menu_inicio() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


def carpeta_escritorio() -> Path:
    import ctypes
    from ctypes import wintypes
    buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf)  # CSIDL_DESKTOPDIRECTORY
    return Path(buf.value or Path.home() / "Desktop")


def crear_acceso(carpeta: Path) -> bool:
    """Crear (o rehacer) Muesca.lnk en `carpeta` con PowerShell (WScript.Shell, de Windows)."""
    if not ES_WINDOWS:
        return False

    def ps(texto) -> str:
        return "'" + str(texto).replace("'", "''") + "'"

    if EMPAQUETADO:  # el .exe lleva el icono dentro
        destino, argumentos, icono = sys.executable, "", sys.executable + ",0"
    else:
        destino, argumentos, icono = pythonw(), f'"{LANZADOR}"', str(ICONO) + ",0"
    guion = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({ps(carpeta / (NOMBRE + '.lnk'))});"
             f"$s.TargetPath={ps(destino)};$s.Arguments={ps(argumentos)};"
             f"$s.WorkingDirectory={ps(ubicacion())};$s.IconLocation={ps(icono)};"
             f"$s.Description={ps('Notch y barra de tareas')};$s.Save()")
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", guion],
                           capture_output=True, text=True, timeout=30, creationflags=SIN_VENTANA)
        if r.returncode != 0:
            log.error("No se pudo crear el acceso directo en %s: %s", carpeta, r.stderr.strip()[:300])
            return False
        log.info("Acceso directo creado en %s", carpeta)
        return True
    except (OSError, subprocess.SubprocessError):
        log.exception("No se pudo crear el acceso directo en %s", carpeta)
        return False


def acceso_escritorio() -> bool:
    return crear_acceso(carpeta_escritorio())


# ------------------------------------------------------------------------- al arrancar
def poner_al_dia(arrancar_con_windows: bool) -> None:
    """Al abrir Muesca (en segundo plano): orden de inicio según el ajuste y con la
    carpeta actual, y acceso del menú Inicio apuntando aquí."""
    if not ES_WINDOWS:
        return

    def trabajo():
        try:
            if arrancar_con_windows and _orden_guardada() != orden_inicio():
                poner_arranque(True)  # nuevo, o la carpeta ha cambiado
            elif not arrancar_con_windows and _orden_guardada():
                poner_arranque(False)
            from services import almacen
            ruta = ubicacion()
            acceso = carpeta_menu_inicio() / (NOMBRE + ".lnk")
            if almacen.cargar("acceso_menu_inicio", "") != ruta or not acceso.exists():
                if crear_acceso(carpeta_menu_inicio()):
                    almacen.guardar("acceso_menu_inicio", ruta)
            # Si ya había acceso en el escritorio de una carpeta anterior, ponerlo al día
            escritorio = carpeta_escritorio() / (NOMBRE + ".lnk")
            if escritorio.exists() and almacen.cargar("acceso_escritorio", "") != ruta:
                if crear_acceso(carpeta_escritorio()):
                    almacen.guardar("acceso_escritorio", ruta)
        except Exception:  # noqa: BLE001 - nunca debe impedir que arranque la app
            log.exception("No se pudo poner al día la integración con Windows")

    threading.Thread(target=trabajo, name="integracion", daemon=True).start()


def fijar_identidad() -> None:
    """Que Windows agrupe las ventanas de Muesca bajo su propio nombre e icono (no "Python")."""
    if ES_WINDOWS:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Muesca.Notch")
        except (OSError, AttributeError):
            pass
