"""Pruebas de la ventana principal de PyDesktop."""

import re
from itertools import pairwise

import httpx
import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QGridLayout, QWidget
from pytestqt.qtbot import QtBot

from pydesktop.config import Prefs, Settings
from pydesktop.ui.components.card import Card
from pydesktop.ui.main_window import MainWindow, tab_order_controls
from pydesktop.ui.theme.qss import build_stylesheet
from pydesktop.ui.widgets.music.music_widget import AUTOPLAY_TOOLTIP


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


def test_main_window_wires_the_visual_tab_order(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El recorrido con Tab sigue el orden visual y no el de construcción.

    Se comprueba en las dos partes: que la lista de controles está ordenada por
    posición en pantalla, y que ``setTabOrder`` se enuncia para cada par
    consecutivo de esa lista. El recorrido real no se puede comprobar en un test
    headless porque Qt no establece el foco sin una ventana activa.
    """
    transport = httpx.MockTransport(_mock_response)
    pairs: list[tuple[QWidget, QWidget]] = []
    original = QWidget.setTabOrder

    def spy(first: QWidget, second: QWidget) -> None:
        pairs.append((first, second))
        original(first, second)

    monkeypatch.setattr(QWidget, "setTabOrder", staticmethod(spy))

    with httpx.Client(transport=transport) as http:
        window = MainWindow(
            Prefs(),
            Settings(_env_file=None),
            http,
            _persist_prefs,
        )
        qtbot.addWidget(window)
        window.show()
        window.resize(1200, 800)
        qtbot.waitExposed(window)

        chain = [widget for card in window._cards for widget in tab_order_controls(card)]
        assert pairs == list(pairwise(chain))
        assert len(chain) >= 3
        assert all(not widget.isHidden() for widget in chain)


def test_tab_order_controls_are_sorted_by_position(qtbot: QtBot) -> None:
    """La lista sale ordenada de arriba abajo, y de izquierda a derecha entre tarjetas."""
    transport = httpx.MockTransport(_mock_response)
    with httpx.Client(transport=transport) as http:
        window = MainWindow(
            Prefs(),
            Settings(_env_file=None),
            http,
            _persist_prefs,
        )
        qtbot.addWidget(window)
        window.show()
        window.resize(1200, 800)
        qtbot.waitExposed(window)

        for card in window._cards:
            controls = tab_order_controls(card)
            tops = [widget.mapTo(card, QPoint(0, 0)).y() for widget in controls]
            assert tops == sorted(tops)

        columns = [
            min(widget.mapTo(window, QPoint(0, 0)).x() for widget in tab_order_controls(card))
            for card in window._cards
        ]
        assert columns == sorted(columns)


def test_music_controls_follow_the_visual_order(qtbot: QtBot) -> None:
    """La fila de controles de Música se recorre de izquierda a derecha.

    ``tab_order_controls`` ordena por posición vertical y desempata por orden de
    construcción, así que añadir el interruptor a la fila introduce un ``y`` más
    que el de los botones: el recorrido solo es correcto si los controles se
    construyen en el orden en que se ven.
    """
    transport = httpx.MockTransport(_mock_response)
    expected = ("Anterior", "Reproducir", "Siguiente", "Radio", AUTOPLAY_TOOLTIP, "Volumen")
    with httpx.Client(transport=transport) as http:
        window = MainWindow(Prefs(), Settings(_env_file=None), http, _persist_prefs)
        qtbot.addWidget(window)
        window.show()
        window.resize(1200, 800)
        qtbot.waitExposed(window)

        controls = [control for control in tab_order_controls(window._cards[0])]
        names = [control.toolTip() for control in controls if control.toolTip() in expected]

    assert names == list(expected)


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
