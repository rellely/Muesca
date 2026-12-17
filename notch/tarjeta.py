"""
Contenido del notch ABIERTO (tarjeta).

Cabecera: pestañas (Inicio, Widgets, Recordatorios) y, a la derecha, hora
y batería. Debajo, la página elegida. Cada página tiene su altura: al
cambiar de pestaña la tarjeta se estira o encoge con una animación.
Los avisos sustituyen temporalmente a las pestañas.
"""
from datetime import datetime

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QStackedLayout, QVBoxLayout, QWidget

import config
from notch.aviso import PaginaAviso
from notch.pagina_ajustes import PaginaAjustes
from notch.pagina_bandeja import PaginaBandeja
from notch.pagina_controles import PaginaControles
from notch.pagina_microfono import PaginaMicrofono
from notch.pagina_notificaciones import PaginaNotificaciones
from notch.pagina_portapapeles import PaginaPortapapeles
from notch.pagina_recordatorios import PaginaRecordatorios
from notch.pagina_widgets import PaginaWidgets
from notch.seccion_musica import SeccionMusica
from services import ajustes
from services.bateria import EstadoBateria
from services.musica import EstadoMusica
from widgets import fuentes
from widgets.iconos import pintar_bateria, qcolor
from widgets.boton_texto import BotonTexto
from widgets.pestanas import BarraPestanas
from widgets.separador import Separador

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

# (clave, nombre, icono). La clave es la de services/ajustes.APARTADOS para poder ocultarlas.
PESTANAS = [("inicio", "Inicio", "inicio"), ("controles", "Controles", "deslizadores"),
            ("microfono", "Micrófono y llamada", "auriculares"), ("notificaciones", "Notificaciones", "notificacion"),
            ("widgets", "Widgets", "widgets"), ("recordatorios", "Recordatorios", "calendario"),
            ("portapapeles", "Portapapeles", "portapapeles"), ("bandeja", "Bandeja", "carpeta"),
            ("ajustes", "Configuración", "ajustes")]
INDICE = {clave: i for i, (clave, _, _) in enumerate(PESTANAS)}
ALTOS = [config.ALTO_INICIO, config.ALTO_CONTROLES, config.ALTO_MICROFONO, config.ALTO_NOTIFICACIONES,
         config.ALTO_WIDGETS, config.ALTO_RECORDATORIOS, config.ALTO_PORTAPAPELES, config.ALTO_BANDEJA,
         config.ALTO_AJUSTES]
PESTANA_WIDGETS = 4
PESTANA_BANDEJA = 7
PESTANA_AJUSTES = 8   # el engranaje, separado de las demás por una barra
ANCHO_ESTADO = 104   # hueco reservado para la hora y la batería de la cabecera


def fecha_larga(d: datetime) -> str:
    """'martes, 15 de diciembre' sin depender del idioma del sistema."""
    return f"{DIAS[d.weekday()]}, {d.day} de {MESES[d.month - 1]}"


def _etiqueta(texto: str, fuente: QFont, rgba) -> QLabel:
    lbl = QLabel(texto)
    lbl.setFont(fuente)
    r, g, b, a = rgba
    lbl.setStyleSheet(f"color: rgba({r},{g},{b},{a}); background: transparent;")
    return lbl


