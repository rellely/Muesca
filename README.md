# Muesca

Notch superior y barra de tareas inferior para Windows 10/11, con el mismo
estilo visual. Python 3 + PySide6. *(«Muesca» es un nombre provisional: se
cambia en `config.py`, en `NOMBRE_APP`).*

No tiene pantalla de ajustes: todos los valores fijos están en `config.py`.

| Cerrado | Abierto |
|---|---|
| ![](docs/fase1-cerrado.png) | ![](docs/fase1-abierto.png) |

## Estructura

```
main.py              punto de entrada (una sola instancia, registro de errores)
config.py            valores fijos: medidas, colores, tiempos
notch/               ventana del notch: forma, pastilla, tarjeta, animación
taskbar/             barra de tareas (fase 6)
widgets/             piezas visuales comunes: fuentes, iconos, separador
services/            acceso al sistema: Win32, cristal Acrylic, batería
```

## Instalación y uso (Windows)

1. Instala Python una sola vez (tecla Windows → escribe `cmd` → Enter):

```bash
winget install Python.Python.3.12
```

2. Descarga el proyecto en ZIP y descomprímelo donde quieras.
3. **Doble clic en `Muesca.pyw`.** La primera vez instala las librerías
   (1-3 minutos, con una ventanita de progreso); después abre el notch al momento.
   `Muesca (demo).pyw` hace lo mismo pero enciende y apaga los indicadores.

Para salir: **clic derecho en el notch → Salir**. Registros:
`%LOCALAPPDATA%\Muesca\registro.log`, y en la carpeta del proyecto
`instalacion.log` y `errores.log`.

> **Cristal:** el desenfoque lo hace la propia app (el Acrylic de Windows no
> admite formas que no sean rectángulos). Para ello el notch se excluye de las
> capturas: **no sale en capturas de pantalla, grabaciones ni al compartir
> pantalla**. Si lo necesitas visible, pon `MODO_FONDO = "solido"` en `config.py`.

> **Música y Control inteligente de aplicaciones:** la música se lee con la
> API de Windows directamente (ctypes), sin los paquetes `winrt`/`winsdk`,
> porque Windows 11 bloquea su archivo `.pyd` sin firmar.

> **Controles rápidos:** el *modo noche* y la *concentración* son propios de
> Muesca (la «Luz nocturna» y el «No molestar» de Windows no tienen API
> pública). El modo noche es un filtro cálido que se quita al salir; la
> concentración oculta las notificaciones en el notch y silencia los avisos.

> El `.exe` que compila GitHub Actions lo bloquea el *Control inteligente de
> aplicaciones* de Windows 11 por no estar firmado. Se resolverá en la fase 10.

## Valores fijos que quizá quieras cambiar (`config.py`)

- `CLIMA_CIUDAD`, `CLIMA_LATITUD`, `CLIMA_LONGITUD`: ubicación del clima.
- `RELOJ_MUNDIAL`: ciudades del reloj mundial.
- `TEMPORIZADOR_RAPIDOS`: duraciones rápidas del temporizador.

Los datos (tareas, recordatorios, widgets fijados) se guardan en
`%LOCALAPPDATA%\Muesca\*.json`.

## Estado por fases

- [x] 1. Notch base con estilo, cristal y animaciones
- [x] 2. Música (sin letras de canciones)
- [x] 3. Widgets y recordatorios
- [x] 4. Portapapeles y bandeja de archivos
- [ ] 5. Controles rápidos, micrófono y notificaciones
- [ ] 6. Barra de tareas
- [ ] 7. Modo juego
- [ ] 8. Móvil (envío de archivos y PC Deck)
- [ ] 9. Extras: cajón web, agentes de IA, streams y OBS
- [ ] 10. Empaquetado .exe y arranque con Windows
