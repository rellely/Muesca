"""
Ventana de la barra de tareas de Muesca (abajo, mismo estilo que el notch).

- Se comporta como la barra de Windows con "ocultar automáticamente", pero
  solo cuando hace falta: con una ventana normal se ve siempre; con una
  ventana maximizada se esconde hacia abajo (animada) y vuelve a salir al
  llevar el ratón al borde de abajo; en pantalla completa se esconde y no
  sale (juegos, vídeos). No reserva hueco: las ventanas maximizadas ocupan
  toda la pantalla, como con la barra de Windows oculta.
- Centro: botón Inicio + apps (ancladas primero, luego las abiertas).
  Clic: activa la app; si ya es la activa, la minimiza (o pasa a su
  siguiente ventana si tiene varias). Botón central: abre otra ventana.
  Clic derecho: lista de ventanas y cerrar.
- Después: flecha "^" (menú de Windows con los iconos ocultos de la bandeja)
  y bandeja: red y volumen abren los menús reales de Windows; batería, los
  controles del notch.
- La ventana ocupa todo el ancho (para reservar el hueco abajo), pero lo que
  se ve es una pastilla centrada del ancho justo de su contenido; fuera de
  ella los clics pasan a lo de detrás. Cambia de ancho con una animación.
"""
import ctypes
import logging
import os
import sys
import time
from ctypes import wintypes

from PySide6.QtCore import QEasingCurve, QPoint, QRect, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import (QAction, QColor, QCursor, QPainter, QPainterPath, QPainterPathStroker, QPen, QPixmap, QImage,
                           QTransform)
from PySide6.QtWidgets import QApplication, QHBoxLayout, QMenu, QWidget

import config
from notch.forma import construir_forma_general
from services import ajustes, cristal, ventana_activa, win32
from services.audio import altavoces
from taskbar import anclados, ocultos, shell, ventanas
from taskbar.botones import Bandeja, BotonApp, BotonInicio, BotonOcultos, nombre_app
from widgets import fuentes
from widgets.iconos import qcolor

log = logging.getLogger(__name__)
ALTO = 52                    # alto lógico reservado abajo
MARGEN = 5                   # separación de la barra dibujada respecto a los bordes
RADIO = 15
RELLENO = 6                  # espacio entre el borde de la pastilla y los botones
ANIM_MS = 260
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


def _version_windows() -> int:
    return sys.getwindowsversion().build if sys.platform == "win32" else 0


def abrir_administrador_tareas() -> None:
    """Administrador de tareas de Windows (como Ctrl+Mayús+Esc)."""
    try:
        os.startfile("taskmgr.exe")  # noqa: S606 - ShellExecute: pide elevar si hace falta
    except OSError:
        _tecla(0x11, 0x10, 0x1B)  # Ctrl+Mayús+Esc


def abrir_menu_redes() -> None:
    """Menú real de Windows con las redes Wi-Fi disponibles."""
    try:
        os.startfile("ms-availablenetworks:")  # noqa: S606
    except OSError:
        log.exception("No se pudo abrir el menú de redes")


def abrir_menu_sonido() -> None:
    """Menú real de sonido de Windows (salida de audio y mezclador de volumen).
    Windows 11 22H2 o posterior: Win+Ctrl+V. Antes: el menú de volumen clásico."""
    if _version_windows() >= 22621:
        _tecla(0x5B, 0x11, 0x56)
    else:
        import subprocess
        u = ctypes.WinDLL("user32")
        x, y = u.GetSystemMetrics(0) - 20, u.GetSystemMetrics(1) - 60  # abajo a la derecha
        subprocess.Popen(["sndvol.exe", "-f", str((y << 16) | x)], creationflags=0x08000000)  # sin consola


def _arrancar(anim: QVariantAnimation, inicio: float, fin: float, ms: int | None = None, curva=None) -> None:
    """(Re)empezar una animación desde donde está. Ojo: al cambiar sus valores Qt
    emite valueChanged con el valor final, lo que hacía saltar la barra al final
    sin animar; por eso se configuran con las señales bloqueadas."""
    anim.stop()
    anim.blockSignals(True)
    anim.setStartValue(float(inicio))
    anim.setEndValue(float(fin))
    if ms is not None:
        anim.setDuration(ms)
    if curva is not None:
        anim.setEasingCurve(curva)
    anim.blockSignals(False)
    anim.start()


