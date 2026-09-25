"""Tarjeta clicable para una noticia."""

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices, QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ....config import Topic
from ....services.news.models import NewsItem
from ...components.elided_label import ElidedLabel
from ...theme.tokens import COLORS, RADIUS

BAR_WIDTH = 4
CARD_MARGINS = (12, 10, 12, 10)
CARD_SPACING = 4
UNKNOWN_SOURCE = "Fuente desconocida"
NEW_BADGE_TEXT = "NUEVO"
MINUTE_SECONDS = 60
HOUR_MINUTES = 60
DAY_HOURS = 24


def format_relative_time(dt: datetime, now: datetime) -> str:
    """Formatea la Antigüedad de una fecha con unidades legibles."""
    elapsed_seconds = int((now - dt).total_seconds())
    if elapsed_seconds < MINUTE_SECONDS:
        return "ahora"
    minutes = elapsed_seconds // MINUTE_SECONDS
    if minutes < HOUR_MINUTES:
        return f"hace {minutes} min"
    hours = minutes // HOUR_MINUTES
    if hours < DAY_HOURS:
        return f"hace {hours} h"
    days = hours // DAY_HOURS
    return f"hace {days} d"


class NewsCard(QFrame):
    """Muestra una noticia y abre su origen al hacer click."""

    def __init__(
        self,
        item: NewsItem,
        topic: Topic,
        now: datetime,
        is_new: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._item = item
        self.setObjectName("NewsCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(self._stylesheet(topic.color))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(*CARD_MARGINS)
        layout.setSpacing(CARD_SPACING)

        accent_bar = QFrame(self)
        accent_bar.setFixedWidth(BAR_WIDTH)
        accent_bar.setStyleSheet(f"background-color: {topic.color}; border-radius: 2px;")
        self._pass_mouse_events(accent_bar)
        layout.addWidget(accent_bar)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(CARD_SPACING)
        self._title = ElidedLabel(item.title, max_lines=2, parent=self)
        self._pass_mouse_events(self._title)
        text_layout.addWidget(self._title)

        metadata = QHBoxLayout()
        metadata.setContentsMargins(0, 0, 0, 0)
        metadata.setSpacing(CARD_SPACING)
        source = item.source or UNKNOWN_SOURCE
        source_label = QLabel(source, self)
        source_label.setProperty("role", "muted")
        separator_label = QLabel("·", self)
        separator_label.setProperty("role", "muted")
        time_label = QLabel(format_relative_time(item.published, now), self)
        time_label.setProperty("role", "muted")
        for label in (source_label, separator_label, time_label):
            self._pass_mouse_events(label)
            metadata.addWidget(label)
        metadata.addStretch()

        if is_new:
            badge = QLabel(NEW_BADGE_TEXT, self)
            badge.setProperty("role", "muted")
            badge.setStyleSheet(f"color: {COLORS['success']}; font-weight: 700;")
            self._pass_mouse_events(badge)
            metadata.addWidget(badge)
        text_layout.addLayout(metadata)
        layout.addLayout(text_layout, 1)

    def _stylesheet(self, accent_color: str) -> str:
        return (
            f"QFrame#NewsCard {{ background-color: {COLORS['surface']}; "
            f"border: 1px solid {COLORS['border']}; border-left: 4px solid {accent_color}; "
            f"border-radius: {RADIUS}px; }}"
            f"QFrame#NewsCard:hover {{ background-color: {COLORS['surface_alt']}; "
            f"border-color: {accent_color}; }}"
        )

    @staticmethod
    def _pass_mouse_events(widget: QWidget) -> None:
        widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Abre el enlace de la noticia con el botón principal."""
        if event.button() == Qt.MouseButton.LeftButton:
            QDesktopServices.openUrl(self._item.url)
            event.accept()
            return
        super().mouseReleaseEvent(event)
