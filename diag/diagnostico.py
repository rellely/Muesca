"""Diagnóstico: detección de llamadas por sesiones de audio de captura."""
import logging, os, sys, tempfile, traceback
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
logging.basicConfig(level=logging.DEBUG, format="LOG %(name)s: %(message)s", stream=sys.stdout)
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from services import audio, microfono
try:
    print("[sesiones] pids capturando:", audio.procesos_capturando(), flush=True)
except Exception:
    print("EXCEPCION:", traceback.format_exc(), flush=True)
m = microfono.servicio()
m.refrescar()
print(f"[micro] en_uso={m.en_uso} apps={m.apps}", flush=True)
