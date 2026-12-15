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

import time, ctypes
from ctypes import wintypes
from services import cristal
def medir():
    s = QGuiApplication.primaryScreen()
    for nombre, (w, h) in (("pastilla", (240, 34)), ("tarjeta", (540, 170))):
        t0 = time.perf_counter()
        for _ in range(20): pix = s.grabWindow(0, 100, 0, w, h)
        t1 = time.perf_counter()
        img = pix.toImage()
        for _ in range(20): cristal._desenfocar(img)
        t2 = time.perf_counter()
        # Captura GDI directa
        u = ctypes.windll.user32; g = ctypes.windll.gdi32
        g.CreateCompatibleDC.restype = wintypes.HDC; u.GetDC.restype = wintypes.HDC
        g.CreateCompatibleBitmap.restype = wintypes.HBITMAP
        g.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
        g.CreateCompatibleDC.argtypes = [wintypes.HDC]; g.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        g.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
        u.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]; g.DeleteDC.argtypes = [wintypes.HDC]; g.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        sdc = u.GetDC(None); mdc = g.CreateCompatibleDC(sdc); bmp = g.CreateCompatibleBitmap(sdc, w, h); g.SelectObject(mdc, bmp)
        t3 = time.perf_counter()
        for _ in range(20): g.BitBlt(mdc, 0, 0, w, h, sdc, 100, 0, 0x00CC0020)
        t4 = time.perf_counter()
        for _ in range(20): g.BitBlt(mdc, 0, 0, w, h, sdc, 100, 0, 0x00CC0020 | 0x40000000)
        t5 = time.perf_counter()
        print(f"[medida {nombre}] grabWindow={(t1-t0)*50:.1f}ms desenfoque={(t2-t1)*50:.1f}ms "
              f"BitBlt={(t4-t3)*50:.1f}ms BitBlt+CAPTUREBLT={(t5-t4)*50:.1f}ms", flush=True)
        g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(None, sdc)
QTimer.singleShot(1500, medir)
v._menu_abierto = True  # que el sondeo del ratón no cierre el notch durante la prueba
QTimer.singleShot(2500, lambda: comprobar("cerrado"))
QTimer.singleShot(3000, v.abrir)
QTimer.singleShot(5500, lambda: comprobar("abierto"))
QTimer.singleShot(8000, app.quit)
app.exec()