class BateriaGrande(QWidget):
    """Icono de batería grande con porcentaje y estado."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._estado: EstadoBateria | None = None

    def sizeHint(self):
        return QSize(130, 52)

    def set_estado(self, estado: EstadoBateria | None) -> None:
        self._estado = estado
        self.setVisible(estado is not None)  # en sobremesa no hay batería
        self.update()

    def paintEvent(self, _):
        if self._estado is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        w = self.width()
        pintar_bateria(p, QRectF(w - 36, 8, 36, 17), self._estado.porcentaje, self._estado.cargando)
        p.setFont(fuentes.fuente(20, QFont.Weight.DemiBold, display=True))
        p.setPen(qcolor(config.TEXTO))
        p.drawText(QRectF(0, 0, w - 44, 33),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   f"{self._estado.porcentaje}%")
        p.setFont(fuentes.fuente(12))
        p.setPen(qcolor(config.TEXTO_SECUNDARIO))
        texto = "Cargando" if self._estado.cargando else "Con batería"
        p.drawText(QRectF(0, 33, w, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, texto)
        p.end()


class EstadoMini(QWidget):
    """Hora y batería en pequeño, para la cabecera."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hora = ""
        self._bateria: EstadoBateria | None = None
        self.setFixedHeight(28)

    def set_datos(self, hora: str, bateria: EstadoBateria | None) -> None:
        self._hora, self._bateria = hora, bateria
        self.updateGeometry()
        self.update()

    def _fuente(self) -> QFont:
        return fuentes.fuente(12, QFont.Weight.Medium)

    def sizeHint(self):
        fm = QFontMetricsF(self._fuente())
        w = fm.horizontalAdvance(self._hora)
        if self._bateria is not None:
            w += 10 + 20 + 4 + fm.horizontalAdvance(f"{self._bateria.porcentaje}%")
        return QSize(round(w) + 2, 28)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(self._fuente())
        p.setPen(qcolor(config.TEXTO_SECUNDARIO))
        fm = QFontMetricsF(self._fuente())
        x = float(self.width())
        alto = float(self.height())
        if self._bateria is not None:
            texto = f"{self._bateria.porcentaje}%"
            w = fm.horizontalAdvance(texto)
            p.drawText(QRectF(x - w, 0, w + 1, alto), Qt.AlignmentFlag.AlignVCenter, texto)
            x -= w + 4
            pintar_bateria(p, QRectF(x - 20, alto / 2 - 5, 20, 10), self._bateria.porcentaje,
                           self._bateria.cargando, 0.8)
            x -= 20 + 10
        w = fm.horizontalAdvance(self._hora)
        p.drawText(QRectF(x - w, 0, w + 1, alto), Qt.AlignmentFlag.AlignVCenter, self._hora)
        p.end()


