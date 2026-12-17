"""Diagnóstico fase 10: arranque con Windows, accesos directos y arranque real con la orden de inicio."""
import os, subprocess, sys, tempfile, time, winreg
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import logging
logging.basicConfig(level=logging.INFO, format="LOG %(name)s: %(message)s", stream=sys.stdout)
from services import integracion as i
from taskbar import propiedades

def run_valor():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, i._RUN) as k:
            return winreg.QueryValueEx(k, "Muesca")[0]
    except OSError:
        return None

print("pythonw:", i.pythonw(), os.path.exists(i.pythonw()))
print("orden:", i.orden_inicio())
i.poner_arranque(True)
print("[1] Run:", run_valor(), "activado:", i.arranque_activado(), "apagado_en_windows:", i.apagado_en_windows())
with winreg.CreateKey(winreg.HKEY_CURRENT_USER, i._APROBADOS) as k:   # como si lo apagaras en Configuración de Windows
    winreg.SetValueEx(k, "Muesca", 0, winreg.REG_BINARY, b"\x03" + b"\x00" * 11)
print("[2] apagado en Windows -> activado:", i.arranque_activado(), "apagado_en_windows:", i.apagado_en_windows())
i.poner_arranque(True)
print("[3] encendido de nuevo -> activado:", i.arranque_activado())
i.poner_arranque(False)
print("[4] apagado -> Run:", run_valor(), "activado:", i.arranque_activado())

i.poner_al_dia(True)
time.sleep(12)
lnk = i.carpeta_menu_inicio() / "Muesca.lnk"
print("[5] poner_al_dia -> Run:", run_valor() == i.orden_inicio(), "acceso menu Inicio:", lnk.exists())
if lnk.exists():
    print("    acceso:", propiedades.datos_lnk(str(lnk)))
print("[6] escritorio:", i.acceso_escritorio(), (i.carpeta_escritorio() / "Muesca.lnk").exists())

print("=== Arranque real con la orden de inicio de sesión ===", flush=True)
t0 = time.time()
subprocess.Popen(i.orden_inicio())
registro = os.path.join(os.environ["LOCALAPPDATA"], "Muesca", "registro.log")
while time.time() - t0 < 420:
    if os.path.exists(registro) and "Arrancando" in open(registro, encoding="utf-8", errors="replace").read():
        break
    time.sleep(3)
print(f"[7] Muesca arrancó: {os.path.exists(registro)} en {time.time() - t0:.0f} s", flush=True)
time.sleep(10)
if os.path.exists(registro):
    print("".join(open(registro, encoding="utf-8", errors="replace").readlines()[:25]))
inst = os.path.join(RAIZ, "instalacion.log")
if not os.path.exists(registro) and os.path.exists(inst):
    print(open(inst, encoding="utf-8", errors="replace").read()[-2000:])
