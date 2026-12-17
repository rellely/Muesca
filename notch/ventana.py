"""
Ventana del notch.

Diseño técnico:
- La ventana tiene SIEMPRE el tamaño máximo (tarjeta abierta + margen para el
  rebote) y está pegada arriba y centrada en el monitor principal.
- La forma visible se anima con la propiedad `progreso` (0 = pastilla,
  1 = tarjeta; con OutBack pasa un poco de 1 y vuelve: el rebote).
- En Windows, cada fotograma se recorta la ventana a la forma con
  SetWindowRgn: fuera de ella los clics pasan a lo de debajo.
- El cristal es una captura desenfocada de lo que hay detrás (services/cristal.py).
- Abrir/cerrar se decide sondeando la posición del ratón (más fiable que
  enter/leave con una ventana que cambia de forma).
"""
import logging
from datetime import datetime

from PySide6.QtCore import (Property, QEasingCurve, QPointF, QPropertyAnimation, QRect,
                            QRectF, Qt, QThread, QTimer, QVariantAnimation)
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtGui import (QAction, QColor, QCursor, QGuiApplication, QImage, QPainter, QPainterPath, QPen,
                           QPixmap, QRegion, QTransform)

from PySide6.QtWidgets import (QApplication, QComboBox, QDateTimeEdit, QGraphicsOpacityEffect,
                               QLineEdit, QMenu, QWidget)

import config
from notch.forma import construir_contorno, construir_forma_general
from notch import pastilla as pastilla_mod
from notch.pastilla import EstadoPastilla, ancho_necesario, pintar_pastilla
from notch.tarjeta import PESTANA_BANDEJA, TarjetaContenido
from services import (ajustes, bandeja, captura, concentracion, cristal, microfono, modo_noche,
                      notificaciones, portapapeles, recordatorios, sonido, temporizador, ventana_activa,
                      win32)
from services.recordatorios import REPETICIONES
from services.temporizador import formato as formato_tiempo
from services.bateria import leer_bateria
from services.musica import ServicioMusica
from widgets import fuentes
from widgets.iconos import qcolor

log = logging.getLogger(__name__)

