"""Ventana principal de PyDesktop."""

from __future__ import annotations

from collections.abc import Callable
from itertools import pairwise
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QComboBox,
    QGridLayout,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..config import Prefs, Settings
from ..core.images import ImageLoader
from ..services.aoe2.client import Aoe2CompanionClient
from ..services.news.aggregator import NewsAggregator
from ..services.news.google_news import GoogleNewsProvider
from ..services.youtube.search import YouTubeSearchClient
from ..services.youtube.videos import YouTubeVideosClient
from .components.card import Card
from .theme.tokens import SPACE_XS, WIDGET_ACCENTS
from .widgets.aoe2.aoe2_widget import Aoe2Widget
from .widgets.music.music_widget import MusicWidget
from .widgets.news.news_widget import NewsWidget

if TYPE_CHECKING:
    import httpx

GRID_STRETCHES = (3, 3, 4)
GRID_SPACING = SPACE_XS
WINDOW_MARGINS = SPACE_XS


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
        self._music_videos = YouTubeVideosClient(self._http, self._settings.youtube_api_key)
        self._news_aggregator = NewsAggregator(
            GoogleNewsProvider(self._http),
            max_items=self._prefs.news.max_items,
        )
        self._aoe2_client = Aoe2CompanionClient(self._http)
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
                        self._music_videos,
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
                card = Aoe2Widget(
                    self._aoe2_client,
                    self._prefs,
                    self._persist_prefs,
                )
            grid_layout.addWidget(card, 0, column)
            grid_layout.setColumnStretch(column, GRID_STRETCHES[column])
            self._cards.append(card)

        root_layout.addLayout(grid_layout, 1)
        self.setCentralWidget(central_widget)
        self._tab_order_applied = False

    def showEvent(self, event: QShowEvent) -> None:
        """Aplica el recorrido con Tab en la primera mostrada, ya con layout.

        Ordenar por posición en pantalla exige que los widgets tengan geometría.
        En el constructor todavía no la tienen y ``mapTo`` devuelve el origen
        para todos, así que el orden acaba siendo el de construcción.
        """
        super().showEvent(event)
        if not self._tab_order_applied:
            self._tab_order_applied = True
            self._apply_tab_order()

    def _apply_tab_order(self) -> None:
        """Fija el recorrido con Tab en el orden visual, de izquierda a derecha.

        Sin esto Qt recorre los controles en el orden en que se construyeron,
        que es el del código, no el de la pantalla. Con el anillo de foco ya
        visible (regla ``:focus`` de la hoja global) el recorrido tiene que
        coincidir con lo que el usuario ve, o el foco salta de columna.
        """
        chain = [widget for card in self._cards for widget in tab_order_controls(card)]
        for first, second in pairwise(chain):
            QWidget.setTabOrder(first, second)


TAB_CONTROLS = (
    QAbstractButton,
    QCheckBox,
    QComboBox,
    QLineEdit,
    QListWidget,
    QSlider,
    QTabWidget,
)


def tab_order_controls(root: QWidget) -> list[QWidget]:
    """Devuelve los controles visibles de un widget en el orden en que se ven.

    Se filtra por tipo y no por ``focusPolicy`` porque los contenedores tienen
    foco aunque no sean pulsables, y se descartan los ocultos porque un
    ``QStackedWidget`` deja sus páginas inactive pero ``nextInFocusChain`` las
    sigue recorriendo. El orden es por posición vertical dentro de la tarjeta,
    que es como el usuario lee la columna.
    """
    controls = [
        widget
        for widget in root.findChildren(QWidget)
        if isinstance(widget, TAB_CONTROLS) and not widget.isHidden()
    ]
    return sorted(controls, key=lambda widget: widget.mapTo(root, QPoint(0, 0)).y())
