"""
Ventana de la barra de tareas de Muesca (abajo, mismo estilo que el notch).

- Se registra como AppBar: Windows reserva su hueco y las ventanas
  maximizadas no la tapan. Si una app pasa a pantalla completa, Windows
  avisa (ABN_FULLSCREENAPP) y la barra se esconde hasta que termine.
- Centro: botón Inicio + apps (ancladas primero, luego las abiertas).
  Clic: activa la app; si ya es la activa, la minimiza (o pasa a su
  siguiente ventana si tiene varias). Botón central: abre otra ventana.
  Clic derecho: lista de ventanas y cerrar.
- Derecha: bandeja (red, volumen, batería) y reloj.
"""
import ctypes
import logging
import os
from ctypes import wintypes

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QPainter, QPainterPath, QPen, QPixmap, QImage, QTransform
from PySide6.QtWidgets import QHBoxLayout, QMenu, QWidget

import config
from services import cristal, win32
from services.audio import altavoces
from taskbar import anclados, shell, ventanas
from taskbar.botones import Bandeja, BotonApp, BotonInicio, Reloj, nombre_app
from widgets import fuentes
from widgets.iconos import qcolor

log = logging.getLogger(__name__)
ALTO = 52                    # alto lógico reservado abajo
MARGEN = 5                   # separación de la barra dibujada respecto a los bordes
RADIO = 15
WM_APPBAR = 0x8000 + 77      # WM_APP + 77: avisos del shell para nuestra AppBar
ABN_POSCHANGED, ABN_FULLSCREENAPP = 1, 2


class _MSG(ctypes.Structure):
    _fields_ = [("hwnd", ctypes.c_void_p), ("message", ctypes.c_uint),
                ("wParam", ctypes.c_size_t), ("lParam", ctypes.c_ssize_t)]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def _tecla(*vks: int) -> None:
    """Pulsar y soltar una combinación de teclas (p. ej. Windows o Windows+N)."""
    u = ctypes.WinDLL("user32")
    for vk in vks:
        u.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        u.keybd_event(vk, 0, 2, 0)


