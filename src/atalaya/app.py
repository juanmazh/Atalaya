"""Arranque y ventana inicial de Atalaya."""

import argparse
import logging
import sys
from functools import partial

from PySide6.QtCore import QCoreApplication, QEvent, Qt, QThreadPool
from PySide6.QtGui import QKeySequence, QScreen, QShortcut
from PySide6.QtWidgets import QApplication, QMainWindow

from .config import Settings, load_prefs, save_prefs
from .core.http import create_http_client
from .core.logging_setup import setup_logging
from .core.paths import migrate_legacy_prefs
from .ui.main_window import MainWindow
from .ui.theme.qss import build_stylesheet

LOGGER = logging.getLogger(__name__)
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 800
MULTIPLICATION_SIGN = "\u00d7"
SHUTDOWN_TIMEOUT_MS = 15_000


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Analiza los argumentos de la línea de comandos."""
    parser = argparse.ArgumentParser(description="Atalaya")
    parser.add_argument("--windowed", action="store_true", help="Abre una ventana normal")
    parser.add_argument("--screen", type=int, metavar="N", help="Elige la pantalla por índice")
    parser.add_argument(
        "--list-screens",
        action="store_true",
        help="Lista las pantallas disponibles",
    )
    return parser.parse_args(argv)


def _toggle_full_screen(window: QMainWindow) -> None:
    if window.isFullScreen():
        window.showNormal()
    else:
        window.showFullScreen()


def _install_shortcuts(window: QMainWindow) -> None:
    fullscreen_shortcut = QShortcut(QKeySequence("F11"), window)
    quit_shortcut = QShortcut(QKeySequence("Ctrl+Q"), window)
    fullscreen_shortcut.activated.connect(partial(_toggle_full_screen, window))
    quit_shortcut.activated.connect(window.close)


def _select_screen(
    application: QApplication,
    requested_index: int | None,
    preferred_index: int | None,
) -> QScreen:
    screens = application.screens()
    for source, index in (("--screen", requested_index), ("prefs", preferred_index)):
        if index is None:
            continue
        if 0 <= index < len(screens):
            return screens[index]
        LOGGER.warning("La opción %s indica una pantalla inexistente: %d", source, index)

    primary_screen = application.primaryScreen()
    if primary_screen is None:
        raise RuntimeError("No hay ninguna pantalla disponible")
    return primary_screen


def _write_screens(application: QApplication) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    for index, screen in enumerate(application.screens()):
        geometry = screen.geometry()
        width = geometry.width()
        height = geometry.height()
        sys.stdout.write(f"{index}: {screen.name()} ({width}{MULTIPLICATION_SIGN}{height})\n")


def _shutdown(window: QMainWindow) -> None:
    """Destruye la ventana en el hilo de interfaz y drena los workers abiertos.

    Sin este orden el cliente HTTP se cerraría con peticiones en vuelo y el
    reproductor y el socket se destruirían por recuento de referencias.
    """
    window.close()
    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    if not QThreadPool.globalInstance().waitForDone(SHUTDOWN_TIMEOUT_MS):
        LOGGER.warning("Quedaron tareas de red en marcha tras cerrar la ventana")


def main(argv: list[str] | None = None) -> int:
    """Inicia Atalaya y devuelve el código de salida de Qt."""
    arguments = parse_args(argv)
    setup_logging()
    if migrate_legacy_prefs():
        LOGGER.info("Preferencias copiadas desde la carpeta antigua de PyDesktop")
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)

    import PySide6.QtWebEngineWidgets as webengine_widgets

    LOGGER.debug("Qt WebEngine cargado desde %s", webengine_widgets.__name__)
    application = QApplication([sys.argv[0]])
    prefs = load_prefs()

    if arguments.list_screens:
        _write_screens(application)
        return 0

    settings = Settings()
    application.setStyleSheet(build_stylesheet(prefs.ui.ui_scale))
    with create_http_client() as http:
        screen = _select_screen(application, arguments.screen, prefs.ui.screen_index)
        window = MainWindow(
            prefs,
            settings,
            http,
            partial(save_prefs, prefs),
        )
        window.setScreen(screen)
        _install_shortcuts(window)

        if arguments.windowed:
            window.resize(WINDOW_WIDTH, WINDOW_HEIGHT)
            frame = window.frameGeometry()
            frame.moveCenter(screen.availableGeometry().center())
            window.move(frame.topLeft())
            window.show()
        else:
            window.showFullScreen()

        exit_code = application.exec()
        _shutdown(window)
        return exit_code
