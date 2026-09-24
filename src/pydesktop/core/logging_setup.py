"""Configuración del registro de PyDesktop."""

import logging
from logging.handlers import RotatingFileHandler

from .paths import log_dir

LOG_FILENAME = "pydesktop.log"
LOG_MAX_BYTES = 1024 * 1024
LOG_BACKUP_COUNT = 3
LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def setup_logging(level: int = logging.INFO) -> None:
    """Configura el registro por consola y en un archivo rotatorio."""
    console_handler = logging.StreamHandler()
    file_handler = RotatingFileHandler(
        log_dir() / LOG_FILENAME,
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    logging.basicConfig(
        level=level,
        format=LOG_FORMAT,
        handlers=[console_handler, file_handler],
        force=True,
    )
    # httpx registra las URLs completas a nivel INFO y filtraría la API key en el log.
    for logger_name in ("httpx", "httpcore"):
        logging.getLogger(logger_name).setLevel(logging.WARNING)
