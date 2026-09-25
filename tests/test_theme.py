"""Pruebas de los tokens, iconos y tarjetas del tema visual."""

import re
from pathlib import Path

import pytest
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from pydesktop.ui.components.card import Card
from pydesktop.ui.theme.icons import icon_for, load_icon
from pydesktop.ui.theme.tokens import WIDGET_ACCENTS, with_alpha

HEX_COLOR_PATTERN = re.compile(r'"#[0-9A-Fa-f]{6}"')
UI_ROOT = Path(__file__).parents[1] / "src" / "pydesktop" / "ui"
TOKENS_PATH = UI_ROOT / "theme" / "tokens.py"


def test_with_alpha_converts_hex_to_rgba() -> None:
    """Convierte opacidades decimales al canal alfa de ocho bits."""
    assert with_alpha("#8FA8FF", 0.12) == "rgba(143, 168, 255, 31)"


def test_load_icon_renders_svg(qtbot: QtBot) -> None:
    """Renderiza un SVG como pixmap válido."""
    pixmap = load_icon("music", "#F28FB0")

    assert not pixmap.isNull()


def test_icon_for_returns_non_null_qicon(qtbot: QtBot) -> None:
    """Convierte un SVG coloreado en un icono utilizable por Qt."""
    icon = icon_for("music", WIDGET_ACCENTS["music"])

    assert isinstance(icon, QIcon)
    assert not icon.isNull()


def test_load_icon_raises_for_missing_svg() -> None:
    """Informa claramente cuando falta el recurso SVG."""
    with pytest.raises(FileNotFoundError, match="No existe el icono SVG"):
        load_icon("no-existe", "#F28FB0")


def test_accented_card_contains_icon(qtbot: QtBot) -> None:
    """Añade el icono de identidad a la cabecera de la tarjeta."""
    card = Card("Música", accent=WIDGET_ACCENTS["music"], icon="music")
    qtbot.addWidget(card)

    header = card.findChild(QWidget, "CardHeader")

    assert header is not None
    pixmaps = [label.pixmap() for label in header.findChildren(QLabel)]
    assert any(pixmap is not None and not pixmap.isNull() for pixmap in pixmaps)


def test_cards_keep_the_same_fixed_header_height(qtbot: QtBot) -> None:
    """Mantiene la altura de cabecera con y sin acciones."""
    card_with_actions = Card("Con acciones")
    card_without_actions = Card("Sin acciones")
    action = QPushButton("Acción", card_with_actions)
    card_with_actions.header_actions_layout().addWidget(action)
    qtbot.addWidget(card_with_actions)
    qtbot.addWidget(card_without_actions)
    card_with_actions.show()
    card_without_actions.show()

    header_with_actions = card_with_actions.findChild(QWidget, "CardHeader")
    header_without_actions = card_without_actions.findChild(QWidget, "CardHeader")

    assert header_with_actions is not None
    assert header_without_actions is not None
    assert header_with_actions.height() == header_without_actions.height() == 64


def test_ui_python_files_do_not_define_hex_colors() -> None:
    """Mantiene los colores hexadecimales solo en los tokens del tema."""
    offenders = [
        path.relative_to(UI_ROOT)
        for path in UI_ROOT.rglob("*.py")
        if path != TOKENS_PATH
        and HEX_COLOR_PATTERN.search(path.read_text(encoding="utf-8")) is not None
    ]

    assert offenders == []
