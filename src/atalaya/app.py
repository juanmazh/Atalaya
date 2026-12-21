"""Arranque y ventana inicial de Atalaya."""

import argparse
import logging
import sys
from functools import partial

import httpx
from PySide6.QtCore import QCoreApplication, QEvent, Qt, QThreadPool
from PySide6.QtGui import QIcon, QKeySequence, QScreen, QShortcut
from PySide6.QtWidgets import QApplication, QDialog, QMainWindow

from .config import Prefs, Settings, load_prefs, save_prefs
from .core import autostart
from .core.autostart import WindowsRunRegistry
from .core.http import create_http_client
from .core.identity import APP_NAME, ORGANIZATION, app_version, icon_path, set_windows_app_id
from .core.logging_setup import setup_logging
from .core.paths import migrate_legacy_prefs
from .core.secrets import KeyringSecretStore, SecretStore
from .ui.main_window import MainWindow
from .ui.settings.first_run import FirstRunWizard
from .ui.settings.screens import available_screens
from .ui.settings.settings_dialog import copy_prefs_into
from .ui.theme.qss import build_stylesheet

LOGGER = logging.getLogger(__name__)
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 800
MULTIPLICATION_SIGN = "\u00d7"
SHUTDOWN_TIMEOUT_MS = 15_000


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Analiza los argumentos de la línea de comandos."""
    parser = argparse.ArgumentParser(description="Atalaya")
    parser.add_argument("--version", action="version", version=f"Atalaya {app_version()}")
    parser.add_argument("--windowed", action="store_true", help="Abre una ventana normal")
    parser.add_argument("--screen", type=int, metavar="N", help="Elige la pantalla por índice")
    parser.add_argument(
        "--first-run",
        action="store_true",
        help="Vuelve a mostrar el asistente de primer arranque",
    )
    parser.add_argument(
        "--list-screens",
        action="store_true",
        help="Lista las pantallas disponibles",
    )
    return parser.parse_args(argv)


def _run_first_run_wizard(
    prefs: Prefs, http: httpx.Client, secret_store: SecretStore, env_key: str | None
) -> None:
    """Muestra el asistente; saltarlo también lo da por hecho para no repetirlo."""
    wizard = FirstRunWizard(
        prefs, http=http, secret_store=secret_store, env_key=env_key, screens=available_screens
    )
    if wizard.exec() == QDialog.DialogCode.Accepted:
        try:
            wizard.commit_secrets()
        except Exception:
            LOGGER.warning("No se pudo guardar la clave de YouTube en el llavero", exc_info=True)
        copy_prefs_into(prefs, wizard.result_prefs())
    prefs.ui.first_run_done = True
    save_prefs(prefs)


def _toggle_full_screen(window: QMainWindow) -> None:
    if window.isFullScreen():
        window.showNormal()
    else:
        window.showFullScreen()


def _install_shortcuts(window: MainWindow) -> None:
    fullscreen_shortcut = QShortcut(QKeySequence("F11"), window)
    quit_shortcut = QShortcut(QKeySequence("Ctrl+Q"), window)
    settings_shortcut = QShortcut(QKeySequence("Ctrl+,"), window)
    fullscreen_shortcut.activated.connect(partial(_toggle_full_screen, window))
    quit_shortcut.activated.connect(window.close)
    settings_shortcut.activated.connect(window.open_settings)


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
    if sys.stdout is None:  # el .exe sin consola no tiene salida estándar
        return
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
    set_windows_app_id()
    application = QApplication([sys.argv[0]])
    application.setApplicationName(APP_NAME)
    application.setApplicationDisplayName(APP_NAME)
    application.setOrganizationName(ORGANIZATION)
    application.setApplicationVersion(app_version())
    application.setWindowIcon(QIcon(str(icon_path())))
    prefs = load_prefs()

    if arguments.list_screens:
        _write_screens(application)
        return 0

    settings = Settings()
    secret_store = KeyringSecretStore()
    registry = WindowsRunRegistry() if autostart.is_supported() else None
    application.setStyleSheet(build_stylesheet(prefs.ui.ui_scale))
    with create_http_client() as http:
        if arguments.first_run or not prefs.ui.first_run_done:
            _run_first_run_wizard(prefs, http, secret_store, settings.youtube_api_key)
            application.setStyleSheet(build_stylesheet(prefs.ui.ui_scale))
        screen = _select_screen(application, arguments.screen, prefs.ui.screen_index)
        window = MainWindow(
            prefs,
            settings,
            http,
            partial(save_prefs, prefs),
            secret_store=secret_store,
            registry=registry,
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
