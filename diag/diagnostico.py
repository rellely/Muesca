"""Experimento: abrir el menú de redes y el de sonido de Windows con su barra oculta."""
import base64, ctypes, os, sys, tempfile, time
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from taskbar import shell, uia
u32 = ctypes.windll.user32

def esperar(s):
    fin = time.time() + s
    while time.time() < fin:
        app.processEvents(); time.sleep(0.03)

def foto(tag):
    img = app.primaryScreen().grabWindow(0).toImage()
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def visibles():
    out = []
    PROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, _):
        if u32.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(256); u32.GetClassNameW(h, b, 256)
            t = ctypes.create_unicode_buffer(256); u32.GetWindowTextW(h, t, 256)
            out.append((b.value, t.value))
        return True
    u32.EnumWindows(PROC(cb), 0)
    return set(out)

def tecla(*vks):
    for vk in vks: u32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks): u32.keybd_event(vk, 0, 2, 0)

def cerrar():
    tecla(0x1B); esperar(1.2)

tray = u32.FindWindowW("Shell_TrayWnd", None)
guardados = uia.elementos(tray)
red = next((e for e in guardados if e.clase == "SystemTray.AccentButton"), None)
vol = next((e for e in guardados if "Volume" in e.nombre or "Volumen" in e.nombre), None)
print("red:", red, "vol:", vol, flush=True)
shell.ocultar_windows(); esperar(1)

def probar(tag, f):
    antes = visibles()
    try:
        print(f"[{tag}] resultado:", f(), flush=True)
    except Exception as ex:
        print(f"[{tag}] error:", ex, flush=True)
    esperar(2)
    print(f"[{tag}] nuevas:", visibles() - antes, flush=True)
    foto(tag)
    cerrar()

probar("ms-availablenetworks", lambda: os.startfile("ms-availablenetworks:"))
probar("win_ctrl_k", lambda: tecla(0x5B, 0x11, 0x4B))
probar("win_ctrl_v", lambda: tecla(0x5B, 0x11, 0x56))
probar("uia_red", lambda: red.invocar() if red else None)
probar("uia_vol", lambda: vol.invocar() if vol else None)
probar("win_a", lambda: tecla(0x5B, 0x41))
uia.soltar_todos(guardados)
shell.restaurar_windows()
