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


# ---------------------------------------------------------------------------- desinstalar
def carpeta_borrable() -> Path | None:
    """Carpeta del programa que se puede borrar al desinstalar, o None si no es seguro.
    Solo si es claramente la de Muesca (tiene Muesca.exe, o Muesca.pyw + main.py),
    no es una carpeta del sistema ni del usuario (Descargas, Escritorio...) y no es
    una copia de desarrollo (con .git)."""
    carpeta = Path(ubicacion()).resolve()
    if EMPAQUETADO:
        propia = (carpeta / "Muesca.exe").exists()
    else:
        propia = (carpeta / "Muesca.pyw").exists() and (carpeta / "main.py").exists()
    casa = Path.home().resolve()
    prohibidas = {casa, casa / "Downloads", casa / "Desktop", casa / "Documents", casa / "Descargas",
                  casa / "Escritorio", casa / "Documentos", Path(carpeta.anchor)}
    for variable in ("USERPROFILE", "PROGRAMFILES", "PROGRAMFILES(X86)", "WINDIR", "APPDATA", "LOCALAPPDATA"):
        if os.environ.get(variable):
            prohibidas.add(Path(os.environ[variable]).resolve())
    if not propia or carpeta in prohibidas or len(carpeta.parts) < 3 or (carpeta / ".git").exists():
        return None
    return carpeta


def desinstalar() -> Path | None:
    """Quitar Muesca de Windows: arranque, accesos directos y barra de tareas (ya),
    y dejar en marcha un pequeño .cmd que, cuando Muesca se haya cerrado, borra su
    carpeta y sus datos (%LOCALAPPDATA%\\Muesca). Hay que cerrar Muesca justo después.
    Devuelve la carpeta del programa que se borrará (None si no se borra)."""
    if not ES_WINDOWS:
        return None
    import winreg
    poner_arranque(False)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _APROBADOS, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, NOMBRE)
    except OSError:
        pass
    for carpeta in (carpeta_menu_inicio(), carpeta_escritorio()):
        (carpeta / (NOMBRE + ".lnk")).unlink(missing_ok=True)
    from taskbar import shell
    shell.restaurar_windows()   # por si la barra de Muesca estaba activa (quita también RunOnce)
    shell.quitar_runonce()

    datos = Path(os.environ.get("LOCALAPPDATA", "")) / NOMBRE
    programa = carpeta_borrable()
    a_borrar = [str(p) for p in (programa, datos) if p is not None and p.name]
    pid = os.getpid()
    lineas = ["@echo off", "chcp 65001 >nul",
              "rem Desinstalar Muesca: esperar a que se cierre y borrar sus carpetas",
              ":espera",
              f'tasklist /fi "PID eq {pid}" | find "{pid}" >nul && (ping -n 2 127.0.0.1 >nul & goto espera)',
              "ping -n 3 127.0.0.1 >nul"]
    for i, ruta in enumerate(a_borrar):
        # Reintentar unos segundos: el vigilante de la barra tarda hasta 1 s en cerrarse
        lineas += [f"set /a n{i}=0", f":borrar{i}", f'rmdir /s /q "{ruta}" 2>nul',
                   f'if exist "{ruta}" if %n{i}% lss 15 (set /a n{i}+=1 & ping -n 2 127.0.0.1 >nul & goto borrar{i})']
    lineas.append('del "%~f0"')
    guion = Path(os.environ.get("TEMP", str(Path.home()))) / "desinstalar_muesca.cmd"
    guion.write_bytes("\r\n".join(lineas).encode("utf-8") + b"\r\n")
    # (ping como pausa: "timeout" no funciona sin una consola a la vista)
    for extra in (0x01000000, 0):  # CREATE_BREAKAWAY_FROM_JOB si se puede: que siga al cerrarse Muesca
        try:
            subprocess.Popen(["cmd", "/c", str(guion)], creationflags=SIN_VENTANA | extra, close_fds=True)
            break
        except OSError:
            continue
    log.info("Desinstalando Muesca: se borrarán %s", a_borrar)
    return programa
