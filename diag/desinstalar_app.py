"""Hijo del diagnóstico: Muesca (copia) con barra, arranque y accesos; luego pulsa Desinstalar."""
import logging, os, sys
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
logging.basicConfig(level=logging.INFO, format="HIJO %(name)s: %(message)s", stream=sys.stdout)
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from widgets import fuentes; fuentes.inicializar()
from services import almacen, ajustes, integracion
almacen.guardar("aviso_notificaciones_mostrado", True)
ajustes.aplicar_a_config()
from notch.ventana import VentanaNotch
from notch.pagina_ajustes import SeccionSistema
from taskbar.gestor import gestor
v = VentanaNotch(); v.show()
gestor().activar()
integracion.poner_al_dia(True)
def preparar():
    integracion.acceso_escritorio()
    print("HIJO: carpeta borrable:", integracion.carpeta_borrable(), flush=True)
def desinstalar():
    s = v.tarjeta.findChild(SeccionSistema)
    s._pedir_confirmacion()
    print("HIJO: aviso:", s._aviso_desinstalar.text(), flush=True)
    s._desinstalar_ya()
QTimer.singleShot(6000, preparar)
QTimer.singleShot(12000, lambda: print("HIJO: listo para desinstalar", flush=True))
QTimer.singleShot(12500, desinstalar)
app.exec()
print("HIJO: Muesca cerrada", flush=True)
