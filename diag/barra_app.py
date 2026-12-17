"""Proceso hijo del diagnóstico: Muesca con la barra de tareas activada."""
import base64, logging, os, sys, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
logging.basicConfig(level=logging.INFO, format="HIJO %(name)s: %(message)s", stream=sys.stdout)
sys.excepthook = lambda t, v, tb: print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from services import almacen, ajustes
almacen.guardar("aviso_notificaciones_mostrado", True)
ajustes.aplicar_a_config()
from notch.ventana import VentanaNotch
from taskbar import anclados, ventanas
from taskbar.gestor import gestor
v = VentanaNotch(); v.show()
g = gestor()
g.activar(lambda: v.abrir_pestana("controles"))
g.desactivada_por_emergencia.connect(lambda: print("HIJO: desactivada por emergencia", flush=True))

def informe():
    b = g.barra
    print("HIJO: barra activa", g.activa, "geom", b.geometry().getRect() if b else None,
          "visible", b.isVisible() if b else None, flush=True)
    print("HIJO: ventanas", [(w.titulo[:30], os.path.basename(w.exe)) for w in ventanas.listar()], flush=True)
    print("HIJO: anclados", [a.nombre for a in anclados.listar()][:10], flush=True)
    if b:
        print("HIJO: botones", len(getattr(b, "_botones", {}) or {}), flush=True)
    if b:
        cerca = b.grab().toImage()
        ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); cerca.save(buf, "PNG")
        print("PNG barra_cerca " + base64.b64encode(bytes(ba)).decode(), flush=True)

import ctypes
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QSystemTrayIcon
from PySide6.QtCore import QPoint
pm = QPixmap(32, 32); pm.fill(QColor("#ff3b30"))
icono = QSystemTrayIcon(QIcon(pm)); icono.show()
u32 = ctypes.windll.user32

def foto(tag, cerca=False):
    img = app.primaryScreen().grabWindow(0).toImage()
    if cerca:
        img = img.copy(0, img.height() - 260, img.width(), 260)
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def clic_flecha():
    b = g.barra.ocultos
    c = b.mapToGlobal(QPoint(b.width() // 2, b.height() // 2))
    dpr = b.devicePixelRatioF()
    u32.SetCursorPos(round(c.x() * dpr), round(c.y() * dpr))
    u32.mouse_event(2, 0, 0, 0, 0); u32.mouse_event(4, 0, 0, 0, 0)

pasos = []
def paso(ms, f):
    pasos.append((ms, f))

def clic_zona(zona):
    b = g.barra.bandeja
    r = b._zonas()[zona]
    c = b.mapToGlobal(r.center().toPoint())
    dpr = b.devicePixelRatioF()
    u32.SetCursorPos(round(c.x() * dpr), round(c.y() * dpr))
    u32.mouse_event(2, 0, 0, 0, 0); u32.mouse_event(4, 0, 0, 0, 0)

def esc():
    u32.keybd_event(0x1B, 0, 0, 0); u32.keybd_event(0x1B, 0, 2, 0)

import subprocess
subprocess.Popen(["explorer.exe", "C:\\Windows"])
subprocess.Popen([r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "--no-first-run", "--no-default-browser-check", "https://example.com"])
def botones():
    from taskbar import anclados as an
    print("HIJO: anclados", [(a.nombre, a.destino, a.aumid, a.exe_real) for a in an.listar()], flush=True)
    for clave, b in g.barra._botones.items():
        print("HIJO: boton", clave, "ventanas", [(v.titulo[:25], os.path.basename(v.exe), g.barra._aumid(v.hwnd)) for v in b.ventanas], flush=True)
    foto("botones", True)
paso(16000, botones)
paso(16500, lambda: print("HIJO: listo", flush=True))
for ms, f in pasos:
    QTimer.singleShot(ms, f)

QTimer.singleShot(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 60000, app.quit)
app.exec()
print("HIJO: salida normal", flush=True)
