"""Diagnóstico de la fase 2 en Windows: servicio de música contra una sesión falsa."""
import base64, logging, os, subprocess, sys
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QTimer
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtWidgets import QApplication
logging.basicConfig(level=logging.DEBUG, format="LOG %(name)s: %(message)s", stream=sys.stdout)
import traceback, tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.excepthook = lambda t, v, tb: print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)

import time as _t
falsa = subprocess.Popen([sys.executable, os.path.join(RAIZ, "diag", "sesion_falsa.py"), "Cancion que suena", "play"])
_t.sleep(3)
falsa2 = subprocess.Popen([sys.executable, os.path.join(RAIZ, "diag", "sesion_falsa.py"), "Pestana en pausa", "pausa"])
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from notch.ventana import VentanaNotch
v = VentanaNotch(); v.show()
v._menu_abierto = True  # que el ratón no cierre el notch durante la prueba
ultimo = {}
def anotar(e):
    ultimo["e"] = e
v.musica.cambiado.connect(anotar)

def informe(tag):
    print(f"[{tag}] indicadores={v._estado.indicadores} pagina_inicio={v.tarjeta.inicio._pila.currentIndex()}", flush=True)
    e = ultimo.get("e")
    if e is None:
        print(f"[{tag}] sin música", flush=True); return
    print(f"[{tag}] titulo={e.titulo!r} artista={e.artista!r} app={e.app!r} play={e.reproduciendo} "
          f"pos={e.posicion_actual():.1f} dur={e.duracion:.0f} buscable={e.puede_buscar} "
          f"ant={e.puede_anterior} sig={e.puede_siguiente} caratula={len(e.caratula) if e.caratula else None}",
          flush=True)

def captura():
    img = QImage(v.size(), QImage.Format_ARGB32); img.fill(QColor("#3b5bdb"))
    p = QPainter(img); p.drawPixmap(0, 0, v.grab()); p.end()
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print("PNG tarjeta " + base64.b64encode(bytes(ba)).decode(), flush=True)

def fin():
    print("[modulos] winrt cargado en la app:", any(m.startswith("winrt") for m in sys.modules), flush=True)
    falsa.kill(); falsa2.kill(); app.quit()

pasos = [(5000, lambda: informe("inicial")), (5200, v.abrir), (6500, captura),
         (6600, v.musica.play_pausa), (8000, lambda: informe("tras_pausa")),
         (9600, lambda: v.musica.buscar(150)), (11000, lambda: informe("tras_buscar")),
         (11500, fin)]
for t, f in pasos:
    QTimer.singleShot(t, f)
app.exec()
