"""Diagnóstico fase 6: barra de tareas (ocultar/restaurar la de Windows, AppBar, vigilante, emergencia)."""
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
    r = wintypes.RECT(); u32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)  # SPI_GETWORKAREA
    print(f"[{tag}] tray_visible={bool(u32.IsWindowVisible(tray))} autoocultar={shell.estado_autoocultar()} "
          f"area=({r.left},{r.top},{r.right},{r.bottom}) estado_json={shell.archivo_estado().exists()}", flush=True)

def hijo(ms, espera_listo=True):
    p = subprocess.Popen([sys.executable, os.path.join(RAIZ, "diag", "barra_app.py"), str(ms),
                          "-platform", "windows:fontengine=freetype"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    lineas = []
    if espera_listo:
        for linea in p.stdout:
            lineas.append(linea)
            print(linea[:300].rstrip() if not linea.startswith("PNG") else linea.rstrip(), flush=True)
            if "HIJO: listo" in linea:
                break
    return p

def volcar(p):
    try:
        out, _ = p.communicate(timeout=15)
        for l in out.splitlines():
            print(l[:300] if not l.startswith("PNG") else l, flush=True)
    except subprocess.TimeoutExpired:
        print("hijo no terminó", flush=True)

estado("antes")
notepad = subprocess.Popen(["notepad.exe"])
time.sleep(2)

print("=== 1) activar y matar el proceso (TerminateProcess) ===", flush=True)
p = hijo(60000)
estado("con barra Muesca")
p.kill(); p.wait()
print("hijo matado; esperando al vigilante...", flush=True)
time.sleep(4)
estado("tras matar (vigilante)")

print("=== 2) salida normal ===", flush=True)
p = hijo(9000)
estado("con barra Muesca 2")
volcar(p)
time.sleep(1)
estado("tras salida normal")

print("=== 3) restaurar_barra.py con Muesca en marcha ===", flush=True)
p = hijo(60000)
r = subprocess.run([sys.executable, os.path.join(RAIZ, "restaurar_barra.py")], capture_output=True, text=True,
                   stdin=subprocess.DEVNULL, timeout=60)
print("restaurar_barra:", r.returncode, r.stdout[-500:], r.stderr[-500:], flush=True)
time.sleep(3)
estado("tras restaurar_barra")
p.kill(); p.wait(); volcar(p)
time.sleep(2)
estado("final")
notepad.kill()
