"""Diagnóstico: comparar el dibujo de letras de Windows (DirectWrite) y FreeType."""
import base64, os, sys, tempfile
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QTimer
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from services import almacen; almacen.guardar("aviso_notificaciones_mostrado", True)
from services import portapapeles
portapapeles.servicio()  # empezar a vigilar el portapapeles
from notch.ventana import VentanaNotch
v = VentanaNotch(); v.show(); v._menu_abierto = True
for t in ("Hola, esto es un texto copiado de un documento", "https://github.com", "Texto repetido"):
    app.clipboard().setText(t)
    app.processEvents()
tag = sys.argv[1]

def captura():
    img = QImage(v.size(), QImage.Format_ARGB32); img.fill(QColor("#3b5bdb"))
    p = QPainter(img); p.drawPixmap(0, 0, v.grab()); p.end()
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

QTimer.singleShot(1500, lambda: (v.abrir(), v.tarjeta.pestanas.set_actual(5)))
QTimer.singleShot(3000, captura)
QTimer.singleShot(3500, app.quit)
app.exec()
