"""Rutas de configuración y registros de PyDesktop."""

from pathlib import Path

from platformdirs import user_config_dir, user_log_dir

APP_NAME = "PyDesktop"


def config_dir() -> Path:
    """Devuelve y crea el directorio de configuración."""
    path = Path(user_config_dir(APP_NAME, appauthor=False))
    path.mkdir(parents=True, exist_ok=True)
    return path


def log_dir() -> Path:
    """Devuelve y crea el directorio de registros."""
    path = Path(user_log_dir(APP_NAME, appauthor=False))
    path.mkdir(parents=True, exist_ok=True)
    return path
