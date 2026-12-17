"""Ventana de otro proceso en pantalla completa durante 5 s."""
import ctypes, sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QWidget
app = QApplication(sys.argv)
w = QWidget(); w.setStyleSheet("background: #202020"); w.showFullScreen()
def delante():
    u = ctypes.windll.user32
    u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)  # Alt: permite quitar el foco
    u.SetForegroundWindow(int(w.winId()))
QTimer.singleShot(300, delante)
QTimer.singleShot(5000, app.quit)
app.exec()
