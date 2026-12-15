"""Diagnóstico: iconos centrados (capturas de varias pestañas en Windows)."""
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
portapapeles.servicio()
from notch.ventana import VentanaNotch
v = VentanaNotch(); v.show(); v._menu_abierto = True
for t in ("Hola, esto es un texto copiado", "https://github.com"):
    app.clipboard().setText(t)
    app.processEvents()

def captura(tag):
    img = QImage(v.size(), QImage.Format_ARGB32); img.fill(QColor("#1c1c1e"))
    p = QPainter(img); p.drawPixmap(0, 0, v.grab()); p.end()
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

pasos = []
t = 1500
pasos.append((t, v.abrir))
for i, nombre in ((1, "controles"), (2, "microfono"), (3, "widgets"), (5, "portapapeles")):
    t += 300; pasos.append((t, lambda i=i: v.tarjeta.pestanas.set_actual(i)))
    t += 1200; pasos.append((t, lambda n=nombre: captura(n)))
pasos.append((t + 300, app.quit))
for ms, f in pasos:
    QTimer.singleShot(ms, f)
app.exec()
