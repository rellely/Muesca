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

## Instalación (Windows)

1. Instala Python 3.11 o superior desde python.org (marca «Add python.exe to PATH»).
2. En una terminal, dentro de la carpeta del proyecto:

```bash
python -m venv .venv
```

```bash
.venv\Scripts\activate
```

```bash
pip install -r requirements.txt
```

3. Arranca:

```bash
python main.py
```

Para ver los indicadores de la pastilla encendiéndose y apagándose:

```bash
python main.py --demo
```

Para salir: **clic derecho en el notch → Salir**. El registro está en
`%LOCALAPPDATA%\Muesca\registro.log`.

## Estado por fases

- [x] 1. Notch base con estilo, cristal y animaciones
- [ ] 2. Música
- [ ] 3. Widgets y recordatorios
- [ ] 4. Portapapeles y bandeja de archivos
- [ ] 5. Controles rápidos, micrófono y notificaciones
- [ ] 6. Barra de tareas
- [ ] 7. Modo juego
- [ ] 8. Móvil (envío de archivos y PC Deck)
- [ ] 9. Extras: cajón web, agentes de IA, streams y OBS
- [ ] 10. Empaquetado .exe y arranque con Windows
