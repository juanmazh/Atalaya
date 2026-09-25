"""Ventana principal de PyDesktop."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QMainWindow, QVBoxLayout, QWidget

from ..config import Prefs, Settings
from ..core.images import ImageLoader
from ..services.news.aggregator import NewsAggregator
from ..services.news.google_news import GoogleNewsProvider
from ..services.youtube.search import YouTubeSearchClient
from .components.card import Card
from .theme.tokens import WIDGET_ACCENTS
from .widgets.music.music_widget import MusicWidget
from .widgets.news.news_widget import NewsWidget

if TYPE_CHECKING:
    import httpx

GRID_STRETCHES = (4, 3, 3)
GRID_SPACING = 8
WINDOW_MARGINS = 8
PLACEHOLDER_TEXT = "Widget en preparación"


class MainWindow(QMainWindow):
    """Compone las tres tarjetas principales."""

    def __init__(
        self,
        prefs: Prefs,
        settings: Settings,
        http: httpx.Client,
        persist_prefs: Callable[[], None],
    ) -> None:
        super().__init__()
        self._prefs = prefs
        self._settings = settings
        self._http = http
        self._persist_prefs = persist_prefs
        self._images = ImageLoader(http)
        self._music_search = YouTubeSearchClient(
            self._http,
            self._settings.youtube_api_key,
            max_results=self._prefs.music.max_results,
            music_only=self._prefs.music.music_category_only,
        )
        self._news_aggregator = NewsAggregator(
            GoogleNewsProvider(self._http),
            max_items=self._prefs.news.max_items,
        )
        self._cards: list[Card] = []
        self.setWindowTitle("PyDesktop")
        self._build_ui()

    def _build_ui(self) -> None:
        central_widget = QWidget(self)
        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(
            WINDOW_MARGINS, WINDOW_MARGINS, WINDOW_MARGINS, WINDOW_MARGINS
        )
        root_layout.setSpacing(GRID_SPACING)

        grid_layout = QGridLayout()
        grid_layout.setHorizontalSpacing(GRID_SPACING)
        grid_layout.setVerticalSpacing(GRID_SPACING)
        for column, title in enumerate(("Música", "Noticias", "AoE2 en directo")):
            if column == 0:
                card = Card(
                    title,
                    accent=WIDGET_ACCENTS["music"],
                    icon="music",
                )
                card.set_content(
                    MusicWidget(
                        self._music_search,
                        self._images,
                        self._prefs,
                        self._persist_prefs,
                    )
                )
            elif column == 1:
                card = NewsWidget(
                    self._news_aggregator,
                    self._prefs,
                    self._persist_prefs,
                )
            else:
                card = Card(
                    title,
                    accent=WIDGET_ACCENTS["aoe2"],
                    icon="sword",
                )
                card.set_content(self._create_placeholder())
            grid_layout.addWidget(card, 0, column)
            grid_layout.setColumnStretch(column, GRID_STRETCHES[column])
            self._cards.append(card)

        root_layout.addLayout(grid_layout, 1)
        self.setCentralWidget(central_widget)

    def _create_placeholder(self) -> QLabel:
        placeholder = QLabel(PLACEHOLDER_TEXT, self)
        placeholder.setProperty("role", "muted")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return placeholder
