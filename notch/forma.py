r"""
Geometría del notch, compartida con la barra de tareas (fase 6).

Forma: un cuerpo rectangular pegado al borde superior con
  - esquinas de ABAJO muy redondeadas (arcos de radio `radio`), y
  - esquinas de ARRIBA "en oreja": curvas cóncavas que se abren hacia el
    borde de la pantalla, de modo que el notch parece salir de él.

    ___                             ___      <- borde superior de la pantalla
       \_                         _/          (orejas cóncavas)
        |                         |
        |                         |
         \_______________________/           <- esquinas de abajo redondeadas
"""
from PySide6.QtCore import QRectF
from PySide6.QtGui import QPainterPath


def _anadir_lateral_y_fondo(path: QPainterPath, cuerpo: QRectF, radio: float, oreja: float) -> None:
    """Lado izquierdo, fondo y lado derecho (común a relleno y contorno)."""
    x0, x1 = cuerpo.left(), cuerpo.right()
    alto = cuerpo.bottom()
    # El radio no puede superar lo que cabe por debajo de la oreja ni la mitad del ancho
    r = max(0.0, min(radio, alto - oreja, cuerpo.width() / 2))
    # Oreja izquierda: de la línea superior hacia abajo, curvándose hacia dentro
    path.quadTo(x0, 0, x0, oreja)
    path.lineTo(x0, alto - r)
    path.arcTo(QRectF(x0, alto - 2 * r, 2 * r, 2 * r), 180, 90)
    path.lineTo(x1 - r, alto)
    path.arcTo(QRectF(x1 - 2 * r, alto - 2 * r, 2 * r, 2 * r), 270, 90)
    path.lineTo(x1, oreja)
    # Oreja derecha
    path.quadTo(x1, 0, x1 + oreja, 0)


def construir_forma(cuerpo: QRectF, radio: float, oreja: float, isla: bool = False) -> QPainterPath:
    """
    Contorno cerrado (para rellenar y para la región de la ventana).
    Con isla=True: "isla dinámica", un rectángulo flotante con las cuatro
    esquinas redondeadas y sin orejas.
    """
    if isla:
        return _isla(cuerpo, radio)
    path = QPainterPath()
    path.moveTo(cuerpo.left() - oreja, 0)
    _anadir_lateral_y_fondo(path, cuerpo, radio, oreja)
    path.closeSubpath()  # cierra por el borde superior de la pantalla
    return path


def construir_contorno(cuerpo: QRectF, radio: float, oreja: float, isla: bool = False) -> QPainterPath:
    """Mismo contorno pero ABIERTO por arriba (para el brillo del borde). En la isla, cerrado."""
    if isla:
        return _isla(cuerpo, radio)
    path = QPainterPath()
    path.moveTo(cuerpo.left() - oreja, 0)
    _anadir_lateral_y_fondo(path, cuerpo, radio, oreja)
    return path


def _isla(cuerpo: QRectF, radio: float) -> QPainterPath:
    r = max(0.0, min(radio, cuerpo.height() / 2, cuerpo.width() / 2))
    path = QPainterPath()
    path.addRoundedRect(cuerpo, r, r)
    return path


def construir_forma_general(cuerpo: QRectF, radio_inf: float, oreja: float, radio_sup: float) -> QPainterPath:
    """
    Forma intermedia para animar el paso entre notch e isla:
    - con radio_sup = 0: notch con orejas de tamaño `oreja` (0 = sin orejas);
    - con radio_sup > 0: rectángulo flotante con esquinas de arriba de radio
      `radio_sup` y de abajo de radio `radio_inf`.
    Con oreja = 0 y radio_sup = 0 ambas coinciden, así la animación no salta.
    """
    if radio_sup <= 0.01:
        return construir_forma(cuerpo, radio_inf, max(0.0, oreja))
    x0, x1, y0, y1 = cuerpo.left(), cuerpo.right(), cuerpo.top(), cuerpo.bottom()
    limite = min(cuerpo.width(), cuerpo.height()) / 2
    rs = min(radio_sup, limite)
    ri = min(radio_inf, limite)
    path = QPainterPath()
    path.moveTo(x0, y0 + rs)
    path.arcTo(QRectF(x0, y0, 2 * rs, 2 * rs), 180, -90)
    path.lineTo(x1 - rs, y0)
    path.arcTo(QRectF(x1 - 2 * rs, y0, 2 * rs, 2 * rs), 90, -90)
    path.lineTo(x1, y1 - ri)
    path.arcTo(QRectF(x1 - 2 * ri, y1 - 2 * ri, 2 * ri, 2 * ri), 0, -90)
    path.lineTo(x0 + ri, y1)
    path.arcTo(QRectF(x0, y1 - 2 * ri, 2 * ri, 2 * ri), 270, -90)
    path.closeSubpath()
    return path
