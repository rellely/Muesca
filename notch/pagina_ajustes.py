"""
Menú de configuración (engranaje de la cabecera).

    ┌──────────┬──────────────────────────────┐
    │ Estilo   │ Color                        │
    │          │ [▢][▢][▢]                    │
    │          │ [▢][▢][▢]                    │
    │          │ Letra                        │
    │          │ Grosor  [Normal | Gruesa]    │
    └──────────┴──────────────────────────────┘

A la izquierda, las secciones; a la derecha, sus opciones. De momento solo
hay "Estilo"; se añadirán más secciones en las próximas fases.
"""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QTransform
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QStackedLayout,
                               QVBoxLayout, QWidget)

import config
from notch.forma import construir_forma
from services import ajustes, reinicio
from widgets import estilos, fuentes
from widgets.boton_texto import BotonTexto
from widgets.dibujo import texto
from widgets.iconos import pintar_glifo
from widgets.interruptor import Selector
from widgets.interruptor_si_no import InterruptorSiNo
from widgets.separador import Separador

SECCIONES = [("estilo", "Estilo", "paleta"), ("apartados", "Apartados", "lista"),
             ("widgets", "Widgets", "widgets"), ("barra", "Barra", "barra_tareas"),
             ("sistema", "Sistema", "encendido")]


class _Seccion(QWidget):
    """Elemento de la columna izquierda."""
    pulsado = Signal(str)

    def __init__(self, clave: str, nombre: str, glifo: str, parent=None):
        super().__init__(parent)
        self.clave, self.nombre, self.glifo = clave, nombre, glifo
        self.activa = False
        self.setFixedHeight(34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.pulsado.emit(self.clave)

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        if self.activa or self.underMouse():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 30 if self.activa else 14))
            p.drawRoundedRect(r, 10, 10)
        color = QColor(255, 255, 255, 255 if self.activa else 160)
        pintar_glifo(p, QRectF(8, 0, 20, r.height()), self.glifo, color, 13)
        texto(p, QRectF(34, 0, r.width() - 38, r.height()), self.nombre, 12.5,
              QFont.Weight.DemiBold if self.activa else QFont.Weight.Medium, color)
        p.end()


