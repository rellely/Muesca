"""Experimento: abrir el menú de iconos ocultos de Windows con su barra oculta (UI Automation)."""
import base64, ctypes, os, sys, tempfile, time
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QSystemTrayIcon
app = QApplication(sys.argv)
pm = QPixmap(32, 32); pm.fill(QColor("#ff3b30"))
icono = QSystemTrayIcon(QIcon(pm)); icono.setToolTip("Prueba Muesca"); icono.show()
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

def ventanas_visibles():
    out = []
    PROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, _):
        if u32.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(256); u32.GetClassNameW(h, b, 256)
            t = ctypes.create_unicode_buffer(256); u32.GetWindowTextW(h, t, 256)
            out.append((b.value, t.value))
        return True
    u32.EnumWindows(PROC(cb), 0)
    return out

esperar(3)
tray = u32.FindWindowW("Shell_TrayWnd", None)
els = uia.elementos(tray)
for e in els:
    print("UIA", e, flush=True)

def chevron(lista):
    for e in lista:
        t = (e.id + " " + e.nombre).lower()
        if "hidden" in t or "ocult" in t or "overflow" in t or e.id == "SystemTrayIcon":
            return e

for modo in ("visible", "oculta"):
    if modo == "oculta":
        shell.ocultar_windows(); esperar(1)
    els = uia.elementos(tray)
    c = chevron(els)
    print(f"[{modo}] chevron:", c, flush=True)
    antes = set(ventanas_visibles())
    if c:
        print(f"[{modo}] invocar:", c.invocar(), flush=True)
    esperar(2)
    nuevas = set(ventanas_visibles()) - antes
    print(f"[{modo}] ventanas nuevas:", nuevas, flush=True)
    foto(modo)
    uia.soltar_todos(els)
    u32.keybd_event(0x1B, 0, 0, 0); u32.keybd_event(0x1B, 0, 2, 0)  # Esc
    esperar(1)
shell.restaurar_windows()
icono.hide()
