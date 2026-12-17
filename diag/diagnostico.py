"""Diagnóstico: botón Desinstalar (quita arranque, accesos, barra y borra carpetas)."""
import ctypes, os, shutil, subprocess, sys, time, winreg
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
copia = r"C:\pruebas\MuescaCopia"
shutil.copytree(RAIZ, copia, ignore=shutil.ignore_patterns(".git", "__pycache__"))
u32 = ctypes.windll.user32
datos = os.path.join(os.environ["LOCALAPPDATA"], "Muesca")
menu = os.path.join(os.environ["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs", "Muesca.lnk")
escritorio = os.path.join(os.path.expanduser("~"), "Desktop", "Muesca.lnk")

def valor(ruta, nombre):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ruta) as k:
            return winreg.QueryValueEx(k, nombre)[0]
    except OSError:
        return None

def estado(tag):
    tray = u32.FindWindowW("Shell_TrayWnd", None)
    print(f"[{tag}] copia={os.path.exists(copia)} datos={os.path.exists(datos)} "
          f"run={bool(valor(r'Software\Microsoft\Windows\CurrentVersion\Run', 'Muesca'))} "
          f"runonce={bool(valor(r'Software\Microsoft\Windows\CurrentVersion\RunOnce', 'MuescaRestaurarBarra'))} "
          f"menu={os.path.exists(menu)} escritorio={os.path.exists(escritorio)} "
          f"barra_windows={bool(u32.IsWindowVisible(tray))}", flush=True)

estado("antes")
p = subprocess.Popen([sys.executable, os.path.join(copia, "diag", "desinstalar_app.py"), "-platform", "windows:fontengine=freetype"],
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                     cwd=r"C:\pruebas")
for linea in p.stdout:
    print(linea.rstrip()[:300], flush=True)
    if "listo para desinstalar" in linea:
        estado("con Muesca instalada")
p.wait()
for s in (2, 6, 12, 20):
    time.sleep(s - (0 if s == 2 else {6: 2, 12: 6, 20: 12}[s]))
    estado(f"{s} s tras cerrar")
