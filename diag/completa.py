"""Ventana de otro proceso en pantalla completa durante 3 s."""
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QWidget
app = QApplication(sys.argv)
w = QWidget(); w.setStyleSheet("background: #202020"); w.showFullScreen(); w.activateWindow()
QTimer.singleShot(3200, app.quit)
app.exec()
