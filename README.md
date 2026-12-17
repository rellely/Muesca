# Muesca

Notch superior y barra de tareas para Windows 10/11, con el mismo estilo.
Python 3 + PySide6, código y diseño propios.
*«Muesca» es un nombre provisional: se cambia en `config.py`, en `NOMBRE_APP`.*

| Cerrado | Inicio |
|---|---|
| ![](docs/cerrado.png) | ![](docs/inicio.png) |
| **Controles** | **Micrófono y llamada** |
| ![](docs/controles.png) | ![](docs/microfono.png) |
| **Widgets** | **Configuración** |
| ![](docs/widgets.png) | ![](docs/ajustes.png) |

**Barra de tareas** (opcional, se activa en Configuración → Barra)

![](docs/barra.png)

## Instalación y uso (Windows)

### Opción 1: Muesca.exe (sin instalar nada)

1. Descarga **[Muesca-windows.zip](https://github.com/rellely/Notch-Y-barra-de-tareas-personalizado/releases/download/ultima/Muesca-windows.zip)**
   y descomprímelo donde quieras (por ejemplo en Documentos).
2. **Doble clic en `Muesca.exe`.** No hace falta Python ni nada más.

Si Windows muestra *«Windows protegió su PC»*, pulsa **Más información →
Ejecutar de todas formas** (sale porque el `.exe` no lleva firma digital).
Si lo bloquea el **Control inteligente de aplicaciones** (Windows 11), ese
aviso no deja ejecutarlo: usa la opción 2.

### Opción 2: desde el código (funciona con el Control inteligente activado)

1. Descarga el proyecto y descomprímelo:
   https://github.com/rellely/Notch-Y-barra-de-tareas-personalizado/archive/refs/heads/main.zip
2. **Doble clic en `Abrir Muesca.cmd`.** Si no tienes Python, instala solo el
   oficial de python.org (firmado, sin pedir permisos); la primera vez instala
   también las librerías (1-3 minutos, con una ventanita de progreso).
   Si ya tienes Python, también vale doble clic en `Muesca.pyw`.

### En los dos casos

Desde el primer arranque, **Muesca se abre sola al iniciar Windows** y
aparece en el **menú Inicio** (búscala por su nombre), con su icono. Se puede
quitar en Configuración → *Sistema* o en Configuración de Windows →
Aplicaciones → Inicio.

- **Salir:** clic derecho en el notch → *Salir de Muesca*.
- **Actualizar:** descarga el ZIP nuevo y abre su `Muesca.exe` (o su
  `Abrir Muesca.cmd`). El arranque con Windows y los accesos directos pasan
  solos a la carpeta nueva (puedes borrar la antigua). Tus ajustes y datos se
  conservan (están en `%LOCALAPPDATA%\Muesca`).
- **Desinstalar:** Configuración (engranaje) → *Sistema* → **Desinstalar
  Muesca**. Quita el arranque con Windows y los accesos directos, devuelve la
  barra de tareas de Windows, se cierra y borra su carpeta y tus datos. Por
  seguridad, solo borra la carpeta si es claramente la de Muesca (nunca
  Descargas, el Escritorio, etc.); si no, te dice que la borres tú. Si usaste
  `Abrir Muesca.cmd` y no quieres Python, desinstálalo en Configuración de
  Windows → Aplicaciones.
- **Si la barra de tareas de Windows no vuelve:** doble clic en
  `Restaurar barra de Windows.cmd` (versión .exe) o en `restaurar_barra.py`
  (versión código).
- **Si algo falla:** mira `%LOCALAPPDATA%\Muesca\registro.log` (y
  `fallos.log` si la app se cierra de golpe).

## Qué hace

El notch es una pastilla arriba en el centro con la hora, la batería y los
indicadores activos (música, temporizador, micrófono, llamada,
concentración). Puede ir **colgando del borde** (como un notch) o
**flotando** (isla dinámica). Al pasar el ratón se abre en una tarjeta con
pestañas:

| Pestaña | Contenido |
|---|---|
| **Inicio** | Reloj y fecha, o la música que suena (Spotify, navegador...): carátula, controles y barra de progreso ondulada (se mueve mientras suena) y arrastrable. Con el notch cerrado, la carátula sale en pequeño junto a la nota musical. Botón **Captura**: copia toda la pantalla al portapapeles. |
| **Controles** | Volumen y brillo (deslizadores verticales), Wi-Fi, Bluetooth, modo noche, enfoque, silenciar y modo de energía. |
| **Micrófono y llamada** | Silenciar (también con **Ctrl+Alt+M** desde cualquier app), contador de llamada con la app que lo usa (Discord, Teams...), nivel de sonido de salida y de micrófono en directo, probar dispositivos y revisar la cámara. |
| **Notificaciones** | Historial de las notificaciones de Windows (además salen un momento en el notch). |
| **Widgets** | Reloj, reloj mundial, clima, tareas, fotos, batería, temporizador y CPU/GPU/RAM. Cada uno se abre en grande y se puede **fijar al escritorio**. |
| **Recordatorios** | Con fecha, hora y repetición. Al vencer, el notch se abre con *Completar* / *Posponer*. |
| **Portapapeles** | Historial de textos, enlaces, imágenes y archivos copiados, con buscador y elementos fijados. Clic para volver a copiar. |
| **Bandeja** | Arrastra archivos al notch para guardarlos y sácalos arrastrando a cualquier carpeta o app. |
| **Configuración** ⚙ | Ver abajo. |

### Según la ventana que estés usando

| Ventana activa (en el monitor del notch) | El notch… |
|---|---|
| Normal, escritorio o ninguna | se ve como siempre y se abre al pasar el ratón |
| **Maximizada** | se reduce a una **barrita** discreta. **1.er clic**: se despliega la pastilla (hora e iconos). **2.º clic**: se abre el notch completo. Sin 2.º clic, vuelve a barrita tras **4 s** sin el ratón encima |
| **Pantalla completa** (vídeo, juego, F11) | **desaparece** hasta que sales de pantalla completa |

Los cambios de estado van animados. El menú Inicio, Alt+Tab o el propio
notch no lo hacen parpadear, y una ventana maximizada en otro monitor no
le afecta.

## Barra de tareas

Sustituye a la de Windows. **Viene apagada**: se enciende en
Configuración (engranaje) → **Barra**.

- **Botón Inicio** (abre el menú Inicio), **apps ancladas** a la barra de
  Windows y **apps abiertas** con su icono. Una app anclada que está abierta
  sale una sola vez (se emparejan como lo hace Windows).
  - Clic: trae la app delante; si ya lo está, la minimiza (con varias
    ventanas, pasa a la siguiente). Clic central: abre otra ventana.
    Clic derecho: lista de ventanas, abrir y cerrar.
  - La app que está delante lleva el fondo resaltado; las demás abiertas,
    una rayita gris debajo.
- **Flecha ^**: abre el menú de iconos ocultos de Windows (Discord,
  OneDrive, Steam...) encima de la flecha.
- **Red** y **volumen** abren los menús de Windows de redes Wi-Fi y de
  sonido. La rueda del ratón sobre ellos cambia el volumen. **Batería**
  (si hay) abre los controles del notch.
- **Pastilla del ancho justo** de lo que contiene; cambia de ancho animada al
  abrir y cerrar apps.
- **Forma**: *Isla* (flotando) o *Unida al borde* (como el notch colgando,
  pero abajo). Usa los **mismos colores** que el notch.
- **Se esconde sola** como la de Windows con «ocultar automáticamente»:

  | Ventana activa | La barra… |
  |---|---|
  | Normal o escritorio | se ve siempre |
  | **Maximizada** | se esconde hacia abajo (animada); sale al llevar el ratón al borde de abajo o al pulsar la tecla Windows |
  | **Pantalla completa** | se esconde; solo sale con la tecla Windows |

  Como en «ocultar automáticamente», no reserva hueco: las ventanas
  maximizadas ocupan toda la pantalla.

### La barra de Windows vuelve siempre

Al activar la de Muesca, la de Windows se oculta y se guarda cómo estaba.
Vuelve tal cual en todos estos casos (probados en Windows):

| Qué pasa | Quién la restaura |
|---|---|
| Cierras Muesca o apagas la barra | Muesca, al momento |
| Cerrar sesión o apagar el PC | Muesca, antes de cerrarse |
| Muesca se cuelga o la matan | un **proceso vigilante** aparte (en menos de 4 s) |
| Matan también al vigilante, se va la luz... | una entrada en *RunOnce* del registro, al volver a iniciar sesión |
| Lo que sea | **`restaurar_barra.py`**: doble clic (si hace falta, reinicia el Explorador) |

## Configuración (engranaje)

Todo lo que elijas se guarda en `%LOCALAPPDATA%\Muesca\ajustes.json`.

- **Estilo**
  - *Forma*: **Colgando** (pegado al borde, con las esquinas curvadas hacia
    él) o **Isla dinámica** (pastilla flotante a 4 px del borde, con las
    cuatro esquinas redondeadas). El cambio entre las dos va animado.
  - *Color* del notch: Cristal (desenfoque en tiempo real), Negro, Grafito,
    Azul noche, Berenjena o Bosque. Se aplica al momento.
  - *Letra*: grosor (Normal / Gruesa) y dibujo (Suave / Windows). Necesita
    reiniciar: aparece el botón **Reiniciar Muesca**.
- **Apartados**: activa o desactiva cada pestaña (Inicio y Configuración
  están siempre). Si desactivas *Portapapeles*, no se guarda lo que copias;
  si desactivas *Bandeja*, no se pueden soltar archivos en el notch.
- **Widgets**: elige qué widgets salen en la pestaña Widgets.
- **Barra**: usar la barra de tareas de Muesca (sí / no) y su forma
  (*Unida al borde* o *Isla*).
- **Sistema**: abrir Muesca al iniciar Windows (activado de serie), crear
  un acceso directo en el escritorio y **desinstalar** Muesca.

Otros valores de partida están en `config.py` (sin pantalla de ajustes):

- `CLIMA_CIUDAD`, `CLIMA_LATITUD`, `CLIMA_LONGITUD`: ubicación del clima.
- `RELOJ_MUNDIAL`: ciudades del reloj mundial.
- `TEMPORIZADOR_RAPIDOS`: duraciones rápidas del temporizador.
- `BARRA_CON_MAXIMIZADA`, `OCULTAR_EN_PANTALLA_COMPLETA`, `BARRA_VOLVER_MS`
  y el tamaño y color de la barrita.
- `ISLA_MARGEN` / `ISLA_MARGEN_ABIERTA`: separación de la isla dinámica.
- `MODO_NOCHE_INTENSIDAD`, `NOTIFICACION_MS`, medidas y tiempos de animación.

## Datos y privacidad

Todo se queda en tu PC, en `%LOCALAPPDATA%\Muesca`:

- `*.json`: ajustes, tareas, recordatorios, portapapeles, bandeja,
  notificaciones, widgets fijados y clima.
- `venv\`: las librerías de Python (ruta corta a propósito, ver abajo).
- `registro.log` y `fallos.log`: registro de la app.
- `barra_estado.json` (solo mientras la barra de Muesca está activa): cómo
  estaba la barra de Windows, para devolverla igual. Y `vigilante.log`.

Lo único que sale a Internet es la consulta del tiempo a Open-Meteo (con
la ubicación fija de `config.py`). Lo que los gestores de contraseñas
marcan como privado no se guarda en el portapapeles.

## Decisiones técnicas y limitaciones

- **Sin paquetes con código nativo sin firmar.** El *Control inteligente de
  aplicaciones* de Windows 11 bloquea `.pyd`/`.exe` sin firmar (pasó con
  `winrt`). Por eso la música, el audio, las radios y las notificaciones
  usan la API de Windows directamente con `ctypes` (DLL de Windows firmadas
  por Microsoft).
- **Cristal propio.** El Acrylic de Windows solo desenfoca rectángulos, así
  que el desenfoque lo hace la app: captura lo que hay detrás y lo pinta
  recortado a la forma del notch. Efecto secundario: con *Cristal* el notch
  **no sale en capturas, grabaciones ni al compartir pantalla**. Con un color
  sólido, sí.
- **Modo noche y enfoque propios.** La «Luz nocturna» y el «No molestar» de
  Windows no tienen API pública: el modo noche es un filtro cálido (se quita
  al salir) y el enfoque oculta las notificaciones en el notch y silencia
  los avisos.
- **Librerías en `%LOCALAPPDATA%\Muesca\venv`.** Windows limita las rutas a
  260 caracteres y la carpeta del ZIP dentro de Descargas lo superaba.
- **Tipografía Inter incluida** (`assets/fuentes`, licencia SIL OFL), dibujada
  con FreeType para que se vea igual en cualquier equipo.
- **Barra de tareas sin código nativo**: ocultar la de Windows, apps abiertas,
  accesos directos, iconos (sin la flecha de acceso directo) y el menú de
  iconos ocultos usan la API de Windows (incluida UI Automation) con
  `ctypes`. Los iconos de la bandeja de otras apps no se pueden leer de forma
  fiable, por eso la flecha **^** abre el menú del propio Windows.
  Limitaciones: la barra va solo en el monitor principal, y el orden de las
  apps ancladas es el de cuando se anclaron (Windows no expone el orden exacto).
- **`.exe` sin firma (fase 10).** `Muesca.exe` se compila con PyInstaller en
  GitHub Actions (se prueba que arranque, que se ponga a arrancar con Windows
  y que el vigilante devuelva la barra de Windows) y se publica en *Releases*.
  No lleva firma digital (un certificado cuesta unos 200-400 €/año): Windows
  avisa la primera vez y el *Control inteligente de aplicaciones* lo bloquea.
  Para ese caso está la opción del código fuente: `Abrir Muesca.cmd` instala
  el Python oficial, que va firmado, y el arranque con Windows y los accesos
  directos abren `Muesca.pyw` con él.

## Estructura

```
Abrir Muesca.cmd     doble clic: instala Python si falta y abre Muesca.pyw
Muesca.pyw           lanzador (instala librerías y abre la app)
main.py              punto de entrada (una sola instancia, registro de errores)
restaurar_barra.py   emergencia: devuelve la barra de tareas de Windows
assets/muesca.ico    icono de la app
config.py            valores de partida: medidas, colores, tiempos, ciudades
notch/               ventana del notch, forma, pastilla, tarjeta y sus páginas
widgets/             piezas visuales: mosaicos, botones, deslizadores, iconos...
services/            acceso al sistema: audio, música, radios, notificaciones,
                     portapapeles, cristal, ajustes...
assets/fuentes/      tipografía Inter
taskbar/             barra de tareas: ventana, botones, apps, vigilante...
diag/                pruebas que se ejecutan en Windows con GitHub Actions
```

## Estado por fases

- [x] 1. Notch base con estilo, cristal y animaciones
- [x] 2. Música (sin letras de canciones, por decisión propia)
- [x] 3. Widgets y recordatorios
- [x] 4. Portapapeles y bandeja de archivos
- [x] 5. Controles rápidos, micrófono y notificaciones
- [x] Extra: menú de configuración (forma, color, letra, apartados y widgets)
- [x] Extra: barrita con ventanas maximizadas y escondido en pantalla completa
- [x] 6. Barra de tareas (con forma isla/unida, autoocultar y restauración segura)
- ~~7. Modo juego~~ (omitida)
- ~~8. Móvil (envío de archivos y PC Deck)~~ (omitida)
- ~~9. Extras: cajón web, agentes de IA, streams y OBS~~ (omitida)
- [x] 10. Muesca.exe, arranque con Windows, menú Inicio e icono


Este código es libre por completo pero a poder ser si se modifica este código mostrar los créditos, muchas gracias.