# Procesos del menú Inicio, el buscador y los paneles del sistema (Windows 10 y 11)
PROCESOS_MENU = {"startmenuexperiencehost.exe", "searchhost.exe", "searchapp.exe", "searchui.exe",
                 "shellexperiencehost.exe"}


class VentanaBarra(QWidget):
    abrir_controles = Signal()
    abrir_ajustes = Signal()   # Configuración > Barra del notch

    def __init__(self):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                 | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.NoDropShadowWindowHint)
        super().__init__(None, flags)
        self.setWindowTitle(f"{config.NOMBRE_APP} - barra de tareas")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._hwnd = int(self.winId())
        win32.quitar_adornos_dwm(self._hwnd)
        # Que al pulsar la barra no se quede ella como ventana activa: si no, al
        # volver a pulsar una app abierta parecería que no está delante y no se minimizaría
        u = ctypes.WinDLL("user32")
        u.GetWindowLongW.restype = ctypes.c_long
        estilo = u.GetWindowLongW(wintypes.HWND(self._hwnd), -20)
        u.SetWindowLongW(wintypes.HWND(self._hwnd), -20, estilo | 0x08000000)  # WS_EX_NOACTIVATE
        self._ultima_activa = 0  # última ventana activa que no es de Muesca

        # Pastilla con el contenido; los extremos elásticos lo mantienen centrado
        # mientras la pastilla cambia de ancho
        self._pastilla = QWidget(self)
        lay = QHBoxLayout(self._pastilla)
        lay.setContentsMargins(RELLENO, 0, RELLENO, 0)
        lay.setSpacing(2)
        lay.addStretch(1)
        self.inicio = BotonInicio()
        self.inicio.pulsado.connect(lambda: _tecla(0x5B))  # tecla Windows
        self.inicio.pulsado_derecho.connect(lambda: _tecla(0x5B, 0x58))  # Windows+X, como en Windows
        lay.addWidget(self.inicio)
        self._apps_lay = QHBoxLayout()
        self._apps_lay.setSpacing(2)
        lay.addLayout(self._apps_lay)
        self._separador = QWidget()
        self._separador.setFixedSize(9, 22)
        lay.addWidget(self._separador)
        self.ocultos = BotonOcultos()
        self.ocultos.pulsado.connect(self._abrir_ocultos)
        lay.addWidget(self.ocultos)
        self.bandeja = Bandeja()
        self.bandeja.zona_pulsada.connect(self._clic_bandeja)
        self.bandeja.rueda.connect(self._rueda_volumen)
        lay.addWidget(self.bandeja)
        lay.addStretch(1)
        self._lay = lay

        self._ancho = 0.0               # ancho actual de la pastilla (animado)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._al_ancho)

        # Forma: 0 = isla (flotando), 1 = unida al borde de abajo (como el notch colgando)
        self._unida = 1.0 if config.BARRA_FORMA == "unida" else 0.0
        self._anim_forma = QVariantAnimation(self)
        self._anim_forma.setDuration(config.ANIM_FORMA_MS)
        self._anim_forma.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim_forma.valueChanged.connect(self._al_forma)
        ajustes.servicio().cambiado.connect(self._al_cambiar_ajuste)

        self._botones: dict[str, BotonApp] = {}
        self._orden: list[str] = []        # orden estable de las apps no ancladas
        self._anclados = anclados.listar()
        self._marca_anclados = 0.0
        self._aumids: dict[int, str] = {}  # AppUserModelID de cada ventana (en caché)

        # Fondo: color sólido o cristal (igual que el notch)
        self._fondo: QPixmap | None = None
        self._hilo = None
        if config.MODO_FONDO == "auto" and cristal.preparar(self._hwnd) == "desenfoque":
            self._crear_hilo()

        self._reloj_apps = QTimer(self)
        self._reloj_apps.timeout.connect(self.refrescar)
        self._reloj_apps.start(700)
        self._reloj_seg = QTimer(self)
        self._reloj_seg.timeout.connect(self._cada_segundo)
        self._reloj_seg.start(1000)

        self._registrada = False

        # Esconderse con ventanas maximizadas / en pantalla completa
        self._oculta = 0.0            # 0 = visible, 1 = escondida bajo el borde
        self._modo = ventana_activa.NORMAL
        self._asomada = False         # sacada con el ratón estando en modo maximizada
        self._anim_ocultar = QVariantAnimation(self)
        self._anim_ocultar.valueChanged.connect(self._al_ocultar)
        self._anim_ocultar.finished.connect(self._fin_ocultar)
        self._estado_ventana = ventana_activa.ServicioVentanaActiva(self._hwnd)
        self._estado_ventana.cambiado.connect(self._al_cambiar_ventana)
        self._raton = QTimer(self)    # vigila el borde de abajo mientras está escondida
        self._raton.timeout.connect(self._vigilar_raton)
        self._fuera_desde = None
        self._exes_sistema: dict[int, bool] = {}  # ventana -> ¿es del menú Inicio/buscador?

        self.colocar()
        self.refrescar()
        if self.screen() is not None:
            self.screen().geometryChanged.connect(lambda _g: self.colocar())

    # ------------------------------------------------------------ posición
    def colocar(self) -> None:
        """Ponerse abajo del todo en el monitor principal (sin reservar hueco)."""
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
        izq, der, aba = m.left, m.right, m.bottom
        arr = aba - round(ALTO * dpr)
        # De píxeles físicos a lógicos (el origen de la pantalla coincide en ambos)
        g = pantalla.geometry()
        self.setGeometry(QRect(round(g.x() + (izq - m.left) / dpr), round(g.y() + (arr - m.top) / dpr),
                               round((der - izq) / dpr), round((aba - arr) / dpr)))
        self._ajustar_pastilla(animar=False)
        self._actualizar_zona()

    # ------------------------------------------------------- ancho de la pastilla
    def _ancho_deseado(self) -> float:
        self._lay.activate()
        return float(min(self.width() - 2 * MARGEN, self._lay.sizeHint().width()))

    def _ajustar_pastilla(self, animar: bool = True) -> None:
        destino = self._ancho_deseado()
        if not animar or self._ancho <= 0:
            self._anim.stop()
            self._al_ancho(destino)
            return
        if abs(destino - (self._anim.endValue() or 0)) < 0.5 and self._anim.state() == QVariantAnimation.State.Running:
            return
        if abs(destino - self._ancho) < 0.5:
            return
        _arrancar(self._anim, self._ancho, destino)

    def _al_ancho(self, valor) -> None:
        self._ancho = float(valor)
        r = self._rect_pastilla()
        # El contenido se coloca ya con su ancho final para que no "baile" al animar
        final = max(self._ancho, float(self._anim.endValue() or 0) if self._anim.state() == QVariantAnimation.State.Running else self._ancho)
        self._pastilla.setGeometry(round(r.center().x() - final / 2), round(r.top()), round(final), round(r.height()))
        self._aplicar_region()
        self.update()

    @staticmethod
    def _suave(x: float) -> float:
        """Igual que en el notch: cada mitad de la animación arranca y frena suave."""
        x = max(0.0, min(1.0, x))
        return x * x * (3 - 2 * x)

    def _factor_isla(self) -> float:
        return self._suave(1.0 - 2.0 * self._unida)

    def _factor_orejas(self) -> float:
        return self._suave(2.0 * self._unida - 1.0)

    def _hueco_abajo(self) -> float:
        """Separación respecto al borde de abajo: MARGEN en isla, 0 al estar unida."""
        return MARGEN * self._factor_isla()

    def _rect_pastilla(self) -> QRectF:
        alto = self.height() - MARGEN - self._hueco_abajo()
        bajada = self.height() * self._oculta  # al esconderse se desliza hacia abajo
        return QRectF((self.width() - self._ancho) / 2, MARGEN + bajada, self._ancho, alto)

    # ------------------------------------------------- esconderse / asomarse
    def _al_cambiar_ventana(self, estado: str) -> None:
        self._modo = estado
        self._asomada = False
        if estado == ventana_activa.NORMAL:
            self._raton.stop()
            self._mostrar()
        else:
            self._esconder()
            # Vigilar el ratón (solo maximizada) y el menú Inicio (también en pantalla completa)
            self._raton.start(60)

    def _mostrar(self) -> None:
        if self._oculta <= 0.0 and self.isVisible() and self._anim_ocultar.state() != QVariantAnimation.State.Running:
            return
        if self._anim_ocultar.state() == QVariantAnimation.State.Running and self._anim_ocultar.endValue() == 0.0:
            return  # ya está saliendo
        self.show()
        curva = QEasingCurve(QEasingCurve.Type.OutBack)  # sube, se pasa un poco y se asienta
        curva.setOvershoot(config.BARRA_REBOTE)
        self._animar_oculta(0.0, config.BARRA_MOSTRAR_MS, curva)

    def _esconder(self) -> None:
        if (self._oculta >= 1.0 and not self.isVisible()) or QApplication.activePopupWidget() is not None:
            return
        if self._anim_ocultar.state() == QVariantAnimation.State.Running and self._anim_ocultar.endValue() == 1.0:
            return  # ya se está escondiendo
        curva = QEasingCurve(QEasingCurve.Type.InBack)  # coge impulso hacia arriba y baja
        curva.setOvershoot(config.BARRA_REBOTE)
        self._animar_oculta(1.0, config.BARRA_ESCONDER_MS, curva)

    def _animar_oculta(self, destino: float, ms: int, curva) -> None:
        # Si estaba a medias, dura en proporción a lo que le falta
        duracion = max(160, round(ms * min(1.0, abs(destino - self._oculta))))
        _arrancar(self._anim_ocultar, self._oculta, destino, duracion, curva)

    def _al_ocultar(self, valor) -> None:
        self._oculta = float(valor)
        # Además de deslizarse, se funde al bajar (y aparece fundiéndose al subir)
        self.setWindowOpacity(1.0 - 0.9 * self._suave(self._oculta))
        self._al_ancho(self._ancho)

    def _fin_ocultar(self) -> None:
        if self._oculta >= 1.0:
            self.hide()  # del todo fuera: que no reciba clics ni gaste en pintarse

    def _es_del_sistema(self, h: int) -> bool:
        """¿Es una ventana del menú Inicio, el buscador o un panel del sistema?"""
        if h not in self._exes_sistema:
            if len(self._exes_sistema) > 200:
                self._exes_sistema.clear()
            self._exes_sistema[h] = os.path.basename(ventanas.ruta_exe(ventanas.pid_de(h))).lower() in PROCESOS_MENU
        return self._exes_sistema[h]

    def _menu_del_sistema_abierto(self) -> bool:
        """¿Está delante (y a la vista) el menú Inicio, el buscador o un panel del
        sistema? Ojo: al cerrarse, Windows a veces lo deja como ventana activa
        pero camuflado; eso no cuenta como abierto."""
        h = ventanas.activa()
        return bool(h) and self._es_del_sistema(h) and not ventanas.oculta_por_dwm(h)

    def _vigilar_raton(self) -> None:
        """Escondida por una ventana maximizada: el ratón en el borde de abajo (o
        abrir el menú Inicio) saca la barra, y al alejarse un rato se vuelve a
        esconder. En pantalla completa solo la saca el menú Inicio."""
        pos = QCursor.pos()
        g = self.geometry()
        menu = self._menu_del_sistema_abierto()
        if not self._asomada:
            borde = (self._modo == ventana_activa.MAXIMIZADA and g.left() <= pos.x() <= g.right()
                     and pos.y() >= g.bottom() - 1)
            if borde or menu:
                self._asomada = True
                self._fuera_desde = None
                self._mostrar()
            return
        zona = self._rect_pastilla().toRect().translated(g.topLeft()).adjusted(-12, -16, 12, 2)
        if (zona.contains(pos) or menu or QApplication.activePopupWidget() is not None
                or ocultos.menu_abierto()):
            self._fuera_desde = None
            return
        ahora = time.monotonic()
        if self._fuera_desde is None:
            self._fuera_desde = ahora
        elif ahora - self._fuera_desde > 0.6:
            self._asomada = False
            self._esconder()

    def _forma(self) -> QPainterPath:
        """Isla: rectángulo redondeado. Unida: como el notch pero al revés (esquinas
        redondeadas arriba y orejas cóncavas que se funden con el borde de abajo).
        La transición primero cuadra las esquinas de abajo y luego saca las orejas."""
        r = self._rect_pastilla()
        alto_total = float(self.height())
        # Se construye como si el borde de la pantalla estuviera arriba y luego se refleja
        cuerpo = QRectF(r.left(), self._hueco_abajo(), r.width(), r.height())
        radio_borde = RADIO * self._factor_isla()
        oreja = config.OREJA * self._factor_orejas()
        camino = construir_forma_general(cuerpo, RADIO, oreja, radio_borde)
        # Reflejar hacia abajo y bajarla lo que toque si se está escondiendo
        return QTransform(1, 0, 0, -1, 0, alto_total + self.height() * self._oculta).map(camino)

    def _al_forma(self, valor) -> None:
        self._unida = float(valor)
        self._al_ancho(self._ancho)

    def _al_cambiar_ajuste(self, clave: str) -> None:
        """Mismos colores y fondo que el notch, y forma elegida en Configuración > Barra."""
        if clave == "barra_forma":
            _arrancar(self._anim_forma, self._unida, 1.0 if config.BARRA_FORMA == "unida" else 0.0)
        elif clave == "fondo":
            quiere_cristal = config.MODO_FONDO == "auto"
            if quiere_cristal and self._hilo is None:
                if cristal.preparar(self._hwnd) == "desenfoque":
                    self._crear_hilo()
                    self._actualizar_zona()
            elif not quiere_cristal and self._hilo is not None:
                self._hilo.detener()
                self._hilo.deleteLater()
                self._hilo = None
                cristal.quitar(self._hwnd)
                self._fondo = None
            self.update()

    def _crear_hilo(self) -> None:
        self._hilo = cristal.HiloCristal(self)
        self._hilo.set_fps(10)
        self._hilo.listo.connect(self._al_fondo)

    def _aplicar_region(self) -> None:
        dpr = self.devicePixelRatioF()
        forma = self._forma()
        borde = QPainterPathStroker()
        borde.setWidth(4)  # un poco más grande para no recortar el suavizado del borde
        poligono = forma.united(borde.createStroke(forma)).toFillPolygon(QTransform.fromScale(dpr, dpr))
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
        """Cerrar la barra."""
        self._raton.stop()
        if self._registrada:
            shell.quitar_appbar(self._hwnd)
            self._registrada = False
        if self._hilo is not None:
            self._hilo.detener()
        self.close()

    # ------------------------------------------------------------------ apps
    def _activa(self) -> int:
        """Ventana activa sin contar las de Muesca (barra, notch, menús)."""
        h = ventanas.activa()
        if h and ventanas.pid_de(h) != os.getpid() and not self._es_del_sistema(h):
            self._ultima_activa = h  # el menú Inicio y similares no cuentan: se recuerda la app de antes
        elif self._ultima_activa and not ventanas.es_visible_y_normal(self._ultima_activa):
            self._ultima_activa = 0
        return self._ultima_activa

    def refrescar(self) -> None:
        """Agrupar las ventanas abiertas por programa y actualizar los botones."""
        # Si se ancla o desancla algo en Windows, volver a leer los anclados
        try:
            marca = anclados.carpeta().stat().st_mtime
        except OSError:
            marca = 0
        if marca != self._marca_anclados:
            self._marca_anclados = marca
            self._anclados = anclados.listar()
        abiertas = ventanas.listar()
        activa = self._activa()
        grupos: dict[str, list] = {}
        claves_ancladas = [a.lnk.lower() for a in self._anclados]
        for v in abiertas:
            # Primero, ¿es de una app anclada? Entonces va en su botón
            aumid = self._aumid(v.hwnd)
            anclado = next((a for a in self._anclados if a.coincide(v, aumid)), None)
            if anclado is not None:
                clave = anclado.lnk.lower()
            elif aumid:
                clave = "aumid:" + aumid.lower()  # ventanas de la misma app aunque cambie el .exe
            else:
                clave = (v.exe or f"hwnd:{v.hwnd}").lower()
            grupos.setdefault(clave, []).append(v)
        vivas = {v.hwnd for v in abiertas}
        self._aumids = {h: a for h, a in self._aumids.items() if h in vivas}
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

    def _aumid(self, hwnd: int) -> str:
        if hwnd not in self._aumids:
            from taskbar import propiedades
            try:
                self._aumids[hwnd] = propiedades.aumid_ventana(hwnd)
            except OSError:
                self._aumids[hwnd] = ""
        return self._aumids[hwnd]

    def _reconstruir(self, claves: list[str], grupos: dict) -> None:
        viejos = self._botones
        self._botones = {}
        while self._apps_lay.count():
            self._apps_lay.takeAt(0)
        por_clave = {a.lnk.lower(): a for a in self._anclados}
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
                boton.pulsado.connect(lambda b=boton: self._tras_cerrar_menu(lambda menu: self._clic(b, menu)))
                boton.pulsado_medio.connect(lambda b=boton: self._tras_cerrar_menu(lambda _m: self._abrir_nueva(b)))
                boton.pulsado_derecho.connect(lambda b=boton: self._menu(b))
            self._apps_lay.addWidget(boton)
            self._botones[clave] = boton
        for b in viejos.values():
            b.hide()
            b.deleteLater()
        QTimer.singleShot(0, self._ajustar_pastilla)  # cuando el layout ya cuente los botones nuevos

    def _tras_cerrar_menu(self, accion) -> None:
        """Si está abierto el menú Inicio o el buscador, cerrarlo primero (la barra no
        coge el foco al pulsarla, así que no se cierra solo) y luego hacer la acción."""
        if self._menu_del_sistema_abierto():
            log.info("Clic con el menú del sistema abierto: se cierra primero")
            ventanas.cerrar_menu_sistema()
            QTimer.singleShot(150, lambda: accion(True))
        else:
            accion(False)

    def _clic(self, boton: BotonApp, habia_menu: bool = False) -> None:
        if not boton.ventanas:
            self._abrir_nueva(boton)
            return
        activa = self._activa()
        indices = [i for i, v in enumerate(boton.ventanas) if v.hwnd == activa]
        # Si estaba el menú Inicio delante, la app no estaba a la vista: traerla, no minimizarla
        delante = ventanas.activa()
        if not indices or habia_menu or (delante != activa and self._es_del_sistema(delante or 0)):
            self._activar_insistiendo(boton.ventanas[indices[0] if indices else 0].hwnd, boton.nombre)
        elif len(boton.ventanas) == 1:
            ventanas.minimizar(activa)
        else:  # varias ventanas: pasar a la siguiente
            ventanas.activar(boton.ventanas[(indices[0] + 1) % len(boton.ventanas)].hwnd)
        QTimer.singleShot(150, self.refrescar)

    def _activar_insistiendo(self, hwnd: int, nombre: str, intento: int = 0, comprobar: int = 2) -> None:
        """Traer una ventana delante. Justo al cerrarse el menú Inicio, Windows pasa un
        momento sin ventana activa y rechaza el cambio, y al terminar de cerrarse
        puede devolver el foco a lo que había antes: se reintenta y se comprueba
        un poco después que sigue delante."""
        ventanas.activar(hwnd)
        if ventanas.activa() == hwnd:
            if intento:
                log.info("Activar %s: ok al intento %d", nombre, intento + 1)
            if comprobar:
                QTimer.singleShot(250, lambda: self._sigue_delante(hwnd, nombre, comprobar - 1))
            return
        if intento < 8:
            QTimer.singleShot(70, lambda: self._activar_insistiendo(hwnd, nombre, intento + 1))
        else:
            log.warning("No se pudo traer delante %s", nombre)

    def _sigue_delante(self, hwnd: int, nombre: str, comprobar: int) -> None:
        delante = ventanas.activa()
        if delante != hwnd and (not delante or self._es_del_sistema(delante)):
            log.info("El menú del sistema se quedó el foco: se vuelve a traer %s", nombre)
            self._activar_insistiendo(hwnd, nombre, 0, comprobar)
        elif comprobar:
            QTimer.singleShot(250, lambda: self._sigue_delante(hwnd, nombre, comprobar - 1))

    def _abrir_nueva(self, boton: BotonApp) -> None:
        destino = getattr(boton, "lnk", None) or boton.ruta_icono
        if destino and os.path.exists(destino):
            os.startfile(destino)  # noqa: S606 - abrir la app como lo haría el Explorador

    def _nuevo_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setFont(fuentes.fuente(12.5))
        menu.setStyleSheet(
            "QMenu { background: rgb(24,24,26); border: 1px solid rgba(255,255,255,30); border-radius: 10px;"
            " padding: 6px; color: white; } QMenu::item { padding: 6px 18px; border-radius: 6px; }"
            "QMenu::item:selected { background: rgba(255,255,255,30); }"
            "QMenu::separator { height: 1px; background: rgba(255,255,255,30); margin: 4px 8px; }")
        return menu

    def contextMenuEvent(self, e):
        """Clic derecho en una zona vacía de la barra (los botones tienen su propio menú)."""
        if not self._rect_pastilla().contains(e.pos().toPointF()):
            return
        menu = self._nuevo_menu()
        tareas = QAction("Administrador de tareas", menu)
        tareas.triggered.connect(abrir_administrador_tareas)
        menu.addAction(tareas)
        menu.addSeparator()
        ajustes_barra = QAction("Configuración de la barra", menu)
        ajustes_barra.triggered.connect(self.abrir_ajustes)
        menu.addAction(ajustes_barra)
        punto = e.globalPos()
        menu.exec(QPoint(punto.x() - menu.sizeHint().width() // 2,
                         self.mapToGlobal(QPoint(0, round(self._rect_pastilla().top()))).y() - menu.sizeHint().height() - 6))

    def _menu(self, boton: BotonApp) -> None:
        menu = self._nuevo_menu()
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
    def _clic_bandeja(self, zona: str) -> None:
        if zona == "red":
            abrir_menu_redes()
        elif zona == "volumen":
            abrir_menu_sonido()
        else:
            self.abrir_controles.emit()

    def _abrir_ocultos(self) -> None:
        """Menú de iconos ocultos de Windows, centrado encima de la flecha."""
        dpr = self.devicePixelRatioF()
        centro = self.ocultos.mapToGlobal(QPoint(self.ocultos.width() // 2, 0))
        origen = self.screen().geometry().topLeft()
        arriba = self.mapToGlobal(QPoint(0, MARGEN))
        x = round(origen.x() + (centro.x() - origen.x()) * dpr)
        y = round(origen.y() + (arriba.y() - origen.y()) * dpr) - round(8 * dpr)
        ocultos.abrir(x, y, self.ocultos.estaba_abierto)

    def _rueda_volumen(self, paso: int) -> None:
        v = altavoces.volumen()
        if v is not None:
            altavoces.set_volumen(v + 0.02 * paso)
            self.bandeja.refrescar()

    def _cada_segundo(self) -> None:
        if self.isVisible():
            ancho = self.bandeja.width()
            self.bandeja.refrescar()
            if self.bandeja.width() != ancho:  # apareció/desapareció la batería
                QTimer.singleShot(0, self._ajustar_pastilla)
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
        p.save()
        recorte = QPainterPath()  # unida: sin rayita sobre el borde de la pantalla
        recorte.addRect(QRectF(0, 0, self.width(), self.height() - (2 if self._unida > 0.5 else 0)))
        p.setClipPath(forma.intersected(recorte))  # el contorno, por dentro
        p.setPen(QPen(QColor(*config.CONTORNO), 2))
        p.drawPath(forma)
        p.restore()
        # Rayita entre las apps y la bandeja
        s = self._separador.geometry().translated(self._pastilla.pos())
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawLine(QPoint(s.center().x(), s.top()), QPoint(s.center().x(), s.bottom()))
        p.end()
