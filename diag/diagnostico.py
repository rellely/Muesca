"""Diagnóstico: meter un archivo en la bandeja y sacarlo arrastrando con el ratón real."""
import ctypes, faulthandler, logging, os, sys, tempfile, threading, time, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
faulthandler.enable(sys.stdout)
from PySide6.QtCore import QMimeData, QPointF, QTimer, QUrl, Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QApplication
logging.basicConfig(level=logging.INFO, format="LOG %(name)s: %(message)s", stream=sys.stdout)
sys.excepthook = lambda t, v, tb: print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from services import almacen; almacen.guardar("aviso_notificaciones_mostrado", True)
from notch.ventana import VentanaNotch
v = VentanaNotch(); v.show(); v._menu_abierto = True
tmp = tempfile.mkdtemp()
archivo = os.path.join(tmp, "informe.txt"); open(archivo, "w").write("hola")
u = ctypes.windll.user32

def meter():
    """Como si se soltara un archivo desde el Explorador."""
    datos = QMimeData(); datos.setUrls([QUrl.fromLocalFile(archivo)])
    pos = QPointF(v.width() / 2, 10)
    acciones = Qt.DropAction.CopyAction | Qt.DropAction.LinkAction
    v.dragEnterEvent(QDragEnterEvent(pos.toPoint(), acciones, datos, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
    v.dropEvent(QDropEvent(pos, acciones, datos, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
    print("[meter] fichas:", v.tarjeta.bandeja.rejilla.count(), flush=True)

destino = os.path.join(tempfile.mkdtemp(), "Destino")
os.makedirs(destino)
import subprocess
subprocess.Popen(["explorer.exe", destino])

def ventana_explorador():
    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]
    h = u.FindWindowW("CabinetWClass", None)
    if not h:
        return None
    u.SetWindowPos(h, 0, 200, 300, 700, 450, 0x0040)
    r = RECT(); u.GetWindowRect(h, ctypes.byref(r))
    return ((r.l + r.r) // 2, (r.t + r.b) // 2 + 60)

def sacar():
    ficha = v.tarjeta.bandeja.rejilla.itemAt(0).widget()
    c = ficha.mapToGlobal(ficha.rect().center())
    print(f"[sacar] ficha en {c.toTuple()} visible={ficha.isVisible()} aviso={v.tarjeta.en_aviso}", flush=True)

    destino_xy = ventana_explorador()
    print(f"[sacar] ventana del Explorador en {destino_xy}", flush=True)
    dx, dy = destino_xy or (c.x(), c.y() + 450)

    def raton():
        time.sleep(0.5)
        u.SetCursorPos(c.x(), c.y()); time.sleep(0.3)
        u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.2)          # botón abajo
        for i in range(1, 41):                                       # arrastrar hasta el Explorador
            u.SetCursorPos(c.x() + (dx - c.x()) * i // 40, c.y() + (dy - c.y()) * i // 40); time.sleep(0.04)
        time.sleep(0.8)
        u.mouse_event(0x0004, 0, 0, 0, 0)                            # soltar
        print("[sacar] ratón soltado", flush=True)
        time.sleep(3)
        print("[sacar] en la carpeta destino:", os.listdir(destino), flush=True)
    threading.Thread(target=raton, daemon=True).start()

def fin():
    print("[fin] la app sigue viva; fichas:", v.tarjeta.bandeja.rejilla.count(), flush=True)
    app.quit()

import base64
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor, QImage, QPainter

def captura(tag):
    img = QImage(v.size(), QImage.Format_ARGB32); img.fill(QColor("#3b5bdb"))
    p = QPainter(img); p.drawPixmap(0, 0, v.grab()); p.end()
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def probar():
    pag = v.tarjeta.microfono
    pag._probar_microfono(); pag._probar_salida()
    print(f"[microfono] prueba activa={pag._prueba.activa} pico_salida={pag.salida.nivel}", flush=True)

pasos = [(2500, lambda: (v.abrir(), v.tarjeta.pestanas.set_actual(2))), (3500, probar),
         (5000, lambda: captura("microfono")), (5200, lambda: v.tarjeta.pestanas.set_actual(1)),
         (6500, lambda: captura("controles")), (7000, fin)]
for t, f in pasos:
    QTimer.singleShot(t, f)
app.exec()
print("[salida] bucle terminado", flush=True)
