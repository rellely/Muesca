"""
Valores fijos de la aplicación (no hay pantalla de ajustes).

Todas las medidas están en píxeles lógicos: Qt las escala solo según el
DPI de cada monitor. Para cambiar el aspecto, edita estos valores.
"""

# --- Identidad --------------------------------------------------------------
NOMBRE_APP = "Muesca"          # nombre provisional; se cambia solo aquí

# --- Forma del notch -------------------------------------------------------
# Cerrado (pastilla)
PASTILLA_ALTO = 32
PASTILLA_ANCHO_MIN = 190
PASTILLA_RADIO = 15            # esquinas de abajo (muy redondeadas)
PASTILLA_PADDING = 16          # margen interior izquierdo/derecho
PASTILLA_HUECO_CENTRAL = 36    # espacio libre en el centro (estética "cámara")

# Abierto (tarjeta)
TARJETA_ANCHO = 480
TARJETA_ALTO = 166
TARJETA_RADIO = 30
TARJETA_MARGEN = 22            # margen interior del contenido

# "Orejas": curvas cóncavas de las esquinas de arriba, que se funden con
# el borde superior de la pantalla (como en un MacBook).
OREJA = 9

# --- Animación --------------------------------------------------------------
ANIM_ABRIR_MS = 320            # crecer con rebote (curva OutBack)
ANIM_REBOTE = 1.2              # "overshoot" de OutBack: 1.70 es el de Qt; menos = rebote más suave
ANIM_CERRAR_MS = 220           # encoger sin rebote (OutCubic)
ANIM_ANCHO_MS = 220            # cambio de ancho de la pastilla al aparecer indicadores

RETARDO_ABRIR_MS = 120         # evita aperturas al pasar el ratón hacia las pestañas del navegador
RETARDO_CERRAR_MS = 280        # evita cierres por salir un instante
SONDEO_RATON_MS = 30           # frecuencia de comprobación de la posición del ratón

# --- Fondo / cristal ----------------------------------------------------------
# "auto": intenta Acrylic (desenfoque en tiempo real) y si falla usa negro sólido.
# "solido": fuerza negro sólido (bordes perfectamente suavizados).
MODO_FONDO = "auto"

# Color que Windows mezcla con el desenfoque Acrylic, formato 0xAABBGGRR.
ACRYLIC_TINTE = 0x55000000
# Capa oscura que pintamos encima del cristal para que el texto blanco se lea bien (RGBA).
CRISTAL_CAPA = (10, 10, 12, 120)
FONDO_SOLIDO = (0, 0, 0, 255)
# Brillo sutil del contorno (RGBA): disimula el borde del cristal.
CONTORNO = (255, 255, 255, 26)

# --- Colores y tipografía -----------------------------------------------------
TEXTO = (255, 255, 255, 255)
TEXTO_SECUNDARIO = (255, 255, 255, 150)
SEPARADOR = (58, 58, 62, 255)        # gris oscuro, 1 px
VERDE = (48, 209, 88, 255)
ROJO = (255, 69, 58, 255)
NARANJA = (255, 159, 10, 255)
ROSA = (255, 55, 95, 255)

# --- Servicios ------------------------------------------------------------------
INTERVALO_BATERIA_MS = 30_000
INTERVALO_ENCIMA_MS = 2_000    # reafirma "siempre encima" por si otra ventana se lo quita
