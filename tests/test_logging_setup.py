"""Pruebas de la configuración de logging de PyDesktop."""

import logging

from pydesktop.core.logging_setup import setup_logging


def test_setup_logging_raises_http_loggers_to_warning() -> None:
    """Evita que los clientes HTTP registren URLs con la API key."""
    setup_logging()

    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING
