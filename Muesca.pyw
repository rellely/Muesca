r"""
Lanzador con doble clic (sin terminal).

La primera vez crea un entorno de Python e instala las librerías de
requirements.txt, mostrando una ventanita de progreso. Las siguientes veces
abre el notch directamente. Si requirements.txt cambia en una fase nueva,
vuelve a instalar solo lo que falte.

El entorno va en %LOCALAPPDATA%\Muesca\venv (ruta corta y fija), no en la
carpeta del proyecto:
- Windows limita las rutas a 260 caracteres y algunas librerías (PySide6)
  tienen archivos muy anidados; con la carpeta del ZIP dentro de Descargas
  se superaba el límite y la instalación fallaba.
- Así se comparte entre copias del proyecto: un ZIP nuevo no reinstala todo.

Se abre con pythonw (sin consola), que va firmado por la Python Software
Foundation, por eso lo acepta el Control inteligente de aplicaciones.
"""
import hashlib
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

CARPETA = Path(__file__).resolve().parent
EN_WINDOWS = os.name == "nt"
if EN_WINDOWS and os.environ.get("LOCALAPPDATA"):
    VENV = Path(os.environ["LOCALAPPDATA"]) / "Muesca" / "venv"
else:
    VENV = CARPETA / ".venv"
PY = VENV / ("Scripts/python.exe" if EN_WINDOWS else "bin/python")
PYW = VENV / ("Scripts/pythonw.exe" if EN_WINDOWS else "bin/python")
MARCA = VENV / "instalado.txt"
REGISTRO = CARPETA / "instalacion.log"
SIN_VENTANA = 0x08000000 if EN_WINDOWS else 0  # CREATE_NO_WINDOW


def _huella() -> str:
    """Huella de requirements.txt: si cambia, hay que reinstalar."""
    return hashlib.sha256((CARPETA / "requirements.txt").read_bytes()).hexdigest()


def _paquetes_rotos() -> bool:
    """¿Fallan las importaciones de las librerías de Windows? (p. ej. instalación a medias)."""
    if not EN_WINDOWS or not PY.exists():
        return False
    prueba = "import PySide6.QtWidgets, psutil, zoneinfo; zoneinfo.ZoneInfo('Europe/Madrid')"
    r = subprocess.run([str(PY), "-c", prueba], cwd=CARPETA, capture_output=True,
                       creationflags=SIN_VENTANA)
    if r.returncode != 0:
        with open(REGISTRO, "a", encoding="utf-8") as log:
            log.write("\nComprobación de paquetes fallida:\n" + r.stderr.decode(errors="replace"))
    return r.returncode != 0


def _hace_falta_instalar() -> bool:
    return (not PY.exists() or not MARCA.exists() or MARCA.read_text().strip() != _huella()
            or _paquetes_rotos())


def _ejecutar(args: list[str], log) -> None:
    log.write(f"\n> {' '.join(map(str, args))}\n")
    log.flush()
    r = subprocess.run(args, cwd=CARPETA, stdout=log, stderr=subprocess.STDOUT,
                       creationflags=SIN_VENTANA)
    if r.returncode != 0:
        raise RuntimeError(f"Falló: {' '.join(map(str, args))}")


def _instalar() -> None:
    with open(REGISTRO, "w", encoding="utf-8") as log:
        if not PY.exists():
            VENV.parent.mkdir(parents=True, exist_ok=True)
            # sys.executable puede ser pythonw.exe: para crear el entorno usamos python.exe
            base = Path(sys.executable)
            if base.name.lower() == "pythonw.exe":
                base = base.with_name("python.exe")
            _ejecutar([str(base), "-m", "venv", str(VENV)], log)
        _ejecutar([str(PY), "-m", "pip", "install", "--disable-pip-version-check",
                   "-r", "requirements.txt"], log)
        if _paquetes_rotos():
            # Reinstalar desde cero las librerías que fallan, sin usar la caché de pip
            _ejecutar([str(PY), "-m", "pip", "install", "--disable-pip-version-check",
                       "--force-reinstall", "--no-cache-dir", "-r", "requirements.txt"], log)
            if _paquetes_rotos():
                raise RuntimeError("Las librerías siguen sin cargar tras reinstalarlas")
    MARCA.write_text(_huella())


def _ultimas_lineas(ruta: Path, n: int = 15) -> str:
    try:
        return "\n".join(ruta.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
    except OSError:
        return ""


def _aviso(titulo: str, texto: str) -> None:
    """Mensaje de error, con tkinter o, si no está, con MessageBox de Windows."""
    try:
        import tkinter.messagebox as mb
        import tkinter as tk
        raiz = tk.Tk()
        raiz.withdraw()
        mb.showerror(titulo, texto)
        raiz.destroy()
    except Exception:  # noqa: BLE001
        if EN_WINDOWS:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, texto, titulo, 0x10)
        else:
            print(f"{titulo}: {texto}", file=sys.stderr)


def _instalar_con_ventana() -> bool:
    """Instala en segundo plano mostrando una ventana de espera. True si fue bien."""
    resultado: dict = {}

    def trabajo():
        try:
            _instalar()
            resultado["ok"] = True
        except Exception as e:  # noqa: BLE001
            resultado["error"] = str(e)

    hilo = threading.Thread(target=trabajo, daemon=True)
    hilo.start()
    try:
        import tkinter as tk
        from tkinter import ttk
        raiz = tk.Tk()
        raiz.title("Muesca")
        raiz.resizable(False, False)
        raiz.attributes("-topmost", True)
        tk.Label(raiz, text="Preparando Muesca por primera vez…\n"
                            "Descargando librerías (1-3 minutos).",
                 font=("Segoe UI", 11), padx=24, pady=16, justify="left").pack()
        barra = ttk.Progressbar(raiz, mode="indeterminate", length=320)
        barra.pack(padx=24, pady=(0, 20))
        barra.start(12)
        raiz.update_idletasks()
        x = (raiz.winfo_screenwidth() - raiz.winfo_width()) // 2
        y = (raiz.winfo_screenheight() - raiz.winfo_height()) // 3
        raiz.geometry(f"+{x}+{y}")

        def comprobar():
            if hilo.is_alive():
                raiz.after(200, comprobar)
            else:
                raiz.destroy()
        comprobar()
        raiz.mainloop()
    except Exception:  # noqa: BLE001 - sin tkinter: esperar sin ventana
        hilo.join()
    hilo.join()

    if "error" in resultado:
        _aviso("Muesca: no se pudo instalar",
               f"{resultado['error']}\n\nÚltimas líneas de {REGISTRO.name}:\n\n"
               f"{_ultimas_lineas(REGISTRO)}")
        return False
    return True


def _arrancar() -> None:
    """Abre el notch y comprueba que no se cierre nada más empezar."""
    salida = CARPETA / "errores.log"
    with open(salida, "w", encoding="utf-8") as f:
        proceso = subprocess.Popen([str(PYW), str(CARPETA / "main.py"), *sys.argv[1:]],
                                   cwd=CARPETA, stdout=f, stderr=subprocess.STDOUT,
                                   creationflags=SIN_VENTANA)
    for _ in range(40):  # 4 segundos
        time.sleep(0.1)
        if proceso.poll() is not None:
            break
    if proceso.returncode not in (None, 0):
        _aviso("Muesca se ha cerrado con un error",
               f"Copia este texto y pásaselo a Claude:\n\n{_ultimas_lineas(salida)}")


if __name__ == "__main__":
    if not _hace_falta_instalar() or _instalar_con_ventana():
        _arrancar()
