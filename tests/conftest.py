"""Configuración común de las pruebas de PyDesktop."""

from pathlib import Path

import pytest
from PySide6 import QtWebEngineWidgets
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

QApplication.setAttribute(
    Qt.ApplicationAttribute.AA_ShareOpenGLContexts,
    hasattr(QtWebEngineWidgets, "QWebEngineView"),
)


@pytest.fixture
def tmp_prefs_path(tmp_path: Path) -> Path:
    """Proporciona una ruta temporal para preferencias."""
    return tmp_path / "prefs.json"
