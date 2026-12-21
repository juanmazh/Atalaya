"""Descripción e identificación visual de las pantallas."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QScreen
from PySide6.QtWidgets import QLabel, QWidget

from ..theme.tokens import ACCENT_BAR_WIDTH, COLORS, FONT_FAMILY, RADIUS, SPACE_XS

MULTIPLICATION_SIGN = "\u00d7"
IDENTIFY_DURATION_MS = 3000
IDENTIFIER_SIZE = 25 * SPACE_XS
IDENTIFIER_FONT_PX = 15 * SPACE_XS
IDENTIFIER_NAME = "ScreenIdentifier"


def describe_screen(index: int, screen: QScreen) -> str:
    """Devuelve el texto de una pantalla: índice, nombre y resolución lógica."""
    geometry = screen.geometry()
    name = screen.model().strip() or screen.name()
    return f"{index}: {name} ({geometry.width()}{MULTIPLICATION_SIGN}{geometry.height()})"


def available_screens() -> list[QScreen]:
    """Pantallas conectadas, en el orden que usa ``ui.screen_index``."""
    return list(QGuiApplication.screens())


class ScreenIdentifier(QLabel):
    """Número grande, sin marco, centrado en una pantalla."""

    def __init__(self, index: int, screen: QScreen) -> None:
        super().__init__(str(index))
        self.setObjectName(IDENTIFIER_NAME)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(IDENTIFIER_SIZE, IDENTIFIER_SIZE)
        self.setStyleSheet(
            f"QLabel#{IDENTIFIER_NAME} {{"
            f" background-color: {COLORS['surface_alt']};"
            f" border: {ACCENT_BAR_WIDTH}px solid {COLORS['accent']};"
            f" border-radius: {RADIUS}px;"
            f" color: {COLORS['text']};"
            f" font-family: {FONT_FAMILY};"
            f" font-size: {IDENTIFIER_FONT_PX}px;"
            " font-weight: 600; }"
        )
        self.setScreen(screen)
        frame = self.frameGeometry()
        frame.moveCenter(screen.geometry().center())
        self.move(frame.topLeft())


def identify_screens(
    screens: list[QScreen], duration_ms: int = IDENTIFY_DURATION_MS
) -> list[QWidget]:
    """Muestra el número de cada pantalla durante ``duration_ms`` y lo cierra solo."""
    identifiers: list[QWidget] = []
    for index, screen in enumerate(screens):
        identifier = ScreenIdentifier(index, screen)
        identifier.show()
        QTimer.singleShot(duration_ms, identifier.close)
        identifiers.append(identifier)
    return identifiers
