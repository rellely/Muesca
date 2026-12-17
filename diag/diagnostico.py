"""Diagnóstico: notch con ventanas maximizadas (barrita) y en pantalla completa (escondido)."""
import logging, os, subprocess, sys, tempfile, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
logging.basicConfig(level=logging.INFO, format="LOG %(name)s: %(message)s", stream=sys.stdout)
sys.excepthook = lambda t, v, tb: print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from services import almacen, ajustes
almacen.guardar("aviso_notificaciones_mostrado", True)
ajustes.aplicar_a_config()
from notch.ventana import VentanaNotch
v = VentanaNotch(); v.show()
otra = subprocess.Popen([sys.executable, os.path.join(RAIZ, "diag", "otra_ventana.py")])

def informe(tag):
    print(f"[{tag}] estado={v._ventana_activa.estado} visible={v.isVisible()} barra={v._barra:.2f}", flush=True)

for ms, tag in ((1500, "inicio"), (3500, "tras maximizar"), (5500, "tras pantalla completa"),
                (7500, "tras normal"), (9500, "tras minimizar")):
    QTimer.singleShot(ms + 800, lambda t=tag: informe(t))
QTimer.singleShot(11500, lambda: (otra.kill(), app.quit()))
app.exec()
