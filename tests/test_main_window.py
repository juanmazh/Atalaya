"""Pruebas de la ventana principal de PyDesktop."""

import re

import httpx
from PySide6.QtWidgets import QGridLayout, QWidget
from pytestqt.qtbot import QtBot

from pydesktop.config import Prefs, Settings
from pydesktop.ui.components.card import Card
from pydesktop.ui.main_window import MainWindow
from pydesktop.ui.theme.qss import build_stylesheet


def _persist_prefs() -> None:
    return None


def _mock_response(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, request=request)


def test_main_window_builds_three_cards(qtbot: QtBot) -> None:
    """Construye la ventana con las tres tarjetas de la fase 2."""
    transport = httpx.MockTransport(_mock_response)
    with httpx.Client(transport=transport) as http:
        window = MainWindow(
            Prefs(),
            Settings(_env_file=None),
            http,
            _persist_prefs,
        )
        qtbot.addWidget(window)

        assert len(window.findChildren(Card)) == 3
        assert window.centralWidget() is not None
        root_layout = window.centralWidget().layout()
        assert root_layout is not None
        grid_layout = root_layout.itemAt(0).layout()
        assert isinstance(grid_layout, QGridLayout)
        assert tuple(grid_layout.columnStretch(column) for column in range(3)) == (3, 3, 4)


def test_main_window_has_no_top_bar(qtbot: QtBot) -> None:
    """No incluye la barra superior eliminada."""
    transport = httpx.MockTransport(_mock_response)
    with httpx.Client(transport=transport) as http:
        window = MainWindow(
            Prefs(),
            Settings(_env_file=None),
            http,
            _persist_prefs,
        )
        qtbot.addWidget(window)

        assert window.findChildren(QWidget, "TopBar") == []


def test_stylesheet_has_no_unresolved_tokens() -> None:
    """Sustituye todos los tokens del template QSS."""
    stylesheet = build_stylesheet(1.25)

    assert "$" not in stylesheet
    assert re.search(r"\d px", stylesheet) is None
    for selector in (
        "QMainWindow",
        "QWidget#Card",
        'QLabel[role="heading"]',
        "QLineEdit",
        'QPushButton[variant="ghost"]',
        "QListWidget",
        "QScrollBar",
        "QSlider",
        "QTabBar",
        "QToolTip",
        'QPushButton#Chip[checked="true"]',
    ):
        assert selector in stylesheet
