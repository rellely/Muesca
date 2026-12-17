"""
Valores fijos de la aplicación (no hay pantalla de ajustes).

Todas las medidas están en píxeles lógicos: Qt las escala solo según el
DPI de cada monitor. Para cambiar el aspecto, edita estos valores.
"""

# --- Identidad --------------------------------------------------------------
NOMBRE_APP = "Muesca"          # nombre provisional; se cambia solo aquí
VERSION = "0.2"

# --- Forma del notch -------------------------------------------------------
# Cerrado (pastilla)
PASTILLA_ALTO = 32
PASTILLA_ANCHO_MIN = 190
PASTILLA_RADIO = 15            # esquinas de abajo (muy redondeadas)
PASTILLA_PADDING = 16          # margen interior izquierdo/derecho
PASTILLA_HUECO_CENTRAL = 36    # espacio libre en el centro (estética "cámara")

# Abierto (tarjeta). La altura depende de la pestaña.
TARJETA_ANCHO = 560
ALTO_INICIO = 196
ALTO_WIDGETS = 290
ALTO_RECORDATORIOS = 290
ALTO_CONTROLES = 258
ALTO_MICROFONO = 252
ALTO_NOTIFICACIONES = 300
ALTO_AJUSTES = 330
ALTO_PORTAPAPELES = 300
ALTO_BANDEJA = 290
ALTO_AVISO = 176
TARJETA_ALTO_MAX = max(ALTO_INICIO, ALTO_CONTROLES, ALTO_MICROFONO, ALTO_NOTIFICACIONES, ALTO_AJUSTES,
                       ALTO_WIDGETS, ALTO_RECORDATORIOS,
                       ALTO_PORTAPAPELES, ALTO_BANDEJA, ALTO_AVISO)
ANIM_ALTO_MS = 260              # cambio de altura al cambiar de pestaña
TARJETA_RADIO = 30
TARJETA_MARGEN = 22            # margen interior del contenido

# Forma: "notch" (colgando del borde, con orejas) o "isla" (isla dinámica:
# pastilla flotante separada ISLA_MARGEN píxeles del borde). Se elige en Configuración.
FORMA = "notch"
ISLA_MARGEN = 4            # separación de la isla cerrada
ISLA_MARGEN_ABIERTA = 4    # separación de la isla abierta
ANIM_FORMA_MS = 460        # animación al cambiar entre notch e isla

# Barra de tareas de Muesca (sustituye a la de Windows). También en Configuración.
BARRA_TAREAS = False
ARRANCAR_CON_WINDOWS = True  # abrir Muesca al iniciar sesión (también en Configuración > Sistema)
BARRA_FORMA = "isla"
BARRA_MOSTRAR_MS = 480     # la barra de tareas sale subiendo con un pequeño rebote
BARRA_ESCONDER_MS = 380    # y se esconde cogiendo impulso hacia arriba antes de bajar
BARRA_REBOTE = 1.1       # "isla" (flotando) o "unida" (pegada al borde de abajo, como el notch)

# Con una ventana maximizada el notch se reduce a una barrita (se abre con un clic);
# en pantalla completa se esconde del todo.
BARRA_CON_MAXIMIZADA = True
OCULTAR_EN_PANTALLA_COMPLETA = True
BARRA_ANCHO = 72
BARRA_ALTO = 5
BARRA_Y = 4                # separación de la barrita respecto al borde
BARRA_COLOR = (232, 232, 237, 200)
BARRA_BORDE = (0, 0, 0, 120)
ANIM_BARRA_MS = 320
BARRA_VOLVER_MS = 4000     # con la pastilla desplegada desde la barrita: vuelve a barrita tras 4 s sin ratón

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
# "auto": desenfoque en tiempo real de lo que hay detrás (si se puede); si no, negro.
# "solido": negro sólido. Úsalo si quieres que el notch salga en capturas y
#           grabaciones (el desenfoque obliga a excluirlo de ellas).
MODO_FONDO = "solido"   # predeterminado: negro. Pon "auto" para el cristal desenfocado

FPS_CRISTAL_CERRADO = 15       # capturas por segundo con el notch cerrado
FPS_CRISTAL_ABIERTO = 30       # ... abierto o animándose
DESENFOQUE_FACTOR = 10         # más alto = más desenfocado
# Capa oscura sobre el desenfoque para que el texto blanco se lea bien (RGBA).
CRISTAL_CAPA = (12, 12, 14, 150)
FONDO_SOLIDO = (0, 0, 0, 255)
# Brillo sutil del contorno (RGBA).
CONTORNO = (255, 255, 255, 26)

# Motor de dibujo de letras en Windows:
#   "freetype": igual que en Linux (más gruesas y suaves, como en las capturas de prueba)
#   "windows":  el de Windows (DirectWrite: más finas, ajustadas a los píxeles)
MOTOR_LETRAS = "freetype"

# Letra un grado más gruesa (estilo iPhone): normal -> media, media -> seminegrita...
LETRA_MAS_GRUESA = True

# --- Colores y tipografía -----------------------------------------------------
TEXTO = (255, 255, 255, 255)
TEXTO_SECUNDARIO = (255, 255, 255, 150)
SEPARADOR = (58, 58, 62, 255)        # gris oscuro, 1 px
VERDE = (48, 209, 88, 255)
ROJO = (255, 69, 58, 255)
NARANJA = (255, 159, 10, 255)
ROSA = (255, 55, 95, 255)

# --- Widgets ---------------------------------------------------------------------
# Clima (Open-Meteo): ubicación fija
CLIMA_CIUDAD = "Madrid"
CLIMA_LATITUD = 40.4168
CLIMA_LONGITUD = -3.7038

# Reloj mundial: (nombre, zona horaria IANA)
RELOJ_MUNDIAL = [
    ("Nueva York", "America/New_York"),
    ("Londres", "Europe/London"),
    ("Tokio", "Asia/Tokyo"),
    ("Ciudad de México", "America/Mexico_City"),
    ("Buenos Aires", "America/Argentina/Buenos_Aires"),
    ("Sídney", "Australia/Sydney"),
]

# Portapapeles: elementos sin fijar que se guardan (los fijados no cuentan)
PORTAPAPELES_MAX = 60

# Segundos que se ve una notificación de Windows en el notch
NOTIFICACION_MS = 6000

# Modo noche propio: 0 = nada, 1 = muy cálido
MODO_NOCHE_INTENSIDAD = 0.6

# Temporizador: duraciones rápidas en minutos
TEMPORIZADOR_RAPIDOS = [1, 5, 10, 15, 25, 60]

# --- Servicios ------------------------------------------------------------------
INTERVALO_BATERIA_MS = 30_000
INTERVALO_ENCIMA_MS = 2_000    # reafirma "siempre encima" por si otra ventana se lo quita
