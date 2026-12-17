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
    if b:
        cerca = b.grab().toImage()
        ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); cerca.save(buf, "PNG")
        print("PNG barra_cerca " + base64.b64encode(bytes(ba)).decode(), flush=True)

import ctypes
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QSystemTrayIcon
from PySide6.QtCore import QPoint
pm = QPixmap(32, 32); pm.fill(QColor("#ff3b30"))
icono = QSystemTrayIcon(QIcon(pm)); icono.show()
u32 = ctypes.windll.user32

def foto(tag, cerca=False):
    img = app.primaryScreen().grabWindow(0).toImage()
    if cerca:
        img = img.copy(0, img.height() - 260, img.width(), 260)
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
    print(f"PNG {tag} " + base64.b64encode(bytes(ba)).decode(), flush=True)

def clic_flecha():
    b = g.barra.ocultos
    c = b.mapToGlobal(QPoint(b.width() // 2, b.height() // 2))
    dpr = b.devicePixelRatioF()
    u32.SetCursorPos(round(c.x() * dpr), round(c.y() * dpr))
    u32.mouse_event(2, 0, 0, 0, 0); u32.mouse_event(4, 0, 0, 0, 0)

pasos = []
def paso(ms, f):
    pasos.append((ms, f))

def clic_zona(zona):
    b = g.barra.bandeja
    r = b._zonas()[zona]
    c = b.mapToGlobal(r.center().toPoint())
    dpr = b.devicePixelRatioF()
    u32.SetCursorPos(round(c.x() * dpr), round(c.y() * dpr))
    u32.mouse_event(2, 0, 0, 0, 0); u32.mouse_event(4, 0, 0, 0, 0)

def esc():
    u32.keybd_event(0x1B, 0, 0, 0); u32.keybd_event(0x1B, 0, 2, 0)

import subprocess
bloc = subprocess.Popen(["notepad.exe"])

def clic_boton_de(exe):
    for b in g.barra._botones.values():
        if any(os.path.basename(v.exe).lower() == exe for v in b.ventanas):
            c = b.mapToGlobal(QPoint(b.width() // 2, b.height() // 2))
            dpr = b.devicePixelRatioF()
            u32.SetCursorPos(round(c.x() * dpr), round(c.y() * dpr))
            u32.mouse_event(2, 0, 0, 0, 0); u32.mouse_event(4, 0, 0, 0, 0)
            return
    print("HIJO: no hay botón de", exe, flush=True)

def estado_bloc(tag):
    hs = [v.hwnd for v in ventanas.listar() if os.path.basename(v.exe).lower() == "notepad.exe"]
    h = hs[0] if hs else 0
    print(f"HIJO: [{tag}] bloc minimizado={bool(u32.IsIconic(h))} delante={u32.GetForegroundWindow() == h}", flush=True)

def bloc_h():
    hs = [v.hwnd for v in ventanas.listar() if os.path.basename(v.exe).lower() == "notepad.exe"]
    return hs[0] if hs else 0

def estado_barra(tag):
    b = g.barra
    print(f"HIJO: [{tag}] modo={b._modo} oculta={b._oculta:.2f} visible={b.isVisible()} asomada={b._asomada}", flush=True)

def raton(x, y):
    u32.SetCursorPos(x, y)

def activar_bloc():
    ventanas.activar(bloc_h())

def espiar():
    import traceback as tb
    an = g.barra._anim_ocultar
    an.stateChanged.connect(lambda nuevo, viejo: print("HIJO: anim", int(viejo.value) if hasattr(viejo, "value") else viejo, "->", int(nuevo.value) if hasattr(nuevo, "value") else nuevo,
                                                       "valor", round(g.barra._oculta, 3), "fin", an.endValue(), "dur", an.duration(),
                                                       "|", " < ".join(f"{x.name}:{x.lineno}" for x in tb.extract_stack()[-6:-1]), flush=True))
paso(4400, espiar)
paso(4500, lambda: raton(100, 100))
paso(5000, lambda: (estado_barra("ventana normal"), foto("activa", True)))
paso(5200, lambda: (u32.ShowWindow(bloc_h(), 3), activar_bloc()))   # SW_MAXIMIZE
for k, ms in enumerate((5260, 5330, 5400, 5470, 5540, 5610)):
    paso(ms, lambda k=k: (foto(f"esc{k}", True), print(f"HIJO: esc{k} oculta={g.barra._oculta:.2f} opac={g.barra.windowOpacity():.2f}", flush=True)))
paso(6500, lambda: (estado_barra("maximizada"), foto("maximizada", True)))
paso(7000, lambda: raton(512, 767))                                  # ratón al borde de abajo
for k, ms in enumerate((7120, 7190, 7260, 7330, 7400, 7470)):
    paso(ms, lambda k=k: (foto(f"sal{k}", True), print(f"HIJO: sal{k} oculta={g.barra._oculta:.2f}", flush=True)))
paso(7600, lambda: (estado_barra("raton abajo"), foto("asomada", True)))
paso(8000, lambda: raton(512, 300))                                  # se aleja
paso(9300, lambda: estado_barra("raton lejos"))
def tecla(*vks):
    for vk in vks: u32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks): u32.keybd_event(vk, 0, 2, 0)
def quien():
    h = u32.GetForegroundWindow()
    return os.path.basename(ventanas.ruta_exe(ventanas.pid_de(h)))
paso(9350, lambda: estado_barra("antes de tecla Windows"))
paso(9400, lambda: tecla(0x5B))
paso(10400, lambda: (estado_barra("menu Inicio abierto (" + quien() + ")"), foto("inicio", True)))
paso(10500, lambda: tecla(0x1B))
paso(11800, lambda: estado_barra("menu Inicio cerrado (" + quien() + ")"))
paso(11900, lambda: (u32.ShowWindow(bloc_h(), 9), activar_bloc()))   # SW_RESTORE
paso(12600, lambda: estado_barra("restaurada"))
paso(12800, lambda: subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "completa.py")]))
paso(14600, lambda: estado_barra("pantalla completa"))
paso(14700, lambda: raton(512, 767))
paso(15400, lambda: estado_barra("completa + raton abajo"))
paso(15600, lambda: tecla(0x5B))
paso(16600, lambda: estado_barra("completa + tecla Windows (" + quien() + ")"))
paso(16700, lambda: tecla(0x1B))
paso(19500, lambda: estado_barra("tras cerrar completa"))
def otra_ventana():
    hs = [v.hwnd for v in ventanas.listar() if os.path.basename(v.exe).lower() != "notepad.exe"]
    if hs:
        ventanas.activar(hs[0])
