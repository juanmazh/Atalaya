"""Configuración del registro de Atalaya."""

import logging
import sys
from logging.handlers import RotatingFileHandler

from .paths import log_dir

LOG_FILENAME = "atalaya.log"
LOG_MAX_BYTES = 1024 * 1024
LOG_BACKUP_COUNT = 3
LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def setup_logging(level: int = logging.INFO) -> None:
    """Configura el registro por consola y en un archivo rotatorio."""
    file_handler = RotatingFileHandler(
        log_dir() / LOG_FILENAME,
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    handlers: list[logging.Handler] = [file_handler]
    if sys.stderr is not None:  # el .exe sin consola no tiene stderr
        handlers.insert(0, logging.StreamHandler())
    logging.basicConfig(
        level=level,
        format=LOG_FORMAT,
        handlers=handlers,
        force=True,
    )
    # httpx registra las URLs completas a nivel INFO y filtraría la API key en el log.
    for logger_name in ("httpx", "httpcore"):
        logging.getLogger(logger_name).setLevel(logging.WARNING)
