"""Diagnóstico fase 6: barra de tareas (restauración en todos los casos, flecha, ancho)."""
import ctypes, os, subprocess, sys, tempfile, time
from ctypes import wintypes
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from taskbar import shell
u32 = ctypes.windll.user32

def estado(tag):
    tray = u32.FindWindowW("Shell_TrayWnd", None)
    r = wintypes.RECT(); u32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    print(f"[{tag}] tray_visible={bool(u32.IsWindowVisible(tray))} autoocultar={shell.estado_autoocultar()} "
          f"area=({r.left},{r.top},{r.right},{r.bottom}) estado_json={shell.archivo_estado().exists()} "
          f"runonce={shell.hay_runonce()}", flush=True)

def hijo(ms, hasta="HIJO: listo"):
    p = subprocess.Popen([sys.executable, os.path.join(RAIZ, "diag", "barra_app.py"), str(ms),
                          "-platform", "windows:fontengine=freetype"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    for linea in p.stdout:
        print(linea[:400].rstrip() if not linea.startswith("PNG") else linea.rstrip(), flush=True)
        if hasta in linea:
            break
    return p

def pids_vigilante():
    out = subprocess.run(["wmic", "process", "where", "name like 'python%'", "get", "processid,commandline"],
                         capture_output=True, text=True).stdout
    return [int(l.split()[-1]) for l in out.splitlines() if "vigilante.py" in l and l.split()[-1].isdigit()]

def vigilantes_ps():
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*vigilante.py*' } | "
                          "Select-Object -ExpandProperty ProcessId"], capture_output=True, text=True).stdout
    return [int(x) for x in out.split() if x.isdigit()]

estado("antes")
print("=== 1) barra: ancho, flecha de iconos ocultos ===", flush=True)
p = hijo(60000)
estado("con barra")
vs = vigilantes_ps(); print("vigilantes:", vs, flush=True)

print("=== 2) matar el vigilante: Muesca lanza otro ===", flush=True)
for v in vs:
    subprocess.run(["taskkill", "/f", "/pid", str(v)], capture_output=True)
time.sleep(3)
vs2 = vigilantes_ps(); print("vigilantes tras matarlo:", vs2, flush=True)

print("=== 3) matar Muesca Y el vigilante a la vez (como un apagón) ===", flush=True)
subprocess.run(["taskkill", "/f", "/pid", str(p.pid)], capture_output=True)
for v in vs2:
    subprocess.run(["taskkill", "/f", "/pid", str(v)], capture_output=True)
time.sleep(2)
estado("todo muerto (sin restaurar aún)")
r = subprocess.run([sys.executable, os.path.join(RAIZ, "restaurar_barra.py"), "--inicio"], capture_output=True, text=True)
print("restaurar_barra --inicio:", r.returncode, r.stdout[-300:], r.stderr[-300:], flush=True)
estado("tras RunOnce (--inicio)")

print("=== 4) --inicio con Muesca en marcha: no debe tocar nada ===", flush=True)
p = hijo(60000, "HIJO: ancho pastilla")
estado("con barra 2")
subprocess.run([sys.executable, os.path.join(RAIZ, "restaurar_barra.py"), "--inicio"], capture_output=True, text=True)
estado("tras --inicio con Muesca viva")

print("=== 5) cierre normal ===", flush=True)
p.terminate()  # TerminateProcess en Windows: el vigilante restaura
time.sleep(4)
estado("final")
