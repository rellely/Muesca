"""Diagnóstico: ¿la lista desplegable de recordatorios sigue visible pasados unos segundos?"""
import base64, ctypes, logging, os, sys, tempfile, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QTimer
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication
logging.basicConfig(level=logging.INFO, format="LOG %(name)s: %(message)s", stream=sys.stdout)
sys.excepthook = lambda t, v, tb: print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from notch.ventana import VentanaNotch
v = VentanaNotch(); v.show()
v._menu_abierto = True
u = ctypes.windll.user32
u.WindowFromPoint.restype = ctypes.c_void_p
u.GetAncestor.restype = ctypes.c_void_p
class PT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

def png(tag, img):
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def abrir():
    v.abrir(); v.tarjeta.pestanas.set_actual(2)

def desplegar(widget, tag):
    def f():
        widget.showPopup()
        QTimer.singleShot(4500, lambda: comprobar(widget, tag))
    return f

def comprobar(widget, tag):
    popup = QApplication.activePopupWidget()
    if popup is None:
        print(f"[{tag}] SIN popup abierto", flush=True); return
    c = popup.mapToGlobal(popup.rect().center())
    dpr = popup.devicePixelRatioF()
    h = u.WindowFromPoint(PT(round(c.x() * dpr), round(c.y() * dpr)))
    raiz = u.GetAncestor(ctypes.c_void_p(h), 2)
    print(f"[{tag}] popup visible={popup.isVisible()} encima_del_todo={raiz == int(popup.winId())} "
          f"tam={popup.size().toTuple()}", flush=True)
    img = QImage(popup.size(), QImage.Format_ARGB32); img.fill(QColor("#3b5bdb"))
    p = QPainter(img); p.drawPixmap(0, 0, popup.grab()); p.end(); png(tag, img)
    popup.hide()

r = None
def pasos():
    global r
    r = v.tarjeta.recordatorios
    QTimer.singleShot(500, desplegar(r.cuando, "cuando"))
    QTimer.singleShot(6000, desplegar(r.repetir, "repetir"))
    QTimer.singleShot(11500, tarjeta)
def tarjeta():
    img = QImage(v.size(), QImage.Format_ARGB32); img.fill(QColor("#3b5bdb"))
    p = QPainter(img); p.drawPixmap(0, 0, v.grab()); p.end(); png("tarjeta", img)
QTimer.singleShot(2500, abrir)
QTimer.singleShot(3500, pasos)
QTimer.singleShot(16000, app.quit)
app.exec()
