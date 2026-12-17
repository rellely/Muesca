"""Capturas para el README (en Windows, con los iconos reales)."""
import base64, os, sys, tempfile
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from datetime import datetime, timedelta
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPoint, QTimer
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from services import almacen, ajustes, tareas, recordatorios
almacen.guardar("aviso_notificaciones_mostrado", True)
ajustes.aplicar_a_config()
for t in ("Llamar al dentista", "Terminar el informe", "Comprar pan"):
    tareas.servicio().anadir(t)
recordatorios.servicio().anadir("Reunión con el equipo", datetime.now() + timedelta(hours=2), "laborables")
from notch.ventana import VentanaNotch
from notch.tarjeta import INDICE
v = VentanaNotch(); v.show(); v._menu_abierto = True

def captura(tag, alto=None):
    w, h = v.width(), alto or v.height()
    img = QImage(w, h, QImage.Format_ARGB32)
    p = QPainter(img); g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0, QColor("#5a7bd8")); g.setColorAt(1, QColor("#e9a7c2")); p.fillRect(0, 0, w, h, g)
    p.drawPixmap(QPoint(0, 0), v.grab()); p.end()
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

pasos = [(1500, lambda: captura("cerrado", 60)), (1700, v.abrir), (2800, lambda: captura("inicio")),
         (2900, lambda: v.tarjeta.pestanas.set_actual(INDICE["controles"])), (4000, lambda: captura("controles")),
         (4100, lambda: v.tarjeta.pestanas.set_actual(INDICE["microfono"])), (5200, lambda: captura("microfono")),
         (5300, lambda: v.tarjeta.pestanas.set_actual(INDICE["widgets"])), (6400, lambda: captura("widgets")),
         (6500, lambda: v.tarjeta.pestanas.set_actual(INDICE["ajustes"])), (7600, lambda: captura("ajustes")),
         (7700, lambda: v.tarjeta.ajustes.mostrar("apartados")), (8400, lambda: captura("apartados")),
         (8600, app.quit)]
for ms, f in pasos:
    QTimer.singleShot(ms, f)
app.exec()