# Holgura para que el rebote (progreso > 1) no se salga de la ventana
_HOLGURA = 1.10


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _limitar(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


class VentanaNotch(QWidget):
    def __init__(self, demo: bool = False):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                 | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.NoDropShadowWindowHint)
        super().__init__(None, flags)
        self.setWindowTitle(config.NOMBRE_APP)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._progreso = 0.0
        self._isla = 1.0 if config.FORMA == "isla" else 0.0   # 0 = notch, 1 = isla dinámica
        self._barra = 0.0      # 0 = pastilla normal, 1 = barrita (ventana maximizada)
        self._en_maximizada = False      # hay una ventana maximizada en el monitor del notch
        self._pastilla_revelada = False  # 1.er clic en la barrita: se ve la pastilla
        self._abierto = False          # estado objetivo (hacia dónde anima)
        self._menu_abierto = False
        self._esperando_raton = False  # abierto desde fuera: no cerrar hasta que pase el ratón
        self._ultima_region = None
        self._estado = EstadoPastilla()
        self._clave_caratula = None
        self._ancho_pastilla = ancho_necesario(self._estado)

        ancho = round(config.TARJETA_ANCHO * _HOLGURA + 2 * config.OREJA + 8)
        alto = round(config.TARJETA_ALTO_MAX * _HOLGURA + 8 + config.ISLA_MARGEN)
        self.setFixedSize(ancho, alto)

        # Contenido de la tarjeta (aparece con fundido al final de la apertura)
        self.tarjeta = TarjetaContenido(self)
        self._alto_tarjeta = float(self.tarjeta.alto_deseado())
        self.tarjeta.setGeometry(self._rect_tarjeta_final())
        self._opacidad_tarjeta = QGraphicsOpacityEffect(self.tarjeta)
        self._opacidad_tarjeta.setOpacity(0.0)
        self.tarjeta.setGraphicsEffect(self._opacidad_tarjeta)
        self.tarjeta.hide()

        # Animaciones
        self._anim_forma = QPropertyAnimation(self, b"isla", self)
        self._anim_forma.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim_barra = QPropertyAnimation(self, b"barra", self)
        self._anim_barra.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim_barra.setDuration(config.ANIM_BARRA_MS)
        self._anim = QPropertyAnimation(self, b"progreso", self)
        self._anim.finished.connect(lambda: self._ajustar_fps_cristal())
        self._anim_ancho = QVariantAnimation(self)
        self._anim_ancho.setDuration(config.ANIM_ANCHO_MS)
        self._anim_ancho.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim_ancho.valueChanged.connect(self._al_cambiar_ancho)

        # Retardos de apertura y cierre
        self._t_abrir = self._temporizador(config.RETARDO_ABRIR_MS, self.abrir, unico=True)
        self._t_cerrar = self._temporizador(config.RETARDO_CERRAR_MS, self.cerrar, unico=True)
        self._t_volver_barra = self._temporizador(config.BARRA_VOLVER_MS, self._volver_a_barra, unico=True)

        # Temporizadores periódicos
        self._temporizador(config.SONDEO_RATON_MS, self._sondear_raton).start()
        self._temporizador(1000, self._actualizar_hora).start()
        self._temporizador(config.INTERVALO_BATERIA_MS, self._actualizar_bateria).start()
        self._temporizador(config.INTERVALO_ENCIMA_MS,
                           self._reafirmar_encima).start()
        if demo:
            self._paso_demo = 0
            self._temporizador(2500, self._demo).start()

        # Crear el HWND ya (antes de mostrar) para aplicar cristal y región sin parpadeos
        self._hwnd = int(self.winId())
        win32.quitar_adornos_dwm(self._hwnd)
        self._modo_fondo = cristal.preparar(self._hwnd)
        log.info("Modo de fondo: %s", self._modo_fondo)
        self._fondo: QPixmap | None = None       # captura desenfocada
        self._fondo_rect = QRectF()              # dónde va, en coordenadas de la ventana
        self._hilo_cristal = None
        if self.es_cristal:
            self._crear_hilo_cristal()
        ajustes.servicio().cambiado.connect(self._al_cambiar_ajuste)

        # Ventana maximizada -> barrita; pantalla completa -> escondido
        self._ventana_activa = ventana_activa.ServicioVentanaActiva(self._hwnd)
        self._ventana_activa.cambiado.connect(self._al_cambiar_ventana_activa)

        # Reaccionar a cambios de monitor principal, resolución o DPI
        app = QGuiApplication.instance()
        app.primaryScreenChanged.connect(self._conectar_pantalla)
        self._pantalla = None
        self._conectar_pantalla()

        # Altura de la tarjeta según la pestaña (animada)
        self._anim_alto = QVariantAnimation(self)
        self._anim_alto.setDuration(config.ANIM_ALTO_MS)
        self._anim_alto.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim_alto.valueChanged.connect(self._al_cambiar_alto)
        self.tarjeta.alto_cambiado.connect(self._animar_alto)

        # Avisos (recordatorios, temporizador) en cola
        self._avisos: list[tuple] = []
        self.tarjeta.aviso_terminado.connect(self._siguiente_aviso)
        recordatorios.servicio().vencido.connect(self._aviso_recordatorio)
        temporizador.servicio().terminado.connect(self._aviso_temporizador)
        temporizador.servicio().cambiado.connect(self._al_cambiar_temporizador)

        # Captura de pantalla (botón en Inicio)
        self.tarjeta.captura_pedida.connect(self._hacer_captura)

        # Portapapeles y bandeja (fase 4)
        portapapeles.servicio()  # empezar a vigilar el portapapeles desde el arranque
        self.setAcceptDrops(True)
        self._arrastre_entrante = False   # archivos encima del notch
        self._arrastre_saliente = False   # sacando un archivo de la bandeja
        self.tarjeta.bandeja.arrastre.connect(self._al_arrastrar_fuera)

        # Controles, micrófono y notificaciones (fase 5)
        self._numero_aviso = 0
        self._mic_silenciado = None
        microfono.servicio().cambiado.connect(self._al_cambiar_microfono)
        concentracion.servicio().cambiado.connect(self._actualizar_indicadores_fase5)
        notificaciones.servicio().nueva.connect(self._aviso_notificacion)
        notificaciones.servicio().estado.connect(self._al_estado_notificaciones)
        QGuiApplication.instance().aboutToQuit.connect(modo_noche.servicio().desactivar)
        self._al_cambiar_microfono()

        # Música (fase 2)
        self.musica = ServicioMusica(self)
        self.musica.cambiado.connect(self._al_cambiar_musica)
        sec = self.tarjeta.musica
        sec.anterior.connect(self.musica.anterior)
        sec.play_pausa.connect(self.musica.play_pausa)
        sec.siguiente.connect(self.musica.siguiente)
        sec.buscar.connect(self.musica.buscar)
        QGuiApplication.instance().aboutToQuit.connect(self.musica.detener)

        self._actualizar_bateria()
        self._actualizar_hora(forzar=True)
        self._actualizar_zona_cristal()

    # ------------------------------------------------------------------ util
    def _temporizador(self, ms: int, fn, unico: bool = False) -> QTimer:
        t = QTimer(self)
        t.setInterval(ms)
        t.setSingleShot(unico)
        t.timeout.connect(fn)
        return t

    @property
    def es_cristal(self) -> bool:
        return self._modo_fondo == "desenfoque"

    # -------------------------------------------------------------- geometría
    # ------------------------------------------------------- forma: notch ↔ isla
    # self._isla va de 0 (notch colgando) a 1 (isla dinámica) y se anima al cambiar.
    # Primera mitad: las orejas se recogen. Segunda: la pieza se despega, baja y
    # redondea sus esquinas de arriba. Así nunca hay un salto de forma.
    @staticmethod
    def _suave(x: float) -> float:
        x = _limitar(x)
        return x * x * (3 - 2 * x)

    def _factor_orejas(self) -> float:
        return self._suave(1 - 2 * self._isla)

    def _factor_isla(self) -> float:
        return self._suave(2 * self._isla - 1)

    def _es_isla(self) -> bool:
        return self._isla > 0.5

    def _factor_barra(self) -> float:
        """Cuánto se parece la forma actual a la barrita (0 al abrir la tarjeta)."""
        return self._barra * (1 - _limitar(self._progreso))

    def _margen_superior(self) -> float:
        """0 colgando del borde; en la isla, separada (menos cuando está abierta)."""
        margen = _lerp(config.ISLA_MARGEN, config.ISLA_MARGEN_ABIERTA, _limitar(self._progreso))
        return _lerp(margen * self._factor_isla(), config.BARRA_Y, self._factor_barra())

    def _get_isla(self) -> float:
        return self._isla

    def _set_isla(self, valor: float) -> None:
        self._isla = valor
        self.tarjeta.setGeometry(self._rect_tarjeta_final())
        self._refrescar_forma()

    isla = Property(float, _get_isla, _set_isla)

    # ----------------------------------------------- ventana maximizada / pantalla completa
    def _get_barra(self) -> float:
        return self._barra

    def _set_barra(self, valor: float) -> None:
        self._barra = valor
        self._refrescar_forma()

    barra = Property(float, _get_barra, _set_barra)

    def _al_cambiar_ventana_activa(self, estado: str) -> None:
        if estado == ventana_activa.COMPLETA and config.OCULTAR_EN_PANTALLA_COMPLETA:
            if self.isVisible():
                self.cerrar()
                self.hide()  # vídeo, juego...: fuera hasta que se salga de pantalla completa
            return
        if not self.isVisible():
            self.show()
            win32.forzar_encima(self._hwnd)
        self._en_maximizada = estado == ventana_activa.MAXIMIZADA and config.BARRA_CON_MAXIMIZADA
        self._pastilla_revelada = False
        self._t_volver_barra.stop()
        self._animar_barra(1.0 if self._en_maximizada else 0.0)

    def _animar_barra(self, destino: float) -> None:
        if destino != self._anim_barra.endValue() or self._anim_barra.state() != QPropertyAnimation.State.Running:
            self._anim_barra.stop()
            self._anim_barra.setStartValue(self._barra)
            self._anim_barra.setEndValue(destino)
            self._anim_barra.start()

    def _volver_a_barra(self) -> None:
        """Sin segundo clic y con el ratón fuera 4 s: la pastilla vuelve a ser barrita."""
        if self._en_maximizada and not self._abierto:
            self._pastilla_revelada = False
            self._animar_barra(1.0)

    def mousePressEvent(self, e):
        # Con una ventana maximizada: 1.er clic = pastilla, 2.º clic = notch completo
        if e.button() == Qt.MouseButton.LeftButton and self._en_maximizada and not self._abierto:
            if not self._pastilla_revelada:
                self._pastilla_revelada = True
                self._animar_barra(0.0)
            else:
                self.abrir()
            return
        super().mousePressEvent(e)

    def _animar_forma(self) -> None:
        destino = 1.0 if config.FORMA == "isla" else 0.0
        self._anim_forma.stop()
        self._anim_forma.setStartValue(self._isla)
        self._anim_forma.setEndValue(destino)
        self._anim_forma.setDuration(config.ANIM_FORMA_MS)
        self._anim_forma.start()

    def _rect_tarjeta_final(self) -> QRect:
        x = (self.width() - config.TARJETA_ANCHO) / 2
        return QRect(round(x), round(self._margen_superior()), config.TARJETA_ANCHO, round(self._alto_tarjeta))

    def _cuerpo_actual(self) -> tuple[QRectF, float]:
        """Rectángulo del cuerpo y radio inferior para el progreso actual."""
        t = self._progreso
        b = self._barra  # 0 = pastilla, 1 = barrita (ventana maximizada)
        ancho_cerrado = _lerp(self._ancho_pastilla, config.BARRA_ANCHO, b)
        alto_cerrado = _lerp(config.PASTILLA_ALTO, config.BARRA_ALTO, b)
        radio_pastilla = _lerp(config.PASTILLA_RADIO, config.PASTILLA_ALTO / 2, self._factor_isla())
        radio_cerrado = _lerp(radio_pastilla, config.BARRA_ALTO / 2, b)
        ancho = _lerp(ancho_cerrado, config.TARJETA_ANCHO, t)
        alto = _lerp(alto_cerrado, self._alto_tarjeta, t)
        radio = _lerp(radio_cerrado, config.TARJETA_RADIO, _limitar(t))
        x = (self.width() - ancho) / 2
        return QRectF(x, self._margen_superior(), ancho, alto), radio

    def _forma_en(self, cuerpo: QRectF, radio: float):
        """Forma para el estado actual de la animación notch ↔ isla."""
        b = self._factor_barra()
        return construir_forma_general(cuerpo, radio, config.OREJA * self._factor_orejas() * (1 - b),
                                       radio * max(self._factor_isla(), b))

    def _forma(self, inflado: float = 0.0):
        cuerpo, radio = self._cuerpo_actual()
        if inflado:
            arriba = min(inflado, cuerpo.top())  # colgando, el borde de arriba es la pantalla
            cuerpo = cuerpo.adjusted(-inflado, -arriba, inflado, inflado)
            radio += inflado
        return self._forma_en(cuerpo, radio)

    def _zona_clic_barra(self) -> QPainterPath:
        """La barrita mide 5 px: su zona de clic es bastante más grande que el dibujo."""
        cuerpo, _ = self._cuerpo_actual()
        zona = QPainterPath()
        zona.addRoundedRect(QRectF(cuerpo.left() - 14, 0, cuerpo.width() + 28, cuerpo.bottom() + 8), 6, 6)
        return zona

    def _zona_raton(self):
        """Zona que abre el notch al pasar el ratón (con la franja de encima en la isla,
        para que llevar el ratón al borde de la pantalla también la abra)."""
        zona = self._forma(3.0)
        if self._factor_barra() > 0.01:
            zona = zona.united(self._zona_clic_barra())
        cuerpo, _ = self._cuerpo_actual()
        if cuerpo.top() > 0:
            franja = QPainterPath()
            franja.addRect(QRectF(cuerpo.left() - 3, 0, cuerpo.width() + 6, cuerpo.top() + 4))
            zona = zona.united(franja)
        return zona

    # -------------------------------------------------------- propiedad animada
    def _get_progreso(self) -> float:
        return self._progreso

    def _set_progreso(self, valor: float) -> None:
        self._progreso = valor
        self._refrescar_forma()

    progreso = Property(float, _get_progreso, _set_progreso)

    def _al_cambiar_ancho(self, valor) -> None:
        self._ancho_pastilla = float(valor)
        self._refrescar_forma()

    def _refrescar_forma(self) -> None:
        # El contenido sigue a la isla (su separación del borde cambia al abrirse)
        destino = self._rect_tarjeta_final()
        if self.tarjeta.geometry() != destino:
            self.tarjeta.setGeometry(destino)
        # Fundido del contenido de la tarjeta en el último tramo de la apertura
        opacidad = _limitar((self._progreso - 0.72) / 0.28)
        self._opacidad_tarjeta.setOpacity(opacidad)
        visible = opacidad > 0.01
        if visible:
            # Recorta el contenido al cuerpo actual (por si aún no ha crecido del todo)
            cuerpo, _ = self._cuerpo_actual()
            visible_rect = cuerpo.toAlignedRect().intersected(self.tarjeta.geometry())
            self.tarjeta.setMask(QRegion(visible_rect.translated(-self.tarjeta.pos())))
        if visible != self.tarjeta.isVisible():
            self.tarjeta.setVisible(visible)
        self._actualizar_region()
        self._actualizar_zona_cristal()
        self.update()

    def _actualizar_region(self) -> None:
        """Recorta la ventana real a la forma (solo Windows), en píxeles físicos."""
        if not win32.ES_WINDOWS or not hasattr(self, "_hwnd"):
            return
        dpr = self.devicePixelRatioF()
        # Se infla 2 px para que el borde suavizado que pinta Qt quede dentro de la región
        path = self._forma(2.0)
        if self._factor_barra() > 0.01:
            path = path.united(self._zona_clic_barra())
        poligono = path.toFillPolygon(QTransform.fromScale(dpr, dpr))
        puntos = tuple((round(pt.x()), round(pt.y())) for pt in poligono)
        if puntos == self._ultima_region:
            return
        if win32.aplicar_region(self._hwnd, list(puntos)):
            self._ultima_region = puntos

    # -------------------------------------------------------------- pantalla
    def _conectar_pantalla(self, *_):
        if self._pantalla is not None:
            try:
                self._pantalla.geometryChanged.disconnect(self._recolocar)
            except (RuntimeError, TypeError):
                pass
        self._pantalla = QGuiApplication.primaryScreen()
        self._pantalla.geometryChanged.connect(self._recolocar)
        self._recolocar()

    def _recolocar(self, *_):
        g = self._pantalla.geometry()
        self.move(g.x() + (g.width() - self.width()) // 2, g.y())
        self._ultima_region = None  # el DPI puede haber cambiado
        self._actualizar_region()
        if hasattr(self, "_hilo_cristal"):
            self._actualizar_zona_cristal()

    def moveEvent(self, e):
        super().moveEvent(e)
        self._ultima_region = None
        self._actualizar_region()

    # ------------------------------------------------------------- cristal
    def _actualizar_zona_cristal(self) -> None:
        """Indica al hilo qué zona de la pantalla (en píxeles físicos) debe capturar."""
        if self._hilo_cristal is None:
            return
        cuerpo, _ = self._cuerpo_actual()
        zona = cuerpo.adjusted(-config.OREJA - 2, 0, config.OREJA + 2, 2).toAlignedRect()
        dpr = self.devicePixelRatioF()
        # El origen de la pantalla coincide en lógico y físico; el resto se escala
        origen = self.screen().geometry().topLeft()
        rel = zona.translated(self.pos() - origen)
        fisica = QRect(round(origen.x() + rel.x() * dpr), round(origen.y() + rel.y() * dpr),
                       round(rel.width() * dpr), round(rel.height() * dpr))
        self._hilo_cristal.set_zona(fisica, (QRectF(zona), dpr))
        if not self._hilo_cristal.isRunning():
            self._hilo_cristal.start(QThread.Priority.LowPriority)

    def _al_recibir_fondo(self, img: QImage, etiqueta) -> None:
        zona, dpr = etiqueta
        pix = QPixmap.fromImage(img)
        pix.setDevicePixelRatio(dpr)
        self._fondo, self._fondo_rect = pix, zona
        self.update()

    def _crear_hilo_cristal(self) -> None:
        self._hilo_cristal = cristal.HiloCristal(self)
        self._hilo_cristal.listo.connect(self._al_recibir_fondo)
        QGuiApplication.instance().aboutToQuit.connect(self._hilo_cristal.detener)

    def _al_cambiar_ajuste(self, clave: str) -> None:
        """Aplicar en el momento el cambio de forma o de fondo."""
        if clave == "forma":
            self._animar_forma()
            return
        if clave != "fondo":
            return
        quiere_cristal = config.MODO_FONDO == "auto"
        if quiere_cristal and not self.es_cristal:
            self._modo_fondo = cristal.preparar(self._hwnd)
            if self.es_cristal:
                self._crear_hilo_cristal()
                self._actualizar_zona_cristal()
                self._ajustar_fps_cristal()
        elif not quiere_cristal and self.es_cristal:
            if self._hilo_cristal is not None:
                self._hilo_cristal.detener()
                self._hilo_cristal.deleteLater()
                self._hilo_cristal = None
            cristal.quitar(self._hwnd)
            self._modo_fondo = "solido"
            self._fondo = None
        log.info("Fondo cambiado a %s (%s)", ajustes.servicio().get("fondo"), self._modo_fondo)
        self.update()

    def _ajustar_fps_cristal(self) -> None:
        if self._hilo_cristal is None:
            return
        en_reposo = not self._abierto and self._anim.state() != QPropertyAnimation.State.Running
        self._hilo_cristal.set_fps(config.FPS_CRISTAL_CERRADO if en_reposo
                                   else config.FPS_CRISTAL_ABIERTO)

    # ------------------------------------------------------------ abrir/cerrar
    def abrir(self) -> None:
        if self._abierto:
            return
        self._abierto = True
        curva = QEasingCurve(QEasingCurve.Type.OutBack)
        curva.setOvershoot(config.ANIM_REBOTE)
        self._animar_a(1.0, config.ANIM_ABRIR_MS, curva)

    def cerrar(self) -> None:
        if not self._abierto:
            return
        self._abierto = False
        self._animar_a(0.0, config.ANIM_CERRAR_MS, QEasingCurve(QEasingCurve.Type.OutCubic))

    def _animar_a(self, destino: float, ms: int, curva: QEasingCurve) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._progreso)
        self._anim.setEndValue(destino)
        # Si se interrumpe a mitad, la duración es proporcional a lo que falta
        falta = abs(destino - self._progreso)
        self._anim.setDuration(max(120, round(ms * min(1.0, falta))))
        self._anim.setEasingCurve(curva)
        self._anim.start()
        self._ajustar_fps_cristal()

    def _sondear_raton(self) -> None:
        if self._menu_abierto:
            return
        pos = QPointF(self.mapFromGlobal(QCursor.pos()))
        # Un poco de margen hace la pastilla más fácil de "atrapar"
        dentro = self._zona_raton().contains(pos)
        if self._en_maximizada and not self._abierto:
            # Con una ventana maximizada solo se abre con clics (no al pasar el ratón).
            # Si la pastilla está desplegada, vuelve a barrita tras 4 s con el ratón fuera.
            self._t_abrir.stop()
            if self._pastilla_revelada:
                if dentro:
                    self._t_volver_barra.stop()
                elif not self._t_volver_barra.isActive():
                    self._t_volver_barra.start()
            return
        if dentro:
            self._esperando_raton = False  # ya ha llegado: a partir de aquí se cierra al salir
            self._t_cerrar.stop()
            if not self._abierto and not self._t_abrir.isActive():
                self._t_abrir.start()
        else:
            self._t_abrir.stop()
            if self._mantener_abierto():
                self._t_cerrar.stop()
            elif self._abierto and not self._t_cerrar.isActive():
                self._t_cerrar.start()

    # ------------------------------------------------------------------ datos
    def _actualizar_hora(self, forzar: bool = False) -> None:
        ahora = datetime.now()
        hora = ahora.strftime("%H:%M")
        if forzar or hora != self._estado.hora:
            self._estado.hora = hora
            self.tarjeta.actualizar(ahora, self._estado.bateria)
            self.update()

    def _actualizar_bateria(self) -> None:
        self._estado.bateria = leer_bateria()
        self.tarjeta.actualizar(datetime.now(), self._estado.bateria)
        self._ajustar_ancho_pastilla()

    def _al_cambiar_musica(self, estado) -> None:
        self.tarjeta.set_musica(estado)
        # Miniatura de la carátula para la pastilla (se prepara una vez por canción)
        clave = (estado.clave, estado.caratula is not None) if estado is not None else None
        if clave != self._clave_caratula:
            self._clave_caratula = clave
            miniatura = None
            if estado is not None and estado.caratula:
                img = QImage.fromData(estado.caratula)
                if not img.isNull():
                    lado = min(img.width(), img.height())
                    img = img.copy((img.width() - lado) // 2, (img.height() - lado) // 2, lado, lado)
                    fis = round(pastilla_mod.CARATULA * self.devicePixelRatioF() * 2)
                    miniatura = img.scaled(fis, fis, Qt.AspectRatioMode.IgnoreAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation)
            hay_cambio = (miniatura is None) != (self._estado.caratula is None)
            self._estado.caratula = miniatura
            if hay_cambio:
                self._ajustar_ancho_pastilla()  # hacer sitio (o quitarlo) con animación
            self.update()
        sonando = estado is not None and estado.reproduciendo
        if sonando != ("musica" in self._estado.indicadores):
            self.set_indicador("musica", sonando)

    # ------------------------------------------------------- altura de la tarjeta
    def _animar_alto(self, alto: int) -> None:
        self._anim_alto.stop()
        self._anim_alto.setStartValue(self._alto_tarjeta)
        self._anim_alto.setEndValue(float(alto))
        self._anim_alto.start()

    def _al_cambiar_alto(self, valor) -> None:
        self._alto_tarjeta = float(valor)
        self.tarjeta.setGeometry(self._rect_tarjeta_final())
        self._refrescar_forma()

    # ---------------------------------------------------------------- avisos
    def _aviso_recordatorio(self, rec) -> None:
        srv = recordatorios.servicio()
        detalle = "Se repite: " + REPETICIONES[rec.repetir] if rec.repetir != "no" else \
            "Programado para las " + rec.fecha.strftime("%H:%M")
        self._encolar_aviso("calendario", QColor(*config.NARANJA), "Recordatorio", rec.texto, detalle, [
            ("Completar", lambda: srv.completar(rec.id), True),
            ("10 min más", lambda: srv.posponer(rec.id, 10), False),
            ("1 hora más", lambda: srv.posponer(rec.id, 60), False),
        ])

    def _aviso_temporizador(self) -> None:
        t = temporizador.servicio()
        self._encolar_aviso("temporizador", QColor(*config.NARANJA), "Temporizador",
                            "¡Tiempo!", f"Han pasado {formato_tiempo(t.total)}", [
                                ("Aceptar", None, True),
                                ("+1 min", lambda: t.iniciar(60), False),
                                ("Repetir", lambda total=t.total: t.iniciar(total), False),
                            ])

    def _encolar_aviso(self, *aviso, temporal_ms: int = 0, con_sonido: bool = True) -> None:
        """temporal_ms > 0: el aviso se cierra solo (salvo con el ratón encima)."""
        self._avisos.append((aviso, temporal_ms, con_sonido))
        if not self.tarjeta.en_aviso:
            self._siguiente_aviso()

    def _siguiente_aviso(self) -> None:
        if not self._avisos:
            self.tarjeta.cerrar_aviso()
            return
        aviso, temporal_ms, con_sonido = self._avisos.pop(0)
        self.tarjeta.mostrar_aviso(*aviso)
        self._numero_aviso += 1
        if temporal_ms:
            numero = self._numero_aviso
            QTimer.singleShot(temporal_ms, lambda: self._caducar_aviso(numero))
        if con_sonido and not concentracion.servicio().activo:
            sonido.avisar()
        self.abrir()

    def _caducar_aviso(self, numero: int) -> None:
        if numero != self._numero_aviso or not self.tarjeta.en_aviso:
            return  # ya se contestó o hay otro aviso
        if self._zona_raton().contains(QPointF(self.mapFromGlobal(QCursor.pos()))):
            QTimer.singleShot(1500, lambda: self._caducar_aviso(numero))  # se está leyendo
            return
        self._siguiente_aviso()

    # ------------------------------------------------------ fase 5: avisos
    def _aviso_notificacion(self, nota) -> None:
        if concentracion.servicio().activo:
            return
        self._encolar_aviso("notificacion", QColor(10, 132, 255), nota.app or "Notificación",
                            nota.titulo, nota.texto, [("Cerrar", None, False)],
                            temporal_ms=config.NOTIFICACION_MS, con_sonido=False)

    def _al_estado_notificaciones(self, acceso: str) -> None:
        """Si Windows no deja leer las notificaciones, explicarlo una sola vez."""
        from services import almacen
        if acceso != "denegado" or almacen.cargar("aviso_notificaciones_mostrado", False):
            return
        almacen.guardar("aviso_notificaciones_mostrado", True)
        abrir = lambda: QDesktopServices.openUrl(QUrl("ms-settings:privacy-notifications"))  # noqa: E731
        self._encolar_aviso("notificacion", QColor(10, 132, 255), "Notificaciones",
                            "Windows no deja leer las notificaciones",
                            "Activa «Acceso a notificaciones» y vuelve a abrir Muesca",
                            [("Abrir configuración", abrir, True), ("Ahora no", None, False)])

    def _al_cambiar_microfono(self) -> None:
        # Sin aviso: al silenciar o activar solo cambia el icono del micrófono en la pastilla
        self._mic_silenciado = microfono.servicio().silenciado
        self._actualizar_indicadores_fase5()

    def _actualizar_indicadores_fase5(self) -> None:
        m = microfono.servicio()
        silenciado = bool(m.silenciado)
        # En la pastilla solo el icono (sin contador): el contador está en la pestaña Micrófono
        self._estado.textos.pop("llamada", None)
        self._estado.textos.pop("mic_off", None)
        cambios = {"mic_off": silenciado, "llamada": m.en_uso and not silenciado,
                   "concentracion": concentracion.servicio().activo}
        for nombre, activo in cambios.items():
            if activo != (nombre in self._estado.indicadores):
                self.set_indicador(nombre, activo)
        self.update()

    def _al_cambiar_temporizador(self) -> None:
        t = temporizador.servicio()
        activo = t.estado != "parado"
        if activo:
            self._estado.textos["temporizador"] = formato_tiempo(t.restante())
        else:
            self._estado.textos.pop("temporizador", None)
        if activo != ("temporizador" in self._estado.indicadores):
            self.set_indicador("temporizador", activo)
        else:
            self.update()

    def _reafirmar_encima(self) -> None:
        # Con una lista desplegable, un calendario o un menú abiertos no se toca: si no,
        # el notch se pondría por encima de ellos y los taparía.
        if QApplication.activePopupWidget() is None:
            win32.forzar_encima(self._hwnd)

    # ------------------------------------------------------- captura de pantalla
    def _hacer_captura(self) -> None:
        """Ocultar el notch un instante para que no salga, capturar y volver a mostrarlo."""
        self.hide()
        QTimer.singleShot(180, self._capturar_y_mostrar)

    def _capturar_y_mostrar(self) -> None:
        ok = captura.al_portapapeles()
        self.show()
        win32.forzar_encima(self._hwnd)
        b = self.tarjeta.b_captura
        b.setText("Copiada" if ok else "Error")
        b.set_glifo("check" if ok else "cerrar")
        QTimer.singleShot(1500, lambda: (b.setText("Captura"), b.set_glifo("camara")))

    # ------------------------------------------------------- arrastrar archivos
    @staticmethod
    def _archivos_de(evento) -> list[str]:
        datos = evento.mimeData()
        if datos is None or not datos.hasUrls():
            return []
        return [u.toLocalFile() for u in datos.urls() if u.isLocalFile()]

    def dragEnterEvent(self, e):
        if (self._arrastre_saliente or not self._archivos_de(e)
                or not ajustes.servicio().apartado_visible("bandeja")):  # Bandeja desactivada
            e.ignore()
            return
        e.setDropAction(Qt.DropAction.LinkAction)  # solo se guarda la referencia
        e.accept()
        self._arrastre_entrante = True
        self.tarjeta.pestanas.set_actual(PESTANA_BANDEJA)
        self.tarjeta.bandeja.set_resaltada(True)
        self.abrir()

    def dragMoveEvent(self, e):
        e.setDropAction(Qt.DropAction.LinkAction)
        e.accept()

    def dragLeaveEvent(self, e):
        if self._arrastre_entrante:
            self._arrastre_entrante = False
            self.tarjeta.bandeja.set_resaltada(False)

    def dropEvent(self, e):
        archivos = self._archivos_de(e)
        self._arrastre_entrante = False
        self.tarjeta.bandeja.set_resaltada(False)
        if archivos:
            bandeja.servicio().anadir(archivos)
            e.setDropAction(Qt.DropAction.LinkAction)
            e.accept()

    def _al_arrastrar_fuera(self, activo: bool) -> None:
        self._arrastre_saliente = activo

    def abrir_pestana(self, clave: str) -> None:
        """Abrir el notch en una pestaña (p. ej. desde la bandeja de la barra de tareas).
        Se queda abierto hasta que el ratón pase por él (o 5 s si no pasa)."""
        from notch.tarjeta import INDICE
        if not self.isVisible():
            return
        self.tarjeta.pestanas.set_actual(INDICE[clave])
        self._esperando_raton = True
        QTimer.singleShot(5000, self._fin_espera_raton)
        self.abrir()

    def _fin_espera_raton(self) -> None:
        self._esperando_raton = False

    def _mantener_abierto(self) -> bool:
        """No cerrar si hay un aviso, un desplegable abierto, un arrastre o se está escribiendo."""
        if self.tarjeta.en_aviso or QApplication.activePopupWidget() is not None:
            return True
        if self._esperando_raton:
            return True
        if self._arrastre_entrante or self._arrastre_saliente:
            return True
        foco = QApplication.focusWidget()
        return (isinstance(foco, (QLineEdit, QComboBox, QDateTimeEdit)) and self.isActiveWindow()
                and self.isAncestorOf(foco))

    def set_indicador(self, nombre: str, activo: bool) -> None:
        """API para fases siguientes: 'musica', 'temporizador', 'mic_off'."""
        if activo:
            self._estado.indicadores.add(nombre)
        else:
            self._estado.indicadores.discard(nombre)
        self._ajustar_ancho_pastilla()

    def _ajustar_ancho_pastilla(self) -> None:
        objetivo = ancho_necesario(self._estado)
        if abs(objetivo - self._ancho_pastilla) < 0.5:
            self.update()
            return
        self._anim_ancho.stop()
        self._anim_ancho.setStartValue(self._ancho_pastilla)
        self._anim_ancho.setEndValue(objetivo)
        self._anim_ancho.start()

    def _demo(self) -> None:
        """--demo: va encendiendo y apagando indicadores para probar la pastilla."""
        combinaciones = [set(), {"musica"}, {"musica", "temporizador"},
                         {"musica", "temporizador", "mic_off"}, {"mic_off"}]
        self._paso_demo = (self._paso_demo + 1) % len(combinaciones)
        for n in ("musica", "temporizador", "mic_off"):
            self.set_indicador(n, n in combinaciones[self._paso_demo])

    # ---------------------------------------------------------------- pintura
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        cuerpo, radio = self._cuerpo_actual()
        forma = self._forma_en(cuerpo, radio)
        b = self._factor_barra()
        if b > 0.01:
            # Píxeles casi transparentes en la zona de clic: Windows solo envía clics a
            # píxeles que no son totalmente transparentes
            p.fillPath(self._zona_clic_barra(), QColor(0, 0, 0, 1))
        p.setOpacity(1 - b)  # el fondo normal se funde con el de la barrita
        if self.es_cristal and self._fondo is not None:
            p.save()
            p.setClipPath(forma)
            p.drawPixmap(self._fondo_rect, self._fondo, QRectF(self._fondo.rect()))
            p.restore()
            p.fillPath(forma, qcolor(config.CRISTAL_CAPA))
        else:
            p.fillPath(forma, qcolor(config.FONDO_SOLIDO))
        # Brillo muy sutil en el contorno (sin el borde superior)
        if self._factor_isla() > 0:  # isla (o casi): contorno cerrado
            contorno = construir_forma_general(cuerpo.adjusted(0.5, 0.5, -0.5, -0.5), radio - 0.5, 0,
                                               (radio - 0.5) * self._factor_isla())
        else:  # notch: sin la línea de arriba (es el borde de la pantalla)
            contorno = construir_contorno(cuerpo.adjusted(0.5, 0, -0.5, -0.5), radio - 0.5,
                                          config.OREJA * self._factor_orejas())
        p.strokePath(contorno, QPen(qcolor(config.CONTORNO), 1.0))
        p.setOpacity(1.0)
        if b > 0.01:
            # Barrita: clara con un borde oscuro fino, para verse sobre ventanas claras y oscuras
            p.setOpacity(b)
            p.fillPath(forma, qcolor(config.BARRA_COLOR))
            p.strokePath(forma, QPen(qcolor(config.BARRA_BORDE), 1.0))
            p.setOpacity(1.0)

        # La pastilla desaparece rápido al empezar a abrir
        pintar_pastilla(p, cuerpo, self._estado, _limitar(1.0 - self._progreso * 3.5) * (1 - self._barra))
        p.end()

    # ------------------------------------------------------------------ menú
    def contextMenuEvent(self, e):
        menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        menu.setFont(fuentes.fuente(13))
        menu.setStyleSheet(
            "QMenu { background: rgba(24,24,26,245); border: 1px solid rgba(255,255,255,30);"
            " border-radius: 10px; padding: 6px; color: white; }"
            "QMenu::item { padding: 6px 18px; border-radius: 6px; }"
            "QMenu::item:selected { background: rgba(255,255,255,30); }")
        salir = QAction(f"Salir de {config.NOMBRE_APP}", menu)
        salir.triggered.connect(QGuiApplication.instance().quit)
        menu.addAction(salir)
        self._menu_abierto = True
        try:
            menu.exec(e.globalPos())
        finally:
            self._menu_abierto = False
