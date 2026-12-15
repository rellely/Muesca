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
from notch.ventana import VentanaNotch
from notch.tarjeta import PESTANA_BANDEJA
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

def sacar():
    ficha = v.tarjeta.bandeja.rejilla.itemAt(0).widget()
    c = ficha.mapToGlobal(ficha.rect().center())
    print(f"[sacar] ficha en {c.toTuple()}", flush=True)

    def raton():
        time.sleep(0.5)
        u.SetCursorPos(c.x(), c.y()); time.sleep(0.3)
        u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.2)          # botón abajo
        for i in range(1, 40):                                       # arrastrar hacia abajo, fuera del notch
            u.SetCursorPos(c.x() + i * 2, c.y() + i * 12); time.sleep(0.03)
        time.sleep(0.5)
        u.mouse_event(0x0004, 0, 0, 0, 0)                            # soltar
        print("[sacar] ratón soltado", flush=True)
    threading.Thread(target=raton, daemon=True).start()

def fin():
    print("[fin] la app sigue viva; fichas:", v.tarjeta.bandeja.rejilla.count(), flush=True)
    app.quit()

pasos = [(2500, lambda: (v.abrir(), v.tarjeta.pestanas.set_actual(PESTANA_BANDEJA))),
         (3500, meter), (5000, sacar), (11000, fin)]
for t, f in pasos:
    QTimer.singleShot(t, f)
app.exec()
print("[salida] bucle terminado", flush=True)
