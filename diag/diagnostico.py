"""Diagnóstico en Windows: ¿se aplica la región? ¿la ventana es layered? Capturas."""
import ctypes, sys, os
from ctypes import wintypes
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QGuiApplication, QPainter, QLinearGradient, QColor
from PySide6.QtCore import QTimer, Qt
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from notch.ventana import VentanaNotch

u = ctypes.windll.user32; g = ctypes.windll.gdi32
u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
u.GetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN]
g.CreateRectRgn.restype = wintypes.HRGN

class Fondo(QWidget):  # fondo de colores detrás, para ver región y desenfoque
    def paintEvent(self, e):
        p = QPainter(self); gr = QLinearGradient(0, 0, self.width(), 0)
        gr.setColorAt(0, QColor("#ff0055")); gr.setColorAt(.5, QColor("#00c3ff")); gr.setColorAt(1, QColor("#ffd000"))
        p.fillRect(self.rect(), gr)
        p.setPen(QColor("black"))
        for x in range(0, self.width(), 40): p.drawLine(x, 0, x, self.height())
fondo = Fondo(); fondo.setWindowFlags(Qt.FramelessWindowHint)
fondo.setGeometry(QGuiApplication.primaryScreen().geometry()); fondo.show()

v = VentanaNotch(); v.show()
out = os.environ.get("DIAG_OUT", ".")
def informe(tag):
    h = v._hwnd
    ex = u.GetWindowLongW(h, -20)
    rg = g.CreateRectRgn(0, 0, 0, 0); tipo = u.GetWindowRgn(h, rg)
    print(f"[{tag}] layered={bool(ex & 0x80000)} exstyle={ex:#x} region_tipo={tipo} "
          f"(0=sin región,2=simple,3=compleja) modo={v._modo_fondo} dpr={v.devicePixelRatioF()} "
          f"geo={v.geometry().getRect()}", flush=True)
    s = QGuiApplication.primaryScreen(); gm = v.geometry()
    s.grabWindow(0, gm.x() - 20, gm.y(), gm.width() + 40, gm.height() + 20).save(f"{out}/{tag}.png")
def paso1(): informe("1_tras_mostrar")
def paso2():
    v._ultima_region = None; v._actualizar_region(); app.processEvents(); informe("2_region_reaplicada")
def paso3(): v.abrir()
def paso4(): informe("4_abierto")
def fin(): app.quit()
for t, f in ((1500, paso1), (2500, paso2), (3500, paso3), (5000, paso4), (5500, fin)):
    QTimer.singleShot(t, f)
app.exec()
