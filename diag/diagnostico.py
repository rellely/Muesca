"""Diagnóstico de la fase 5 en Windows (el servidor no tiene audio, Wi-Fi ni batería)."""
import base64, ctypes, logging, os, sys, tempfile, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QTimer
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication
logging.basicConfig(level=logging.INFO, format="LOG %(name)s: %(message)s", stream=sys.stdout)
sys.excepthook = lambda t, v, tb: print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from services import audio, brillo, energia, microfono, modo_noche, notificaciones, radios
from notch.ventana import VentanaNotch
v = VentanaNotch(); v.show(); v._menu_abierto = True

def png(tag, img):
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def captura(tag):
    img = QImage(v.size(), QImage.Format_ARGB32); img.fill(QColor("#3b5bdb"))
    p = QPainter(img); p.drawPixmap(0, 0, v.grab()); p.end(); png(tag, img)

def estado():
    print(f"[audio] altavoz={audio.altavoces.volumen()} mudo={audio.altavoces.silenciado()} "
          f"micro={audio.microfono.silenciado()}", flush=True)
    print(f"[brillo] disponible={brillo.servicio().disponible} valor={brillo.servicio().valor}", flush=True)
    print(f"[radios] {radios.servicio().estados}", flush=True)
    print(f"[energia] modo={energia.servicio().modo}", flush=True)
    print(f"[notificaciones] acceso={notificaciones.servicio().acceso}", flush=True)
    print(f"[micro] en_uso={microfono.servicio().en_uso} apps={microfono.servicio().apps}", flush=True)

def energia_prueba():
    e = energia.servicio()
    if e.modo is None:
        print("[energia] no disponible", flush=True); return
    antes = e.modo
    e.poner("rendimiento"); print(f"[energia] tras poner rendimiento -> {e.modo}", flush=True)
    e.poner(antes); print(f"[energia] restaurado -> {e.modo}", flush=True)

def noche():
    m = modo_noche.servicio(); m.activar(); print(f"[noche] activo={m.activo}", flush=True)
    m.desactivar(); print(f"[noche] tras desactivar activo={m.activo}", flush=True)

def tecla():
    # Pulsar Ctrl+Alt+M de verdad con SendInput: el atajo global debe recibirlo
    u = ctypes.windll.user32
    for vk, arriba in ((0x11, 0), (0x12, 0), (0x4D, 0), (0x4D, 2), (0x12, 2), (0x11, 2)):
        u.keybd_event(vk, 0, arriba, 0)

pasos = [(5000, estado), (5200, energia_prueba), (5500, noche), (6000, tecla),
         (7500, lambda: (v.abrir(), v.tarjeta.pestanas.set_actual(1))), (9000, lambda: captura("controles")),
         (9500, lambda: v._aviso_notificacion(notificaciones.Notificacion(1, "WhatsApp", "Ana", "¿Cenamos a las 8?"))),
         (11000, lambda: captura("notificacion")), (11500, app.quit)]
for t, f in pasos:
    QTimer.singleShot(t, f)
app.exec()
