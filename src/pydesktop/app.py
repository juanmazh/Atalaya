"""Arranque y ventana inicial de PyDesktop."""

import argparse
import logging
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QScreen, QShortcut
from PySide6.QtWidgets import QApplication, QMainWindow

from .config import load_prefs
from .core.logging_setup import setup_logging

LOGGER = logging.getLogger(__name__)
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
MULTIPLICATION_SIGN = "\u00d7"


class _MainWindow(QMainWindow):
    """Ventana vacía inicial con los atajos de la aplicación."""

    def _toggle_full_screen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Analiza los argumentos de la línea de comandos."""
    parser = argparse.ArgumentParser(description="PyDesktop")
    parser.add_argument("--windowed", action="store_true", help="Abre una ventana normal")
    parser.add_argument("--screen", type=int, metavar="N", help="Elige la pantalla por índice")
    parser.add_argument(
        "--list-screens",
        action="store_true",
        help="Lista las pantallas disponibles",
    )
    return parser.parse_args(argv)


def _install_shortcuts(window: QMainWindow) -> None:
    fullscreen_shortcut = QShortcut(QKeySequence("F11"), window)
    quit_shortcut = QShortcut(QKeySequence("Ctrl+Q"), window)
    fullscreen_shortcut.activated.connect(window._toggle_full_screen)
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


def main(argv: list[str] | None = None) -> int:
    """Inicia PyDesktop y devuelve el código de salida de Qt."""
    arguments = parse_args(argv)
    setup_logging()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)

    import PySide6.QtWebEngineWidgets as webengine_widgets

    LOGGER.debug("Qt WebEngine cargado desde %s", webengine_widgets.__name__)
    application = QApplication([sys.argv[0]])
    prefs = load_prefs()

    if arguments.list_screens:
        _write_screens(application)
        return 0

    screen = _select_screen(application, arguments.screen, prefs.ui.screen_index)
    window = _MainWindow()
    window.setWindowTitle("PyDesktop")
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

    return application.exec()