class VentanaBarra(QWidget):
    abrir_controles = Signal()

    def __init__(self):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                 | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.NoDropShadowWindowHint)
        super().__init__(None, flags)
        self.setWindowTitle(f"{config.NOMBRE_APP} - barra de tareas")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._hwnd = int(self.winId())
        win32.quitar_adornos_dwm(self._hwnd)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(MARGEN + 8, MARGEN, MARGEN + 8, MARGEN)
        lay.setSpacing(2)
        izquierda = QWidget()
        izquierda.setFixedWidth(196)  # equilibra la bandeja + reloj para centrar las apps
        lay.addWidget(izquierda)
        lay.addStretch(1)
        self.inicio = BotonInicio()
        self.inicio.pulsado.connect(lambda: _tecla(0x5B))  # tecla Windows
        lay.addWidget(self.inicio)
        self._apps_lay = QHBoxLayout()
        self._apps_lay.setSpacing(2)
        lay.addLayout(self._apps_lay)
        lay.addStretch(1)
        self.bandeja = Bandeja()
        self.bandeja.pulsado.connect(self.abrir_controles)
        self.bandeja.rueda.connect(self._rueda_volumen)
        lay.addWidget(self.bandeja)
        self.reloj = Reloj()
        self.reloj.pulsado.connect(lambda: _tecla(0x5B, 0x4E))  # Windows+N
        lay.addWidget(self.reloj)

        self._botones: dict[str, BotonApp] = {}
        self._orden: list[str] = []        # orden estable de las apps no ancladas
        self._anclados = anclados.listar()

        # Fondo: color sólido o cristal (igual que el notch)
        self._fondo: QPixmap | None = None
        self._hilo = None
        if cristal.preparar(self._hwnd) == "desenfoque":
            self._hilo = cristal.HiloCristal(self)
            self._hilo.set_fps(10)
            self._hilo.listo.connect(self._al_fondo)

        self._reloj_apps = QTimer(self)
        self._reloj_apps.timeout.connect(self.refrescar)
        self._reloj_apps.start(700)
        self._reloj_seg = QTimer(self)
        self._reloj_seg.timeout.connect(self._cada_segundo)
        self._reloj_seg.start(1000)

        shell.registrar_appbar(self._hwnd, WM_APPBAR)
        self._registrada = True
        self.colocar()
        self.refrescar()

    # ------------------------------------------------------------ posición
    def colocar(self) -> None:
        """Reservar el hueco abajo del monitor principal y ponerse en él."""
        pantalla = self.screen() or self.window().screen()
        dpr = pantalla.devicePixelRatio()
        u = ctypes.WinDLL("user32")
        u.MonitorFromWindow.restype = wintypes.HMONITOR
        u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        u.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFO)]
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(info)
        monitor = u.MonitorFromWindow(u.FindWindowW("Shell_TrayWnd", None) or self._hwnd, 1)
        u.GetMonitorInfoW(monitor, ctypes.byref(info))
        m = info.rcMonitor
        izq, arr, der, aba = shell.colocar_appbar(self._hwnd, (m.left, m.top, m.right, m.bottom),
                                                  round(ALTO * dpr))
        # De píxeles físicos a lógicos (el origen de la pantalla coincide en ambos)
        g = pantalla.geometry()
        self.setGeometry(QRect(round(g.x() + (izq - m.left) / dpr), round(g.y() + (arr - m.top) / dpr),
                               round((der - izq) / dpr), round((aba - arr) / dpr)))
        self._aplicar_region()
        self._actualizar_zona()

    def _forma(self, inflado: float = 0.0) -> QPainterPath:
        camino = QPainterPath()
        r = QRectF(self.rect()).adjusted(MARGEN - inflado, MARGEN - inflado, -MARGEN + inflado, -MARGEN + inflado)
        camino.addRoundedRect(r, RADIO + inflado, RADIO + inflado)
        return camino

    def _aplicar_region(self) -> None:
        dpr = self.devicePixelRatioF()
        poligono = self._forma(2).toFillPolygon(QTransform.fromScale(dpr, dpr))
        win32.aplicar_region(self._hwnd, [(round(p.x()), round(p.y())) for p in poligono])

    def _actualizar_zona(self) -> None:
        if self._hilo is None:
            return
        dpr = self.devicePixelRatioF()
        origen = self.screen().geometry().topLeft()
        rel = self.geometry().translated(-origen)
        self._hilo.set_zona(QRect(round(origen.x() + rel.x() * dpr), round(origen.y() + rel.y() * dpr),
                                  round(rel.width() * dpr), round(rel.height() * dpr)), dpr)
        if not self._hilo.isRunning():
            self._hilo.start()

    def _al_fondo(self, img: QImage, dpr) -> None:
        self._fondo = QPixmap.fromImage(img)
        self._fondo.setDevicePixelRatio(dpr)
        self.update()

    def nativeEvent(self, tipo, mensaje):
        if bytes(tipo) == b"windows_generic_MSG":
            msg = _MSG.from_address(int(mensaje))
            if msg.message == WM_APPBAR:
                if msg.wParam == ABN_POSCHANGED:
                    QTimer.singleShot(0, self.colocar)
                elif msg.wParam == ABN_FULLSCREENAPP:
                    self.setVisible(not msg.lParam)  # escondida mientras hay algo en pantalla completa
        return False, 0

    def quitar(self) -> None:
        """Dejar de reservar el hueco y cerrar."""
        if self._registrada:
            shell.quitar_appbar(self._hwnd)
            self._registrada = False
        if self._hilo is not None:
            self._hilo.detener()
        self.close()

    # ------------------------------------------------------------------ apps
    def refrescar(self) -> None:
        """Agrupar las ventanas abiertas por programa y actualizar los botones."""
        abiertas = ventanas.listar()
        activa = ventanas.activa()
        grupos: dict[str, list] = {}
        for v in abiertas:
            clave = (v.exe or f"hwnd:{v.hwnd}").lower()
            grupos.setdefault(clave, []).append(v)
        claves_ancladas = []
        for a in self._anclados:
            claves_ancladas.append((a.destino or a.lnk).lower())
        for clave in grupos:
            if clave not in self._orden and clave not in claves_ancladas:
                self._orden.append(clave)
        self._orden = [c for c in self._orden if c in grupos]
        deseadas = claves_ancladas + self._orden

        if deseadas != list(self._botones):
            self._reconstruir(deseadas, grupos)
        for clave, boton in self._botones.items():
            boton.ventanas = grupos.get(clave, [])
            boton.activa = any(v.hwnd == activa for v in boton.ventanas)
            boton.update()

    def _reconstruir(self, claves: list[str], grupos: dict) -> None:
        viejos = self._botones
        self._botones = {}
        while self._apps_lay.count():
            self._apps_lay.takeAt(0)
        por_clave = {(a.destino or a.lnk).lower(): a for a in self._anclados}
        for clave in claves:
            boton = viejos.pop(clave, None)
            if boton is None:
                anclado = por_clave.get(clave)
                if anclado is not None:
                    boton = BotonApp(clave, anclado.nombre, anclado.destino or anclado.lnk)
                    boton.lnk = anclado.lnk
                else:
                    v = grupos[clave][0]
                    boton = BotonApp(clave, nombre_app(v.exe, v.titulo), v.exe)
                    boton.lnk = None
                boton.pulsado.connect(lambda b=boton: self._clic(b))
                boton.pulsado_medio.connect(lambda b=boton: self._abrir_nueva(b))
                boton.pulsado_derecho.connect(lambda b=boton: self._menu(b))
            self._apps_lay.addWidget(boton)
            self._botones[clave] = boton
        for b in viejos.values():
            b.hide()
            b.deleteLater()

    def _clic(self, boton: BotonApp) -> None:
        if not boton.ventanas:
            self._abrir_nueva(boton)
            return
        activa = ventanas.activa()
        indices = [i for i, v in enumerate(boton.ventanas) if v.hwnd == activa]
        if not indices:
            ventanas.activar(boton.ventanas[0].hwnd)
        elif len(boton.ventanas) == 1:
            ventanas.minimizar(activa)
        else:  # varias ventanas: pasar a la siguiente
            ventanas.activar(boton.ventanas[(indices[0] + 1) % len(boton.ventanas)].hwnd)
        QTimer.singleShot(150, self.refrescar)

    def _abrir_nueva(self, boton: BotonApp) -> None:
        destino = getattr(boton, "lnk", None) or boton.ruta_icono
        if destino and os.path.exists(destino):
            os.startfile(destino)  # noqa: S606 - abrir la app como lo haría el Explorador

    def _menu(self, boton: BotonApp) -> None:
        menu = QMenu(self)
        menu.setFont(fuentes.fuente(12.5))
        menu.setStyleSheet(
            "QMenu { background: rgb(24,24,26); border: 1px solid rgba(255,255,255,30); border-radius: 10px;"
            " padding: 6px; color: white; } QMenu::item { padding: 6px 18px; border-radius: 6px; }"
            "QMenu::item:selected { background: rgba(255,255,255,30); }"
            "QMenu::separator { height: 1px; background: rgba(255,255,255,30); margin: 4px 8px; }")
        for v in boton.ventanas:
            accion = QAction(v.titulo[:60], menu)
            accion.triggered.connect(lambda _=False, h=v.hwnd: ventanas.activar(h))
            menu.addAction(accion)
        if boton.ventanas:
            menu.addSeparator()
        nueva = QAction(f"Abrir {boton.nombre}", menu)
        nueva.triggered.connect(lambda: self._abrir_nueva(boton))
        menu.addAction(nueva)
        if boton.ventanas:
            cerrar = QAction("Cerrar ventana" if len(boton.ventanas) == 1 else "Cerrar todas las ventanas", menu)
            cerrar.triggered.connect(lambda: [ventanas.cerrar(v.hwnd) for v in boton.ventanas])
            menu.addAction(cerrar)
        menu.exec(boton.mapToGlobal(QPoint(0, -menu.sizeHint().height() - 6)))

    # ---------------------------------------------------------------- bandeja
    def _rueda_volumen(self, paso: int) -> None:
        v = altavoces.volumen()
        if v is not None:
            altavoces.set_volumen(v + 0.02 * paso)
            self.bandeja.refrescar()

    def _cada_segundo(self) -> None:
        self.reloj.update()
        if self.isVisible():
            self.bandeja.refrescar()
        shell.comprobar_oculta()  # por si Explorer ha vuelto a mostrar su barra

    # ---------------------------------------------------------------- pintura
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        forma = self._forma()
        if self._fondo is not None:
            p.save()
            p.setClipPath(forma)
            p.drawPixmap(QRectF(self.rect()), self._fondo, QRectF(self._fondo.rect()))
            p.restore()
            p.fillPath(forma, qcolor(config.CRISTAL_CAPA))
        else:
            p.fillPath(forma, qcolor(config.FONDO_SOLIDO))
        p.setPen(QPen(QColor(*config.CONTORNO), 1))
        p.drawPath(self._forma(-0.5))
        p.end()
