"""Diagnóstico de la fase 3 en Windows."""
import base64, ctypes, logging, os, sys, tempfile, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QTimer
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtWidgets import QApplication
logging.basicConfig(level=logging.INFO, format="LOG %(name)s: %(message)s", stream=sys.stdout)
def gancho(t, v, tb):
    print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)
sys.excepthook = gancho

app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from datetime import datetime, timedelta
from services import recordatorios, temporizador, sistema, clima, tareas
from widgets import escritorio
from widgets.w_mundial import ciudades, diferencia
from notch.ventana import VentanaNotch

print("[zonas]", [(n, diferencia(z)[1]) for n, z in ciudades()], flush=True)
tareas.servicio().anadir("Tarea de prueba")
v = VentanaNotch(); v.show()

def png(tag, img):
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def captura_notch(tag):
    img = QImage(v.size(), QImage.Format_ARGB32); img.fill(QColor("#3b5bdb"))
    p = QPainter(img); p.drawPixmap(0, 0, v.grab()); p.end(); png(tag, img)

def paso_sistema():
    u = sistema.servicio().uso
    print(f"[sistema] cpu={u.cpu} gpu={u.gpu} ram={u.ram:.0f}%", flush=True)
    c = clima.servicio().clima
    print(f"[clima] {None if c is None else (c.temperatura, c.codigo, len(c.horas), len(c.dias))}", flush=True)

def paso_escritorio():
    escritorio.gestor().alternar("reloj")
    escritorio.gestor().alternar("sistema")

def paso_escritorio_ver():
    u = ctypes.windll.user32
    for clave, w in escritorio.gestor()._ventanas.items():
        h = int(w.winId())
        # ¿Hay alguna ventana visible de nivel superior por debajo de ella? (debería estar al fondo)
        GW_HWNDNEXT = 2
        debajo = u.GetWindow(ctypes.c_void_p(h), GW_HWNDNEXT)
        print(f"[escritorio] {clave} visible={w.isVisible()} pos={w.pos().toTuple()} "
              f"siguiente_en_z={debajo}", flush=True)
        img = QImage(w.size(), QImage.Format_ARGB32); img.fill(QColor("#3b5bdb"))
        p = QPainter(img); p.drawPixmap(0, 0, w.grab()); p.end(); png("esc_" + clave, img)
    print("[escritorio] guardado:", open(os.path.join(os.environ["LOCALAPPDATA"], "Muesca", "escritorio.json")).read().replace("\n", ""), flush=True)

def paso_recordatorio():
    recordatorios.servicio().anadir("Recordatorio de prueba", datetime.now() - timedelta(seconds=1), "diario")

def paso_ver_aviso():
    print(f"[aviso] en_aviso={v.tarjeta.en_aviso} abierto={v._abierto} texto={v.tarjeta.aviso.texto.texto()!r}", flush=True)
    captura_notch("aviso")
    v.tarjeta.aviso._pulsar(lambda: recordatorios.servicio().completar(recordatorios.servicio().lista()[0].id))

def paso_tras_completar():
    r = recordatorios.servicio().lista()
    print(f"[completar] quedan={len(r)} siguiente={r[0].cuando if r else None} en_aviso={v.tarjeta.en_aviso}", flush=True)
    temporizador.servicio().iniciar(2)

def paso_pastilla():
    print(f"[pastilla] textos={v._estado.textos} indicadores={v._estado.indicadores}", flush=True)

def paso_tras_temporizador():
    print(f"[temporizador] estado={temporizador.servicio().estado} en_aviso={v.tarjeta.en_aviso} "
          f"texto={v.tarjeta.aviso.texto.texto()!r}", flush=True)
    v.tarjeta.aviso._pulsar(None)
    v.tarjeta.pestanas.set_actual(1)

def paso_widgets():
    captura_notch("widgets")

v._menu_abierto = True  # el ratón del servidor no debe cerrar el notch
pasos = [(4000, paso_sistema), (4500, paso_escritorio), (7000, paso_escritorio_ver),
         (7500, paso_recordatorio), (9000, paso_ver_aviso), (10000, paso_tras_completar),
         (10500, paso_pastilla), (14000, paso_tras_temporizador), (15500, paso_widgets),
         (16000, app.quit)]
for t, f in pasos:
    QTimer.singleShot(t, f)
app.exec()
