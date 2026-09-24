"""Chip seleccionable para filtros y temas."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QPushButton, QWidget

ACCENT_INDICATOR = "\u25cf  "


class Chip(QPushButton):
    """Botón checkable con indicador y borde de acento opcionales."""

    def __init__(
        self,
        text: str,
        accent_color: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setObjectName("Chip")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if accent_color is not None and QColor(accent_color).isValid():
            self.setText(f"{ACCENT_INDICATOR}{text}")
            self.setStyleSheet(
                f"QPushButton#Chip {{ border-color: {accent_color}; }}"
                f"QPushButton#Chip:checked {{ border: 2px solid {accent_color}; }}"
            )
