"""Rutas de configuración y registros de Atalaya."""

import shutil
from pathlib import Path

from platformdirs import user_config_dir, user_log_dir

APP_NAME = "Atalaya"
LEGACY_APP_NAME = "PyDesktop"
PREFS_FILENAME = "prefs.json"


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


def migrate_legacy_prefs() -> bool:
    """Copia el prefs.json de cuando la app se llamaba PyDesktop.

    Solo actúa si todavía no existe el archivo nuevo, así que es seguro llamarla en cada
    arranque. La carpeta antigua no se toca. Devuelve True si ha copiado algo.
    """
    legacy_prefs = Path(user_config_dir(LEGACY_APP_NAME, appauthor=False)) / PREFS_FILENAME
    new_prefs = Path(user_config_dir(APP_NAME, appauthor=False)) / PREFS_FILENAME
    if new_prefs.exists() or not legacy_prefs.is_file():
        return False
    new_prefs.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(legacy_prefs, new_prefs)
    return True