def ver_cambio(tag):
    print(f"HIJO: [{tag}] delante={quien()} bloc_delante={u32.GetForegroundWindow() == bloc_h()} menu_abierto={g.barra._menu_del_sistema_abierto()}", flush=True)
paso(20000, otra_ventana)
paso(20600, lambda: ver_cambio("otra app delante"))
paso(20650, otra_ventana)
paso(20680, lambda: ver_cambio("otra app delante (2)"))
paso(20700, lambda: tecla(0x5B))
paso(21700, lambda: ver_cambio("menu Inicio abierto"))
paso(21800, lambda: clic_boton_de("notepad.exe"))
paso(22800, lambda: (ver_cambio("tras clic en Bloc con Inicio abierto"), foto("tras_clic", True)))
paso(23000, lambda: tecla(0x5B))
paso(24000, lambda: ver_cambio("Inicio abierto con Bloc delante"))
paso(24100, lambda: clic_boton_de("notepad.exe"))
paso(25100, lambda: ver_cambio("tras clic (debe seguir delante, no minimizar)"))
paso(25500, lambda: print("HIJO: listo", flush=True))
def clic_derecho_en(widget, punto):
    c = widget.mapToGlobal(punto)
    dpr = widget.devicePixelRatioF()
    u32.SetCursorPos(round(c.x() * dpr), round(c.y() * dpr))
    u32.mouse_event(8, 0, 0, 0, 0); u32.mouse_event(16, 0, 0, 0, 0)

