"""Diagnóstico en Windows del desenfoque propio: exclusión de capturas, coste e imagen."""
import base64, logging, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter
from PySide6.QtWidgets import QApplication, QWidget
logging.basicConfig(level=logging.INFO, format="LOG %(name)s: %(message)s", stream=sys.stdout)
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from notch.ventana import VentanaNotch

class Fondo(QWidget):
    def paintEvent(self, e):
        p = QPainter(self); gr = QLinearGradient(0, 0, self.width(), 0)
        gr.setColorAt(0, QColor("#ff0055")); gr.setColorAt(.5, QColor("#00c3ff")); gr.setColorAt(1, QColor("#ffd000"))
        p.fillRect(self.rect(), gr); p.setPen(QColor("white"))
        f = p.font(); f.setPixelSize(40); f.setBold(True); p.setFont(f)
        for y in range(0, 400, 50): p.drawText(0, y + 40, "TEXTO DETRÁS DEL NOTCH  " * 8)
fondo = Fondo(); fondo.setWindowFlags(Qt.FramelessWindowHint)
fondo.setGeometry(QGuiApplication.primaryScreen().geometry()); fondo.show()

v = VentanaNotch(); v.show()
def b64(img: QImage, tag):
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def comprobar(tag):
    s = QGuiApplication.primaryScreen(); gm = v.geometry()
    captura = s.grabWindow(0, gm.x(), gm.y(), gm.width(), gm.height()).toImage()
    esperado = fondo.grab(gm).toImage()
    cx, cy = gm.width() // 2, 12
    a = QColor(captura.pixel(cx, cy)); b = QColor(esperado.pixel(cx, cy))
    print(f"[{tag}] modo={v._modo_fondo} pixel_captura={a.name()} pixel_fondo={b.name()} "
          f"excluido={'SI' if abs(a.red()-b.red())+abs(a.green()-b.green())+abs(a.blue()-b.blue()) < 30 else 'NO'}",
          flush=True)
    # Imagen compuesta: lo de detrás + lo que pinta el notch
    comp = esperado.convertToFormat(QImage.Format_ARGB32)
    p = QPainter(comp); p.drawPixmap(0, 0, v.grab()); p.end()
    b64(comp, tag)

import psutil
proc = psutil.Process()
def cpu(tag):
    proc.cpu_percent(None)
    QTimer.singleShot(4000, lambda: print(f"[cpu {tag}] {proc.cpu_percent(None):.1f}% de un núcleo", flush=True))
QTimer.singleShot(1000, lambda: cpu("cerrado"))
QTimer.singleShot(6500, lambda: cpu("abierto"))
v._menu_abierto = True  # que el sondeo del ratón no cierre el notch durante la prueba
QTimer.singleShot(5200, lambda: comprobar("cerrado"))
QTimer.singleShot(5500, v.abrir)
QTimer.singleShot(6300, lambda: comprobar("abierto"))
QTimer.singleShot(11500, app.quit)
app.exec()
