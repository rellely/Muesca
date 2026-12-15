"""Diagnóstico de la fase 4 en Windows: portapapeles de otros procesos y bandeja."""
import base64, logging, os, subprocess, sys, tempfile, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QMimeData, QPointF, QTimer, QUrl, Qt
from PySide6.QtGui import QColor, QDropEvent, QDragEnterEvent, QImage, QPainter
from PySide6.QtWidgets import QApplication
logging.basicConfig(level=logging.INFO, format="LOG %(name)s: %(message)s", stream=sys.stdout)
sys.excepthook = lambda t, v, tb: print("EXCEPCION:", "".join(traceback.format_exception(t, v, tb)), flush=True)
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from PySide6.QtGui import QFont, QFontInfo
for peso in (QFont.Weight.Light, QFont.Weight.Normal, QFont.Weight.Medium, QFont.Weight.DemiBold):
    for display in (False, True):
        fi = QFontInfo(fuentes.fuente(14, peso, display))
        print(f"[fuente] pedido={peso.name} display={display} -> {fi.family()} / {fi.styleName()} / peso={fi.weight()}", flush=True)
from services import portapapeles, bandeja
from notch.ventana import VentanaNotch
v = VentanaNotch(); v.show(); v._menu_abierto = True
tmp = tempfile.mkdtemp()
for n in ("informe.docx", "foto.txt"):
    open(os.path.join(tmp, n), "w").write("x")

def ps(orden):
    subprocess.Popen(["powershell", "-NoProfile", "-STA", "-Command", orden])

def png(tag, img):
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def lista(tag):
    print(f"[{tag}]", [(e.tipo, e.texto[:30] or [os.path.basename(a) for a in e.archivos])
                       for e in portapapeles.servicio().lista()], flush=True)

SECRETO = ("Add-Type -AssemblyName System.Windows.Forms; $d = New-Object System.Windows.Forms.DataObject; "
           "$d.SetText('CONTRASENA-SECRETA'); "
           "$d.SetData('ExcludeClipboardContentFromMonitorProcessing', $true); "
           "[System.Windows.Forms.Clipboard]::SetDataObject($d, $true)")

def soltar():
    datos = QMimeData(); datos.setUrls([QUrl.fromLocalFile(os.path.join(tmp, "informe.docx"))])
    pos = QPointF(v.width() / 2, 10)
    entrar = QDragEnterEvent(pos.toPoint(), Qt.DropAction.CopyAction | Qt.DropAction.LinkAction, datos,
                             Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    v.dragEnterEvent(entrar)
    print(f"[soltar] aceptado={entrar.isAccepted()} pestana={v.tarjeta.pestanas.actual} abierto={v._abierto}", flush=True)
    caer = QDropEvent(pos, Qt.DropAction.CopyAction | Qt.DropAction.LinkAction, datos,
                      Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    v.dropEvent(caer)
    print("[bandeja]", [os.path.basename(r) for r in bandeja.servicio().rutas()], flush=True)

def captura(tag):
    img = QImage(v.size(), QImage.Format_ARGB32); img.fill(QColor("#3b5bdb"))
    p = QPainter(img); p.drawPixmap(0, 0, v.grab()); p.end(); png(tag, img)

pasos = [
    (2000, lambda: ps("Set-Clipboard -Value 'Texto copiado desde otro programa'")),
    (5000, lambda: ps(f"Set-Clipboard -Path '{tmp}\\informe.docx','{tmp}\\foto.txt'")),
    (8000, lambda: ps("Set-Clipboard -Value 'https://github.com'")),
    (11000, lambda: ps(SECRETO)),
    (15000, lambda: lista("tras_copiar")),
    (15500, soltar),
    (17000, lambda: captura("bandeja")),
    (17200, lambda: v.tarjeta.pestanas.set_actual(3)),
    (18500, lambda: captura("portapapeles")),
    (18700, lambda: v.tarjeta.pestanas.set_actual(1)),
    (20000, lambda: captura("widgets")),
    (20200, lambda: v.tarjeta.pestanas.set_actual(0)),
    (21500, lambda: captura("inicio")),
    (22000, app.quit),
]
for t, f in pasos:
    QTimer.singleShot(t, f)
app.exec()