def ver_menu(tag):
    m = QApplication.activePopupWidget()
    textos = [a.text() for a in m.actions() if a.text()] if m else None
    print(f"HIJO: [{tag}] menú: {textos}", flush=True)
    foto(tag, True)

def elegir(texto):
    m = QApplication.activePopupWidget()
    accion = next(a for a in m.actions() if a.text() == texto)
    r = m.actionGeometry(accion)
    c = m.mapToGlobal(r.center()); dpr = m.devicePixelRatioF()
    u32.SetCursorPos(round(c.x() * dpr), round(c.y() * dpr))
    u32.mouse_event(2, 0, 0, 0, 0); u32.mouse_event(4, 0, 0, 0, 0)

def ver_taskmgr(tag):
    h = u32.FindWindowW("TaskManagerWindow", None)
    print(f"HIJO: [{tag}] administrador de tareas abierto: {bool(h and u32.IsWindowVisible(h))}", flush=True)

if os.environ.get("DIAG_MODO") == "menu":
    from PySide6.QtWidgets import QApplication
    pasos = []
    paso(3500, informe)
    paso(4500, lambda: clic_derecho_en(g.barra._pastilla, g.barra._separador.geometry().center()))
    paso(5300, lambda: ver_menu("hueco de la barra"))
    paso(5600, lambda: elegir("Administrador de tareas"))
    paso(8000, lambda: (ver_taskmgr("tras elegirlo"), foto("taskmgr", False)))
    paso(8300, lambda: subprocess.run(["taskkill", "/f", "/im", "Taskmgr.exe"], capture_output=True))
    def boton_bloc():
        b = next(b for b in g.barra._botones.values() if any(os.path.basename(v.exe).lower() == "notepad.exe" for v in b.ventanas))
        clic_derecho_en(b, b.rect().center())
    paso(9000, boton_bloc)
    paso(9800, lambda: ver_menu("botón del Bloc"))
    paso(10000, lambda: u32.keybd_event(0x1B, 0, 0, 0) or u32.keybd_event(0x1B, 0, 2, 0))
    paso(10500, lambda: print("HIJO: listo", flush=True))
if os.environ.get("DIAG_MODO") == "inicio":
    pasos = []
    paso(3500, informe)
    paso(4500, otra_ventana)
    paso(5200, lambda: ver_cambio("otra app delante"))
    paso(5300, lambda: tecla(0x5B))
    paso(6300, lambda: ver_cambio("menu Inicio abierto"))
    paso(6400, lambda: clic_boton_de("notepad.exe"))
    paso(7600, lambda: ver_cambio("tras clic en Bloc con Inicio abierto"))
    paso(8200, lambda: ver_cambio("tras clic en Bloc con Inicio abierto (+0.6 s)"))
    paso(8500, lambda: tecla(0x5B))
    paso(9500, lambda: ver_cambio("Inicio abierto con Bloc delante"))
    paso(9600, lambda: clic_boton_de("notepad.exe"))
    paso(10800, lambda: ver_cambio("tras clic (debe seguir delante, no minimizar)"))
    paso(11000, otra_ventana)
    paso(11600, lambda: tecla(0x5B))
    paso(12600, lambda: ver_cambio("Inicio abierto otra vez"))
    paso(12700, lambda: clic_boton_de("explorer.exe") if False else clic_boton_de("notepad.exe"))
    paso(13900, lambda: ver_cambio("3a vez"))
    paso(14200, lambda: print("HIJO: listo", flush=True))
for ms, f in pasos:
    QTimer.singleShot(ms, f)

QTimer.singleShot(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 60000, app.quit)
app.exec()
print("HIJO: salida normal", flush=True)
