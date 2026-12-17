"""
Punto de entrada.

Uso:
    python main.py          # arranca el notch
    python main.py --demo   # además, enciende/apaga indicadores para probar
"""
import argparse
import logging
import os
import sys

from PySide6.QtCore import QDir, QLockFile
from PySide6.QtWidgets import QApplication

import config
from services.rutas import carpeta_datos
from widgets import fuentes


def _manejadores() -> list[logging.Handler]:
    manejadores: list[logging.Handler] = [
        logging.FileHandler(carpeta_datos() / "registro.log", encoding="utf-8")]
    # En el .exe sin consola sys.stderr es None: solo se registra en archivo
    if sys.stderr is not None:
        manejadores.append(logging.StreamHandler())
    return manejadores


_archivo_fallos = None


def _registrar_fallos_graves() -> None:
    """Si Python o Qt se cierran de golpe, faulthandler escribe dónde en fallos.log."""
    global _archivo_fallos
    import faulthandler
    _archivo_fallos = open(carpeta_datos() / "fallos.log", "a", encoding="utf-8")
    faulthandler.enable(_archivo_fallos)


def _configurar_registro() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=_manejadores(),
    )

    # Que un error inesperado quede en el registro en vez de perderse
    def _excepcion(tipo, valor, tb):
        logging.getLogger("main").critical("Error no controlado", exc_info=(tipo, valor, tb))
    sys.excepthook = _excepcion


def main() -> int:
    parser = argparse.ArgumentParser(description=config.NOMBRE_APP)
    parser.add_argument("--demo", action="store_true", help="prueba de indicadores")
    args = parser.parse_args()

    _configurar_registro()
    _registrar_fallos_graves()
    from services import ajustes
    ajustes.aplicar_a_config()  # lo elegido en el menú de configuración manda sobre config.py
    if sys.platform == "win32" and config.MOTOR_LETRAS == "freetype" and "QT_QPA_PLATFORM" not in os.environ:
        # Mismo motor de letras que en Linux (opción del complemento de Windows de Qt)
        os.environ["QT_QPA_PLATFORM"] = "windows:fontengine=freetype"
    logging.info("Arrancando %s %s con Python %s (%s)", config.NOMBRE_APP, config.VERSION,
                 sys.version.split()[0], sys.executable)
    from services import integracion
    integracion.fijar_identidad()  # nombre e icono propios en Windows (no "Python")
    app = QApplication(sys.argv)
    app.setApplicationName(config.NOMBRE_APP)
    if integracion.ICONO.exists():
        from PySide6.QtGui import QIcon
        app.setWindowIcon(QIcon(str(integracion.ICONO)))
    app.setQuitOnLastWindowClosed(False)

    # Una sola instancia: si ya hay un notch abierto, salir sin hacer nada
    bloqueo = QLockFile(QDir.temp().filePath(f"{config.NOMBRE_APP}.lock"))
    if not bloqueo.tryLock(100):
        logging.info("Ya hay una instancia en marcha")
        return 0
    from services import reinicio
    reinicio.registrar_bloqueo(bloqueo)

    fuentes.inicializar()
    from notch.ventana import VentanaNotch  # tras inicializar las fuentes
    notch = VentanaNotch(demo=args.demo)
    notch.show()
    from widgets import escritorio
    escritorio.gestor().restaurar()  # widgets fijados al escritorio

    # Barra de tareas (fase 6), según Configuración > Barra de tareas
    from services import ajustes
    from taskbar.gestor import gestor as gestor_barra
    barra = gestor_barra()
    abrir_controles = lambda: notch.abrir_pestana("controles")  # noqa: E731

    def abrir_ajustes_barra() -> None:
        from notch.pagina_ajustes import PaginaAjustes
        pagina = notch.tarjeta.findChild(PaginaAjustes)
        if pagina is not None:
            pagina.mostrar("barra")
        notch.abrir_pestana("ajustes")

    def aplicar_barra(clave: str = "barra_tareas") -> None:
        if clave != "barra_tareas":
            return
        if ajustes.servicio().get("barra_tareas"):
            barra.activar(abrir_controles, abrir_ajustes_barra)
        else:
            barra.desactivar()
    ajustes.servicio().cambiado.connect(aplicar_barra)
    barra.desactivada_por_emergencia.connect(lambda: ajustes.servicio().poner("barra_tareas", False))
    aplicar_barra()

    # Fase 10: arranque con Windows y acceso en el menú Inicio (en segundo plano)
    if ajustes.servicio().get("arrancar_con_windows") and integracion.apagado_en_windows():
        ajustes.servicio().poner("arrancar_con_windows", False)  # lo apagaste en Windows: se respeta
    integracion.poner_al_dia(bool(ajustes.servicio().get("arrancar_con_windows")))
    ajustes.servicio().cambiado.connect(
        lambda clave: integracion.poner_arranque(bool(ajustes.servicio().get(clave)))
        if clave == "arrancar_con_windows" else None)
    return app.exec()


if __name__ == "__main__":
    # Modos auxiliares de la barra de tareas (sobre todo para el .exe empaquetado)
    if len(sys.argv) > 1 and sys.argv[1] == "--vigilante":
        from taskbar import vigilante
        vigilante.main(sys.argv[2:])
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "--restaurar-barra":   # al iniciar sesión (RunOnce)
        import restaurar_barra
        restaurar_barra.al_iniciar_sesion()
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "--emergencia-barra":  # "Restaurar barra de Windows.cmd"
        import restaurar_barra
        restaurar_barra.main()
        sys.exit(0)
    sys.exit(main())
