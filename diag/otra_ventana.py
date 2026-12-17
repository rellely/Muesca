"""Ventana de otro proceso que pasa por normal, maximizada, pantalla completa y minimizada."""
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QWidget
app = QApplication(sys.argv)
w = QWidget(); w.setWindowTitle("Otra app"); w.resize(600, 400); w.show(); w.activateWindow()
def paso(nombre, f):
    def g():
        f(); w.activateWindow(); w.raise_(); print("OTRA:", nombre, flush=True)
    return g
for ms, nombre, f in ((2000, "maximizada", w.showMaximized), (4000, "pantalla completa", w.showFullScreen),
                      (6000, "normal", w.showNormal), (8000, "minimizada", w.showMinimized)):
    QTimer.singleShot(ms, paso(nombre, f))
QTimer.singleShot(10000, app.quit)
app.exec()
