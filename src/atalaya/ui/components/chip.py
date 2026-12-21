"""Chip seleccionable para filtros y temas."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QPushButton, QWidget

from ..theme.sheets import chip_sheet

CHIP_OBJECT_NAME = "Chip"
ACCENT_INDICATOR = "●  "


class Chip(QPushButton):
    """Botón checkable con indicador y borde de acento opcionales."""

    def __init__(
        self,
        text: str,
        accent_color: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setObjectName(CHIP_OBJECT_NAME)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._accent: str | None = None
        if accent_color is not None:
            self.set_accent(accent_color)

    def set_accent(self, accent_color: str) -> None:
        """Fija el color del tema, con su indicador, y lo vuelve a pintar."""
        if not QColor(accent_color).isValid():
            return
        self._accent = accent_color
        self.setText(f"{ACCENT_INDICATOR}{self.text().removeprefix(ACCENT_INDICATOR)}")
        self.setStyleSheet(chip_sheet(accent_color))

    def setText(self, text: str) -> None:
        """Conserva el indicador de acento al cambiar el texto."""
        plain = text.removeprefix(ACCENT_INDICATOR)
        if self._accent is not None:
            super().setText(f"{ACCENT_INDICATOR}{plain}")
        else:
            super().setText(plain)

    def text(self) -> str:
        """Devuelve el texto sin el indicador de acento."""
        return super().text().removeprefix(ACCENT_INDICATOR)
