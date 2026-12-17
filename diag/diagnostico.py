"""Diagnóstico: 'Abrir Muesca.cmd' en un Windows sin Python propio (instala Python y abre Muesca)."""
import os, subprocess, sys, time
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
local = os.environ["LOCALAPPDATA"]
propio = os.path.join(local, "Programs", "Python", "Python312", "pythonw.exe")
registro = os.path.join(local, "Muesca", "registro.log")
print("Python propio antes:", os.path.exists(propio))

def esperar_muesca(tag, limite=600):
    t0 = time.time()
    while time.time() - t0 < limite:
        if os.path.exists(registro) and "Arrancando" in open(registro, encoding="utf-8", errors="replace").read():
            print(f"[{tag}] Muesca arrancó en {time.time() - t0:.0f} s", flush=True)
            return True
        time.sleep(3)
    print(f"[{tag}] Muesca NO arrancó", flush=True)
    return False

entorno = dict(os.environ, MUESCA_FORZAR_INSTALAR="1")  # como si no hubiera ningún Python
t0 = time.time()
r = subprocess.run(["cmd", "/c", os.path.join(RAIZ, "Abrir Muesca.cmd")], env=entorno, capture_output=True,
                   text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=900)
print(f"[1] .cmd terminó con {r.returncode} en {time.time() - t0:.0f} s")
print(r.stdout[-1500:], r.stderr[-1500:])
print("Python propio después:", os.path.exists(propio))
ok = esperar_muesca("1")
inst = os.path.join(RAIZ, "instalacion.log")
if not ok and os.path.exists(inst):
    print(open(inst, encoding="utf-8", errors="replace").read()[-3000:])
if os.path.exists(registro):
    print("".join(open(registro, encoding="utf-8", errors="replace").readlines()[:6]))
# Segunda vez: ya no instala nada (y como Muesca ya está abierta, no abre otra)
t0 = time.time()
r = subprocess.run(["cmd", "/c", os.path.join(RAIZ, "Abrir Muesca.cmd")], capture_output=True, text=True,
                   encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120)
print(f"[2] segunda vez: código {r.returncode} en {time.time() - t0:.1f} s, salida: {r.stdout.strip()[:200]!r}")
import winreg  # noqa: E402
try:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
        print("[3] arranque con Windows:", winreg.QueryValueEx(k, "Muesca")[0])
except OSError:
    print("[3] arranque con Windows: NO")
lnk = os.path.join(os.environ["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs", "Muesca.lnk")
print("[4] acceso menú Inicio:", os.path.exists(lnk))
