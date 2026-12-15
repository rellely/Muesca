"""Diagnóstico: botón de captura de pantalla al portapapeles."""
import base64, logging, os, sys, tempfile, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
logging.basicConfig(level=logging.INFO, format="LOG %(name)s: %(message)s", stream=sys.stdout)
sys.excepthook = lambda t, v, tb: print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QTimer, Qt
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from services import almacen; almacen.guardar("aviso_notificaciones_mostrado", True)
from notch.ventana import VentanaNotch
v = VentanaNotch(); v.show(); v._menu_abierto = True

def png(tag, img):
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def pulsar():
    v.abrir()
    QTimer.singleShot(800, lambda: (png("cabecera", v.grab().toImage()), v.tarjeta.b_captura.click()))

def comprobar():
    img = app.clipboard().image()
    print(f"[captura] tamaño={img.width()}x{img.height()} notch_visible={v.isVisible()} "
          f"boton={v.tarjeta.b_captura.text()!r} pantalla={v.screen().geometry().getRect()}", flush=True)
    png("captura", img.scaled(640, 360, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

QTimer.singleShot(1500, pulsar)
QTimer.singleShot(3200, comprobar)
QTimer.singleShot(3800, app.quit)
app.exec()
