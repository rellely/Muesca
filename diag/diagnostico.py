"""Diagnóstico: ¿qué tipo de ventana respeta la región con Acrylic? Capturas en base64."""
import base64, ctypes, os, sys
from ctypes import wintypes
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QLinearGradient, QPainter
from PySide6.QtWidgets import QApplication, QWidget
app = QApplication(sys.argv)
from services import cristal, win32

u = ctypes.windll.user32; g = ctypes.windll.gdi32; dwm = ctypes.windll.dwmapi
u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
g.CreateRoundRectRgn.restype = wintypes.HRGN
u.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
class MARGINS(ctypes.Structure):
    _fields_ = [("l", ctypes.c_int), ("r", ctypes.c_int), ("t", ctypes.c_int), ("b", ctypes.c_int)]

class Fondo(QWidget):
    def paintEvent(self, e):
        p = QPainter(self); gr = QLinearGradient(0, 0, self.width(), 0)
        gr.setColorAt(0, QColor("#ff0055")); gr.setColorAt(.5, QColor("#00c3ff")); gr.setColorAt(1, QColor("#ffd000"))
        p.fillRect(self.rect(), gr); p.setPen(QColor("black"))
        for x in range(0, self.width(), 24): p.drawLine(x, 0, x, self.height())
fondo = Fondo(); fondo.setWindowFlags(Qt.FramelessWindowHint)
fondo.setGeometry(QGuiApplication.primaryScreen().geometry()); fondo.show()

class Prueba(QWidget):
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode_Source); p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setBrush(QColor(0, 0, 0, 90)); p.setPen(Qt.NoPen)
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 40, 40)
        p.setPen(QColor("white")); p.drawText(self.rect(), Qt.AlignCenter, self.windowTitle())

ventanas = []
def crear(nombre, x, frameless, extender):
    flags = Qt.Tool | Qt.WindowStaysOnTopHint
    flags |= Qt.FramelessWindowHint if frameless else Qt.CustomizeWindowHint
    w = Prueba(None, flags); w.setWindowTitle(nombre)
    w.setAttribute(Qt.WA_TranslucentBackground)
    w.setGeometry(x, 100, 300, 160)
    h = int(w.winId())
    if not frameless:  # quitar marco nativo a mano
        st = u.GetWindowLongW(h, -16) & ~(0x00C00000 | 0x00040000 | 0x00800000 | 0x00400000)
        u.SetWindowLongW(h, -16, st)
        u.SetWindowPos(h, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
    if extender:
        m = MARGINS(-1, -1, -1, -1); dwm.DwmExtendFrameIntoClientArea(wintypes.HWND(h), ctypes.byref(m))
    modo = cristal.aplicar_cristal(h)
    w.show()
    fg = w.frameGeometry(); gg = w.geometry()
    ox, oy = gg.x() - fg.x(), gg.y() - fg.y()
    u.SetWindowRgn(h, g.CreateRoundRectRgn(ox, oy, ox + 301, oy + 161, 80, 80), True)
    ex = u.GetWindowLongW(h, -20)
    print(f"[{nombre}] modo={modo} layered={bool(ex & 0x80000)} offset=({ox},{oy})", flush=True)
    ventanas.append(w)

crear("A_layered", 40, True, False)
crear("B_nolayered", 380, False, False)
crear("C_nolayered_ext", 720, False, True)

def capturar():
    img = QGuiApplication.primaryScreen().grabWindow(0, 20, 80, 1040, 200).toImage()
    img = img.scaled(img.width() // 2, img.height() // 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print("PNGB64:" + base64.b64encode(bytes(ba)).decode(), flush=True)
    app.quit()
QTimer.singleShot(3000, capturar)
app.exec()
