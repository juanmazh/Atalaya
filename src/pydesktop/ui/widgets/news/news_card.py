"""Tarjeta clicable para una noticia."""

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ....config import Topic
from ....services.news.models import NewsItem
from ...components.clickable_card import CARD_PADDING, ClickableCard, passthrough
from ...components.elided_label import ElidedLabel
from ...theme.sheets import fill_sheet
from ...theme.tokens import ACCENT_BAR_WIDTH, COLORS, SPACE_XS

CARD_OBJECT_NAME = "NewsCard"
ACCENT_BAR_NAME = "NewsAccentBar"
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


class NewsCard(ClickableCard):
    """Muestra una noticia y abre su origen al hacer click."""

    def __init__(
        self,
        item: NewsItem,
        topic: Topic,
        now: datetime,
        is_new: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(CARD_OBJECT_NAME, parent=parent)
        self._item = item

        layout = QHBoxLayout(self)
        layout.setContentsMargins(CARD_PADDING, CARD_PADDING, CARD_PADDING, CARD_PADDING)
        layout.setSpacing(SPACE_XS)

        accent_bar = QFrame(self)
        accent_bar.setObjectName(ACCENT_BAR_NAME)
        accent_bar.setFixedWidth(ACCENT_BAR_WIDTH)
        accent_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        accent_bar.setStyleSheet(fill_sheet(ACCENT_BAR_NAME, topic.color))
        passthrough(accent_bar)
        layout.addWidget(accent_bar)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(SPACE_XS)
        self._title = ElidedLabel(item.title, max_lines=2, parent=self)
        passthrough(self._title)
        text_layout.addWidget(self._title)

        metadata = QHBoxLayout()
        metadata.setContentsMargins(0, 0, 0, 0)
        metadata.setSpacing(SPACE_XS)
        source = item.source or UNKNOWN_SOURCE
        source_label = QLabel(source, self)
        source_label.setProperty("role", "muted")
        separator_label = QLabel("·", self)
        separator_label.setProperty("role", "muted")
        time_label = QLabel(format_relative_time(item.published, now), self)
        time_label.setProperty("role", "muted")
        for label in (source_label, separator_label, time_label):
            passthrough(label)
            metadata.addWidget(label)
        metadata.addStretch()

        if is_new:
            badge = QLabel(NEW_BADGE_TEXT, self)
            badge.setProperty("role", "muted")
            badge.setStyleSheet(f"color: {COLORS['success']}; font-weight: 700;")
            passthrough(badge)
            metadata.addWidget(badge)
        text_layout.addLayout(metadata)
        layout.addLayout(text_layout, 1)

    def activate(self) -> None:
        """Abre el enlace de la noticia con el botón principal."""
        QDesktopServices.openUrl(self._item.url)