class PaginaInicio(QWidget):
    """Reloj grande si no suena nada; la música si suena algo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pila = QStackedLayout(self)
        reloj = QWidget()
        raiz = QVBoxLayout(reloj)
        raiz.setContentsMargins(4, 0, 4, 0)
        raiz.setSpacing(12)
        cabecera = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(0)
        self.lbl_hora = _etiqueta("--:--", fuentes.fuente(46, QFont.Weight.Light, display=True),
                                  config.TEXTO)
        self.lbl_fecha = _etiqueta("", fuentes.fuente(14), config.TEXTO_SECUNDARIO)
        col.addWidget(self.lbl_hora)
        col.addWidget(self.lbl_fecha)
        cabecera.addLayout(col)
        cabecera.addStretch(1)
        self.bateria = BateriaGrande()
        cabecera.addWidget(self.bateria, 0, Qt.AlignmentFlag.AlignVCenter)
        raiz.addLayout(cabecera)
        raiz.addWidget(Separador())
        raiz.addWidget(_etiqueta("No se está reproduciendo nada.", fuentes.fuente(12.5),
                                 config.TEXTO_SECUNDARIO))
        raiz.addStretch(1)
        self._pila.addWidget(reloj)
        musica = QWidget()
        lay = QVBoxLayout(musica)
        lay.setContentsMargins(0, 0, 0, 0)
        self.musica = SeccionMusica()
        lay.addWidget(self.musica)
        lay.addStretch(1)
        self._pila.addWidget(musica)

    def actualizar(self, ahora: datetime, bateria: EstadoBateria | None) -> None:
        self.lbl_hora.setText(ahora.strftime("%H:%M"))
        self.lbl_fecha.setText(fecha_larga(ahora).capitalize())
        self.bateria.set_estado(bateria)

    def set_musica(self, estado: EstadoMusica | None) -> None:
        if estado is None:
            self._pila.setCurrentIndex(0)
        else:
            self.musica.set_estado(estado)
            self._pila.setCurrentIndex(1)


class TarjetaContenido(QWidget):
    alto_cambiado = Signal(int)
    aviso_terminado = Signal()
    captura_pedida = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        m = config.TARJETA_MARGEN
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(m, 12, m, 16)
        raiz.setSpacing(12)

        # Cabecera: pestañas centradas; hora y batería a la derecha. A la izquierda va un
        # hueco del mismo ancho que la hora, para que las pestañas queden en el centro exacto.
        cab = QHBoxLayout()
        cab.setSpacing(0)
        self.pestanas = BarraPestanas([(n, g) for _, n, g in PESTANAS], separador_antes=PESTANA_AJUSTES)
        self.mini = EstadoMini()
        self.mini.setFixedWidth(ANCHO_ESTADO)
        # A la izquierda: botón de captura de pantalla (solo en Inicio)
        hueco = QWidget()
        hueco.setFixedWidth(ANCHO_ESTADO)
        lay_hueco = QHBoxLayout(hueco)
        lay_hueco.setContentsMargins(0, 0, 0, 0)
        self.b_captura = BotonTexto("Captura", "camara", alto=28)
        self.b_captura.setToolTip("Captura de toda la pantalla al portapapeles")
        self.b_captura.clicked.connect(self.captura_pedida)
        lay_hueco.addWidget(self.b_captura)
        lay_hueco.addStretch(1)
        cab.addWidget(hueco)
        cab.addStretch(1)
        cab.addWidget(self.pestanas)
        cab.addStretch(1)
        cab.addWidget(self.mini)
        raiz.addLayout(cab)

        self._pila = QStackedLayout()
        self.inicio = PaginaInicio()
        self.controles = PaginaControles()
        self.microfono = PaginaMicrofono()
        self.notificaciones = PaginaNotificaciones()
        self.widgets = PaginaWidgets()
        self.recordatorios = PaginaRecordatorios()
        self.portapapeles = PaginaPortapapeles()
        self.bandeja = PaginaBandeja()
        self.ajustes = PaginaAjustes()
        self.aviso = PaginaAviso()
        # El orden debe coincidir con PESTANAS (el aviso va siempre al final)
        for pagina in (self.inicio, self.controles, self.microfono, self.notificaciones, self.widgets,
                       self.recordatorios, self.portapapeles, self.bandeja, self.ajustes, self.aviso):
            self._pila.addWidget(pagina)
        raiz.addLayout(self._pila, 1)
        self.musica = self.inicio.musica  # atajo para conectar los controles

        self._en_aviso = False
        self.pestanas.cambiada.connect(self._al_cambiar_pestana)
        ajustes.servicio().cambiado.connect(self._al_cambiar_ajuste)
        self.widgets.alto_cambiado.connect(self._al_cambiar_alto_widgets)
        self._aplicar_apartados()
        self.aviso.terminado.connect(self.aviso_terminado)

    # ------------------------------------------------------------- pestañas
    def alto_deseado(self) -> int:
        if self._en_aviso:
            return config.ALTO_AVISO
        if self.pestanas.actual == PESTANA_WIDGETS:
            return self.widgets.alto_tarjeta()
        return ALTOS[self.pestanas.actual]

    def _al_cambiar_alto_widgets(self) -> None:
        if self.pestanas.actual == PESTANA_WIDGETS and not self._en_aviso:
            self.alto_cambiado.emit(self.alto_deseado())

    def _al_cambiar_pestana(self, i: int) -> None:
        self.b_captura.setVisible(i == 0 and not self._en_aviso)
        if not self._en_aviso:
            self._pila.setCurrentIndex(i)
            if i == PESTANA_WIDGETS:
                self.widgets.volver()
            self.alto_cambiado.emit(self.alto_deseado())

    def _al_cambiar_ajuste(self, clave: str) -> None:
        if clave == "apartados_ocultos":
            self._aplicar_apartados()

    def _aplicar_apartados(self) -> None:
        """Ocultar las pestañas desactivadas en Configuración > Apartados."""
        srv = ajustes.servicio()
        self.pestanas.set_ocultas({INDICE[c] for c, _, _, _ in ajustes.APARTADOS if not srv.apartado_visible(c)})

    # ---------------------------------------------------------------- avisos
    @property
    def en_aviso(self) -> bool:
        return self._en_aviso

    def mostrar_aviso(self, glifo: str, color: QColor, titulo: str, texto: str, detalle: str,
                      botones) -> None:
        self.aviso.mostrar(glifo, color, titulo, texto, detalle, botones)
        self._en_aviso = True
        self.pestanas.hide()
        self.b_captura.hide()
        self._pila.setCurrentWidget(self.aviso)
        self.alto_cambiado.emit(self.alto_deseado())

    def cerrar_aviso(self) -> None:
        self._en_aviso = False
        self.pestanas.show()
        self.b_captura.setVisible(self.pestanas.actual == 0)
        self._pila.setCurrentIndex(self.pestanas.actual)
        self.alto_cambiado.emit(self.alto_deseado())

    # ------------------------------------------------------------------ datos
    def actualizar(self, ahora: datetime, bateria: EstadoBateria | None) -> None:
        self.inicio.actualizar(ahora, bateria)
        self.mini.set_datos(ahora.strftime("%H:%M"), bateria)

    def set_musica(self, estado: EstadoMusica | None) -> None:
        self.inicio.set_musica(estado)
