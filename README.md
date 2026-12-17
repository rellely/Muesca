# Muesca

Notch superior para Windows 10/11 (y, en la fase 6, una barra de tareas con
el mismo estilo). Python 3 + PySide6, código y diseño propios.
*«Muesca» es un nombre provisional: se cambia en `config.py`, en `NOMBRE_APP`.*

| Cerrado | Inicio |
|---|---|
| ![](docs/cerrado.png) | ![](docs/inicio.png) |
| **Controles** | **Micrófono y llamada** |
| ![](docs/controles.png) | ![](docs/microfono.png) |
| **Widgets** | **Configuración** |
| ![](docs/widgets.png) | ![](docs/ajustes.png) |

## Instalación y uso (Windows)

1. Instala Python **una sola vez** (tecla Windows → escribe `cmd` → Enter):

   ```bash
   winget install Python.Python.3.12
   ```

2. Descarga el proyecto y descomprímelo donde quieras:
   https://github.com/rellely/Notch-Y-barra-de-tareas-personalizado/archive/refs/heads/main.zip
3. **Doble clic en `Muesca.pyw`.** La primera vez instala las librerías
   (1-3 minutos, con una ventanita de progreso); después abre el notch al momento.

- **Salir:** clic derecho en el notch → *Salir de Muesca*.
- **Actualizar:** descarga el ZIP nuevo y abre su `Muesca.pyw`. Las librerías
  ya instaladas se reutilizan; solo se instala lo que falte.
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
- **El `.exe`** que compila GitHub Actions lo bloquea el Control inteligente
  por no estar firmado; se resolverá en la fase 10.

## Estructura

```
Muesca.pyw           lanzador con doble clic (instala librerías y abre la app)
main.py              punto de entrada (una sola instancia, registro de errores)
config.py            valores de partida: medidas, colores, tiempos, ciudades
notch/               ventana del notch, forma, pastilla, tarjeta y sus páginas
widgets/             piezas visuales: mosaicos, botones, deslizadores, iconos...
services/            acceso al sistema: audio, música, radios, notificaciones,
                     portapapeles, cristal, ajustes...
assets/fuentes/      tipografía Inter
taskbar/             barra de tareas (fase 6)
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
- [ ] 6. Barra de tareas
- [ ] 7. Modo juego
- [ ] 8. Móvil (envío de archivos y PC Deck)
- [ ] 9. Extras: cajón web, agentes de IA, streams y OBS
- [ ] 10. Empaquetado .exe y arranque con Windows
