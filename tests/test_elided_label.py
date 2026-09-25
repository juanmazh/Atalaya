"""Pruebas de la etiqueta con recorte estable."""

from PySide6.QtWidgets import QLabel
from pytestqt.qtbot import QtBot

from pydesktop.ui.components.elided_label import ElidedLabel

SHORT_TEXT = "Texto corto"
LONG_TEXT = ("palabra bastante larga " * 50)[:500]


def test_elided_label_size_hint_does_not_depend_on_text(qtbot: QtBot) -> None:
    """Mantiene una geometría estable y conserva el texto completo."""
    label = ElidedLabel(SHORT_TEXT, max_lines=2)
    qtbot.addWidget(label)
    short_hint = label.sizeHint()
    short_minimum = label.minimumSizeHint()

    label.set_full_text(LONG_TEXT)

    assert label.sizeHint() == short_hint
    assert label.minimumSizeHint() == short_minimum
    assert label.full_text() == LONG_TEXT
    assert label.toolTip() == LONG_TEXT
    assert QLabel.text(label) == ""
