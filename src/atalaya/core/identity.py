"""Nombre, versión e icono de la aplicación tal y como los ve el sistema."""

import logging
import sys
from importlib.metadata import PackageNotFoundError, version
from importlib.resources import files
from pathlib import Path

from .paths import APP_NAME

LOGGER = logging.getLogger(__name__)
ORGANIZATION = "JuanmaZh"
APP_USER_MODEL_ID = "JuanmaZh.Atalaya"
ICON_SVG = "atalaya.svg"
ICON_ICO = "atalaya.ico"
FALLBACK_VERSION = "0.0.0"


def app_version() -> str:
    """Devuelve la versión instalada; sin metadatos (p. ej. desde el código) usa 0.0.0."""
    try:
        return version("atalaya")
    except PackageNotFoundError:
        return FALLBACK_VERSION


def icon_path() -> Path:
    """Ruta al icono: .ico en Windows (lo pinta el sistema a cualquier tamaño), SVG fuera."""
    name = ICON_ICO if sys.platform == "win32" else ICON_SVG
    return Path(str(files("atalaya.assets").joinpath(name)))


def set_windows_app_id() -> None:
    """Agrupa la ventana en la barra de tareas con su propio icono y no con el de Python."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except (AttributeError, OSError):
        LOGGER.debug("No se pudo fijar el AppUserModelID", exc_info=True)


__all__ = ["APP_NAME", "ORGANIZATION", "app_version", "icon_path", "set_windows_app_id"]
