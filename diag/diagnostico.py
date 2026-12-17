"""Diagnóstico: menú de configuración (iconos y cambio de fondo en vivo)."""
import base64, logging, os, sys, tempfile, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
logging.basicConfig(level=logging.INFO, format="LOG %(name)s: %(message)s", stream=sys.stdout)
sys.excepthook = lambda t, v, tb: print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QTimer
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from services import almacen, ajustes
almacen.guardar("aviso_notificaciones_mostrado", True)
ajustes.aplicar_a_config()
from notch.ventana import VentanaNotch
v = VentanaNotch(); v.show(); v._menu_abierto = True

def captura(tag):
    img = QImage(v.size(), QImage.Format_ARGB32); img.fill(QColor("#3b5bdb"))
    p = QPainter(img); p.drawPixmap(0, 0, v.grab()); p.end()
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def poner(c):
    ajustes.servicio().poner("fondo", c)
    print(f"[fondo] {c} -> modo={v._modo_fondo} hilo={v._hilo_cristal is not None}", flush=True)

def apartados():
    v.tarjeta.ajustes.mostrar("apartados")
    ajustes.servicio().mostrar_apartado("widgets", False)

pasos = [(1500, lambda: (v.abrir(), v.tarjeta.pestanas.set_actual(8))), (1800, apartados),
         (3200, lambda: captura("apartados")), (3500, app.quit)]
for t, f in pasos:
    QTimer.singleShot(t, f)
app.exec()
