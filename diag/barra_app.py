"""Proceso hijo del diagnóstico: Muesca con la barra de tareas activada."""
import base64, logging, os, sys, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
logging.basicConfig(level=logging.INFO, format="HIJO %(name)s: %(message)s", stream=sys.stdout)
sys.excepthook = lambda t, v, tb: print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from services import almacen, ajustes
almacen.guardar("aviso_notificaciones_mostrado", True)
ajustes.aplicar_a_config()
from notch.ventana import VentanaNotch
from taskbar import anclados, ventanas
from taskbar.gestor import gestor
v = VentanaNotch(); v.show()
g = gestor()
g.activar(lambda: v.abrir_pestana("controles"))
g.desactivada_por_emergencia.connect(lambda: print("HIJO: desactivada por emergencia", flush=True))

def informe():
    b = g.barra
    print("HIJO: barra activa", g.activa, "geom", b.geometry().getRect() if b else None,
          "visible", b.isVisible() if b else None, flush=True)
    print("HIJO: ventanas", [(w.titulo[:30], os.path.basename(w.exe)) for w in ventanas.listar()], flush=True)
    print("HIJO: anclados", [a.nombre for a in anclados.listar()][:10], flush=True)
    if b:
        print("HIJO: botones", len(getattr(b, "_botones", {}) or {}), flush=True)
    img = app.primaryScreen().grabWindow(0).toImage()
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print("PNG barra " + base64.b64encode(bytes(ba)).decode(), flush=True)
    if b:
        cerca = b.grab().toImage()
        ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); cerca.save(buf, "PNG")
        print("PNG barra_cerca " + base64.b64encode(bytes(ba)).decode(), flush=True)
    print("HIJO: listo", flush=True)

QTimer.singleShot(4000, informe)
QTimer.singleShot(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 60000, app.quit)
app.exec()
print("HIJO: salida normal", flush=True)