class OpcionFondo(QWidget):
    """Muestra de un fondo: mini notch sobre un 'escritorio', con su nombre debajo."""
    elegido = Signal(str)

    def __init__(self, clave: str, nombre: str, color, parent=None):
        super().__init__(parent)
        self.clave, self.nombre, self.color = clave, nombre, color
        self.elegida = False
        self.setMinimumSize(60, 70)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.elegido.emit(self.clave)

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        caja = QRectF(1, 1, r.width() - 2, r.height() - 20)
        marco = QPainterPath()
        marco.addRoundedRect(caja, 10, 10)
        # "Escritorio" de fondo
        g = QLinearGradient(caja.topLeft(), caja.bottomRight())
        g.setColorAt(0, QColor("#5a7bd8"))
        g.setColorAt(1, QColor("#e9a7c2"))
        p.fillPath(marco, g)
        # Mini notch con este fondo
        ancho = caja.width() * 0.62
        p.save()
        p.setClipPath(marco)
        if ajustes.servicio().get("forma") == "isla":  # la vista previa sigue a la forma elegida
            alto = caja.height() * 0.36
            cuerpo = QRectF(caja.center().x() - ancho / 2, caja.top() + 6, ancho, alto)
            forma = construir_forma(cuerpo, alto / 2, 0, isla=True)
        else:
            cuerpo = QRectF(caja.center().x() - ancho / 2, 0, ancho, caja.height() * 0.5)
            forma = construir_forma(cuerpo, 10, 5).translated(0, caja.top())
        if self.color is None:  # cristal: tono claro y translúcido
            p.fillPath(forma, QColor(255, 255, 255, 70))
            p.fillPath(forma, QColor(12, 12, 14, 110))
        else:
            p.fillPath(forma, QColor(*self.color))
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawPath(forma)
        p.restore()
        # Borde: blanco si está elegida
        if self.elegida:
            p.setPen(QPen(QColor(255, 255, 255), 2))
        else:
            p.setPen(QPen(QColor(255, 255, 255, 60 if self.underMouse() else 25), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(marco)
        if self.elegida:
            c = QRectF(caja.right() - 20, caja.bottom() - 20, 16, 16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(c)
            pintar_glifo(p, c, "check", QColor(0, 0, 0), 9)
        texto(p, QRectF(0, caja.bottom() + 2, r.width(), 17), self.nombre, 11.5,
              QFont.Weight.DemiBold if self.elegida else QFont.Weight.Medium,
              config.TEXTO if self.elegida else config.TEXTO_SECUNDARIO, alin=Qt.AlignmentFlag.AlignCenter)
        p.end()


class OpcionForma(QWidget):
    """Vista previa de la forma: colgando del borde o isla dinámica flotante."""
    elegido = Signal(str)

    def __init__(self, clave: str, nombre: str, parent=None, abajo: bool = False):
        super().__init__(parent)
        self.clave, self.nombre = clave, nombre
        self.abajo = abajo  # vista previa de la barra de tareas (pegada al borde de abajo)
        self.elegida = False
        self.setMinimumSize(60, 78)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.elegido.emit(self.clave)

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        caja = QRectF(1, 1, r.width() - 2, r.height() - 20)
        marco = QPainterPath()
        marco.addRoundedRect(caja, 10, 10)
        g = QLinearGradient(caja.topLeft(), caja.bottomRight())
        g.setColorAt(0, QColor("#5a7bd8"))
        g.setColorAt(1, QColor("#e9a7c2"))
        p.fillPath(marco, g)
        p.save()
        p.setClipPath(marco)
        color = ajustes.COLORES.get(ajustes.servicio().get("fondo")) or (20, 20, 22)
        ancho, alto = caja.width() * 0.42, caja.height() * 0.3
        if self.clave == "isla":
            cuerpo = QRectF(caja.center().x() - ancho / 2, caja.top() + 6, ancho, alto)
            forma = construir_forma(cuerpo, alto / 2, 0, isla=True)
        else:
            cuerpo = QRectF(caja.center().x() - ancho / 2, 0, ancho, alto)
            forma = construir_forma(cuerpo, alto * 0.45, 5).translated(0, caja.top())
        if self.abajo:  # la misma forma, reflejada hacia el borde de abajo
            forma = QTransform(1, 0, 0, -1, 0, caja.top() + caja.bottom()).map(forma)
        p.fillPath(forma, QColor(*color))
        p.restore()
        if self.elegida:
            p.setPen(QPen(QColor(255, 255, 255), 2))
        else:
            p.setPen(QPen(QColor(255, 255, 255, 60 if self.underMouse() else 25), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(marco)
        if self.elegida:
            c = QRectF(caja.right() - 20, caja.bottom() - 20, 16, 16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(c)
            pintar_glifo(p, c, "check", QColor(0, 0, 0), 9)
        texto(p, QRectF(0, caja.bottom() + 2, r.width(), 17), self.nombre, 11.5,
              QFont.Weight.DemiBold if self.elegida else QFont.Weight.Medium,
              config.TEXTO if self.elegida else config.TEXTO_SECUNDARIO, alin=Qt.AlignmentFlag.AlignCenter)
        p.end()


def _titulo(cadena: str) -> QLabel:
    lbl = QLabel(cadena)
    lbl.setFont(fuentes.fuente(15, QFont.Weight.DemiBold))
    lbl.setStyleSheet("color: white; background: transparent;")
    return lbl


def _etiqueta(cadena: str) -> QLabel:
    lbl = QLabel(cadena)
    lbl.setFont(fuentes.fuente(12.5, QFont.Weight.Medium))
    lbl.setStyleSheet("color: rgba(255,255,255,170); background: transparent;")
    lbl.setFixedWidth(64)
    return lbl


class SeccionEstilo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        srv = ajustes.servicio()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 6, 4)
        lay.setSpacing(8)

        lay.addWidget(_titulo("Forma"))
        formas = QHBoxLayout()
        formas.setSpacing(10)
        self.formas: list[OpcionForma] = []
        for clave, nombre in (("notch", "Colgando"), ("isla", "Isla dinámica")):
            op = OpcionForma(clave, nombre)
            op.elegido.connect(lambda c: ajustes.servicio().poner("forma", c))
            formas.addWidget(op)
            self.formas.append(op)
        lay.addLayout(formas)
        lay.addSpacing(4)

        lay.addWidget(_titulo("Color"))
        rejilla = QGridLayout()
        rejilla.setSpacing(10)
        self.opciones: list[OpcionFondo] = []
        for i, (clave, nombre, color) in enumerate(ajustes.FONDOS):
            op = OpcionFondo(clave, nombre, color)
            op.elegido.connect(lambda c: ajustes.servicio().poner("fondo", c))
            rejilla.addWidget(op, i // 3, i % 3)
            self.opciones.append(op)
        lay.addLayout(rejilla)
        nota = QLabel("Cristal desenfoca lo que hay detrás; con él, el notch no sale en capturas de pantalla.")
        nota.setWordWrap(True)
        nota.setFont(fuentes.fuente(11))
        nota.setStyleSheet("color: rgba(255,255,255,120); background: transparent;")
        lay.addWidget(nota)

        lay.addSpacing(4)
        lay.addWidget(_titulo("Letra"))
        fila = QHBoxLayout()
        fila.addWidget(_etiqueta("Grosor"))
        self.grosor = Selector([("normal", "Normal"), ("gruesa", "Gruesa")])
        self.grosor.elegido.connect(lambda c: ajustes.servicio().poner("letra_gruesa", c == "gruesa"))
        fila.addWidget(self.grosor, 1)
        lay.addLayout(fila)
        fila = QHBoxLayout()
        fila.addWidget(_etiqueta("Dibujo"))
        self.motor = Selector([("freetype", "Suave"), ("windows", "Windows")])
        self.motor.setToolTip("Suave: como en las capturas de prueba · Windows: más fina, ajustada a los píxeles")
        self.motor.elegido.connect(lambda c: ajustes.servicio().poner("motor_letras", c))
        fila.addWidget(self.motor, 1)
        lay.addLayout(fila)

        self.aviso = QWidget()
        col = QVBoxLayout(self.aviso)
        col.setContentsMargins(0, 2, 0, 0)
        col.setSpacing(6)
        nota = QLabel("Los cambios de letra se aplican al reiniciar.")
        nota.setWordWrap(True)
        nota.setFont(fuentes.fuente(11.5))
        nota.setStyleSheet("color: rgba(255,159,10,230); background: transparent;")
        reiniciar = BotonTexto("Reiniciar Muesca", "repetir", destacado=True, alto=28)
        reiniciar.clicked.connect(reinicio.reiniciar)
        col.addWidget(nota)
        fila = QHBoxLayout()
        fila.addWidget(reiniciar)
        fila.addStretch(1)
        col.addLayout(fila)
        lay.addWidget(self.aviso)
        lay.addStretch(1)

        srv.cambiado.connect(self._refrescar)
        self._refrescar()

    def _refrescar(self, *_):
        srv = ajustes.servicio()
        for op in self.opciones:
            op.elegida = op.clave == srv.get("fondo")
            op.update()
        for op in self.formas:  # su vista previa usa el color elegido
            op.elegida = op.clave == srv.get("forma")
            op.update()
        self.grosor.set_actual("gruesa" if srv.get("letra_gruesa") else "normal")
        self.motor.set_actual(srv.get("motor_letras"))
        self.aviso.setVisible(srv.reinicio_pendiente())


class FilaInterruptor(QWidget):
    """Fila con icono, nombre, descripción e interruptor (Apartados, Widgets...)."""

    def __init__(self, clave: str, nombre: str, descripcion: str, glifo: str, leer, escribir, parent=None):
        super().__init__(parent)
        self.clave, self.nombre, self.descripcion, self.glifo = clave, nombre, descripcion, glifo
        self._leer = leer
        self.setFixedHeight(46)
        self.interruptor = InterruptorSiNo(leer(clave), self)
        self.interruptor.cambiado.connect(lambda si: escribir(self.clave, si))
        self.interruptor.movido.connect(lambda _v: self.update())

    def resizeEvent(self, e):
        self.interruptor.move(self.width() - self.interruptor.width() - 10,
                              (self.height() - self.interruptor.height()) // 2)
        super().resizeEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 14))
        p.drawRoundedRect(r, 11, 11)
        # 0 = apagado, 1 = encendido (sigue a la animación del interruptor)
        nivel = max(0.0, min(1.0, self.interruptor.posicion))
        circulo = QRectF(9, (r.height() - 28) / 2, 28, 28)
        p.setBrush(QColor(255, 255, 255, round(18 + 16 * nivel)))
        p.drawEllipse(circulo)
        pintar_glifo(p, circulo, self.glifo, QColor(255, 255, 255, round(110 + 120 * nivel)), 12)
        ancho = r.width() - 46 - 62
        texto(p, QRectF(46, 5, ancho, 18), self.nombre, 12.5, QFont.Weight.DemiBold,
              QColor(255, 255, 255, round(150 + 105 * nivel)))
        texto(p, QRectF(46, 23, ancho, 16), self.descripcion, 11, color=config.TEXTO_SECUNDARIO)
        p.end()


class _SeccionInterruptores(QWidget):
    """Título, explicación y una fila con interruptor por elemento."""

    def __init__(self, titulo: str, nota: str, elementos, leer, escribir, clave_ajuste: str, parent=None):
        super().__init__(parent)
        self._leer, self._clave_ajuste = leer, clave_ajuste
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 6, 4)
        lay.setSpacing(6)
        lay.addWidget(_titulo(titulo))
        explicacion = QLabel(nota)
        explicacion.setWordWrap(True)
        explicacion.setFont(fuentes.fuente(11))
        explicacion.setStyleSheet("color: rgba(255,255,255,120); background: transparent;")
        lay.addWidget(explicacion)
        self.filas = []
        for clave, nombre, descripcion, glifo in elementos:
            fila = FilaInterruptor(clave, nombre, descripcion, glifo, leer, escribir)
            lay.addWidget(fila)
            self.filas.append(fila)
        lay.addStretch(1)
        ajustes.servicio().cambiado.connect(self._refrescar)

    def _refrescar(self, clave: str) -> None:
        if clave == self._clave_ajuste:
            for f in self.filas:
                if f.interruptor.activo() != self._leer(f.clave):
                    f.interruptor.set_activo(self._leer(f.clave), animar=True)


class SeccionApartados(_SeccionInterruptores):
    def __init__(self, parent=None):
        srv = ajustes.servicio()
        super().__init__("Apartados", "Elige qué pestañas quieres ver en el notch. Inicio y Configuración "
                         "están siempre.", ajustes.APARTADOS, srv.apartado_visible, srv.mostrar_apartado,
                         "apartados_ocultos", parent)


class SeccionWidgets(_SeccionInterruptores):
    def __init__(self, parent=None):
        from widgets.catalogo import CATALOGO
        srv = ajustes.servicio()
        elementos = [(e.clave, e.nombre, e.descripcion, e.icono) for e in CATALOGO]
        super().__init__("Widgets", "Elige qué widgets aparecen en la pestaña Widgets. Los que tengas fijados "
                         "al escritorio no se quitan.", elementos, srv.widget_visible, srv.mostrar_widget,
                         "widgets_ocultos", parent)


class SeccionBarra(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 6, 4)
        lay.setSpacing(8)
        lay.addWidget(_titulo("Barra de tareas"))
        fila = FilaInterruptor("barra_tareas", "Usar la barra de Muesca",
                               "Sustituye a la de Windows", "barra_tareas",
                               lambda _c: bool(ajustes.servicio().get("barra_tareas")),
                               lambda _c, si: ajustes.servicio().poner("barra_tareas", si))
        lay.addWidget(fila)
        self._fila = fila
        lay.addSpacing(2)
        lay.addWidget(_titulo("Forma"))
        formas = QHBoxLayout()
        formas.setSpacing(10)
        self.formas: list[OpcionForma] = []
        for clave, nombre in (("unida", "Unida al borde"), ("isla", "Isla")):
            op = OpcionForma(clave, nombre, abajo=True)
            op.elegido.connect(lambda c: ajustes.servicio().poner("barra_forma", c))
            formas.addWidget(op)
            self.formas.append(op)
        lay.addLayout(formas)
        colores = QLabel("Los colores son los mismos que los del notch (Configuración > Estilo).")
        colores.setWordWrap(True)
        colores.setFont(fuentes.fuente(11))
        colores.setStyleSheet("color: rgba(255,255,255,120); background: transparent;")
        lay.addWidget(colores)
        lay.addSpacing(2)
        nota = QLabel("Los iconos de la bandeja de otras apps (Discord, OneDrive…) son los de la barra "
                      "de Windows: se abren con la flecha \"^\" de la barra de Muesca.\n\n"
                      "Si algún día la barra de Windows no vuelve, abre restaurar_barra.py (en la carpeta "
                      "de Muesca) con doble clic.")
        nota.setWordWrap(True)
        nota.setFont(fuentes.fuente(11))
        nota.setStyleSheet("color: rgba(255,255,255,120); background: transparent;")
        lay.addWidget(nota)
        lay.addStretch(1)
        ajustes.servicio().cambiado.connect(self._refrescar)
        self._refrescar()

    def _refrescar(self, clave: str = "") -> None:
        for op in self.formas:  # la vista previa usa el color elegido
            op.elegida = op.clave == ajustes.servicio().get("barra_forma")
            op.update()
        if clave == "barra_tareas":
            activo = bool(ajustes.servicio().get("barra_tareas"))
            if self._fila.interruptor.activo() != activo:
                self._fila.interruptor.set_activo(activo, animar=True)


class SeccionSistema(QWidget):
    """Arranque con Windows y accesos directos (fase 10)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from services import integracion as sistema
        self._sistema = sistema
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 6, 4)
        lay.setSpacing(8)
        lay.addWidget(_titulo("Sistema"))
        version = QLabel(f"{config.NOMBRE_APP} {config.VERSION}")
        version.setFont(fuentes.fuente(11))
        version.setStyleSheet("color: rgba(255,255,255,120); background: transparent;")
        lay.addWidget(version)
        self._fila = FilaInterruptor("arrancar_con_windows", "Abrir al iniciar Windows",
                                     "Muesca se abre sola al encender", "encendido",
                                     lambda _c: bool(ajustes.servicio().get("arrancar_con_windows")),
                                     lambda _c, si: ajustes.servicio().poner("arrancar_con_windows", si))
        lay.addWidget(self._fila)
        fila = QHBoxLayout()
        self._boton = BotonTexto("Acceso en el escritorio", "escritorio", alto=28)
        self._boton.clicked.connect(self._crear_acceso)
        fila.addWidget(self._boton)
        fila.addStretch(1)
        lay.addLayout(fila)
        self._estado = QLabel("Muesca también está en el menú Inicio: búscala por su nombre.")
        self._estado.setWordWrap(True)
        self._estado.setFont(fuentes.fuente(11))
        self._estado.setStyleSheet("color: rgba(255,255,255,120); background: transparent;")
        lay.addWidget(self._estado)

        # Desinstalar (con confirmación en dos pasos)
        lay.addSpacing(6)
        lay.addWidget(_titulo("Desinstalar"))
        fila = QHBoxLayout()
        self._desinstalar = BotonTexto("Desinstalar Muesca", "borrar", alto=28)
        self._desinstalar.clicked.connect(self._pedir_confirmacion)
        fila.addWidget(self._desinstalar)
        fila.addStretch(1)
        lay.addLayout(fila)
        self._confirmar = QWidget()
        col = QVBoxLayout(self._confirmar)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        self._aviso_desinstalar = QLabel()
        self._aviso_desinstalar.setWordWrap(True)
        self._aviso_desinstalar.setFont(fuentes.fuente(11))
        self._aviso_desinstalar.setStyleSheet("color: rgba(255,159,10,230); background: transparent;")
        col.addWidget(self._aviso_desinstalar)
        botones = QHBoxLayout()
        si = BotonTexto("Sí, desinstalar", "borrar", destacado=True, alto=28)
        si.clicked.connect(self._desinstalar_ya)
        no = BotonTexto("Cancelar", alto=28)
        no.clicked.connect(lambda: (self._confirmar.hide(), self._desinstalar.show()))
        botones.addWidget(si)
        botones.addWidget(no)
        botones.addStretch(1)
        col.addLayout(botones)
        self._confirmar.hide()
        lay.addWidget(self._confirmar)
        lay.addStretch(1)
        ajustes.servicio().cambiado.connect(self._refrescar)

    def _pedir_confirmacion(self) -> None:
        carpeta = self._sistema.carpeta_borrable()
        texto = "Se quitará del inicio de Windows y de los accesos directos, y se borrarán tus datos"
        texto += f" y la carpeta {carpeta}." if carpeta is not None else \
            ". La carpeta del programa bórrala tú después."
        self._aviso_desinstalar.setText(texto + " ¿Seguro?")
        self._desinstalar.hide()
        self._confirmar.show()
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QScrollArea
        zona = self.parent()
        while zona is not None and not isinstance(zona, QScrollArea):
            zona = zona.parent()
        if zona is not None:  # bajar hasta los botones de confirmar
            QTimer.singleShot(0, lambda: zona.ensureWidgetVisible(self._confirmar, 0, 8))

    def _desinstalar_ya(self) -> None:
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        from taskbar.gestor import gestor
        gestor().desactivar()            # devolver la barra de Windows antes de nada
        self._sistema.desinstalar()      # quita arranque y accesos; borra carpetas al cerrarse
        QTimer.singleShot(300, QApplication.instance().quit)

    def _refrescar(self, clave: str) -> None:
        if clave == "arrancar_con_windows":
            activo = bool(ajustes.servicio().get("arrancar_con_windows"))
            if self._fila.interruptor.activo() != activo:
                self._fila.interruptor.set_activo(activo, animar=True)

    def _crear_acceso(self) -> None:
        ok = self._sistema.acceso_escritorio()
        if ok:
            from services import almacen
            almacen.guardar("acceso_escritorio", self._sistema.ubicacion())
        self._estado.setText("Acceso directo creado en el escritorio." if ok else
                             "No se pudo crear el acceso directo (mira registro.log).")


class PaginaAjustes(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        nav = QVBoxLayout()
        nav.setSpacing(4)
        self._secciones: dict[str, _Seccion] = {}
        for clave, nombre, glifo in SECCIONES:
            s = _Seccion(clave, nombre, glifo)
            s.setFixedWidth(118)
            s.pulsado.connect(self.mostrar)
            nav.addWidget(s)
            self._secciones[clave] = s
        nav.addStretch(1)
        lay.addLayout(nav)
        lay.addWidget(Separador(vertical=True))

        self._pila = QStackedLayout()
        self._paginas: dict[str, QWidget] = {}
        for clave, contenido in (("estilo", SeccionEstilo()), ("apartados", SeccionApartados()),
                                 ("widgets", SeccionWidgets()), ("barra", SeccionBarra()),
                                 ("sistema", SeccionSistema())):
            zona = QScrollArea()
            zona.setWidgetResizable(True)
            zona.setStyleSheet(estilos.DESPLAZABLE)
            zona.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            zona.setWidget(contenido)
            self._pila.addWidget(zona)
            self._paginas[clave] = zona
        contenedor = QWidget()
        contenedor.setLayout(self._pila)
        lay.addWidget(contenedor, 1)
        self.mostrar("estilo")

    def mostrar(self, clave: str) -> None:
        for c, s in self._secciones.items():
            s.activa = c == clave
            s.update()
        self._pila.setCurrentWidget(self._paginas[clave])
