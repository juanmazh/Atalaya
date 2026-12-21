"""Widget de noticias con filtros, destacado y refresco automático."""

from collections.abc import Callable
from datetime import UTC, datetime

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ....config import Prefs
from ....core.workers import Worker, run_in_thread
from ....services.news.aggregator import NewsAggregator
from ....services.news.models import NewsBatch, NewsItem
from ...components.card import Card
from ...components.chip import Chip
from ...theme.icons import icon_for
from ...theme.tokens import COLORS, CONTROL_LARGE, ICON_LARGE, SPACE_XS, WIDGET_ACCENTS
from .featured_card import FeaturedCard
from .news_card import NewsCard, format_relative_time
from .topics_dialog import TopicsDialog

ALL_FILTER = "__all__"
BUTTON_SIZE = CONTROL_LARGE
BUTTON_ICON_SIZE = ICON_LARGE
SECONDS_TO_MS = 1000
MINUTE_SECONDS = 60
WIDGET_SPACING = SPACE_XS
SCROLL_CONTENT_NAME = "ScrollAreaContent"
LOADING_MESSAGE = "Actualizando noticias…"
ALL_FAILED_MESSAGE = "No se pudieron actualizar las noticias. Revisa la conexión."
INVALID_BATCH_MESSAGE = "La respuesta de noticias no es válida."


class NewsWidget(Card):
    """Compone los filtros, la destacada y la lista de noticias."""

    def __init__(
        self,
        aggregator: NewsAggregator,
        prefs: Prefs,
        persist_prefs: Callable[[], None],
        open_settings: Callable[[], None] | None = None,
    ) -> None:
        self._open_settings = open_settings
        super().__init__(
            "Noticias",
            accent=WIDGET_ACCENTS["news"],
            icon="news",
        )
        self._aggregator = aggregator
        self._prefs = prefs
        self._persist_prefs = persist_prefs
        self._items: list[NewsItem] = []
        self._new_ids: set[str] = set()
        self._known_ids: set[str] | None = None
        self._filter_id: str | None = None
        self._news_cards: list[NewsCard] = []
        self._worker: Worker | None = None
        self._loading = False
        self._started = False
        self._build_header_actions()
        self._build_content()
        self._rebuild_filter_chips()

        self._refresh_timer = QTimer(self)
        refresh_ms = max(1, prefs.news.refresh_minutes) * MINUTE_SECONDS * SECONDS_TO_MS
        self._refresh_timer.setInterval(refresh_ms)
        self._refresh_timer.timeout.connect(self.refresh)
        self._refresh_timer.start()
        self.show_loading(LOADING_MESSAGE)

    def _build_header_actions(self) -> None:
        self._last_update_label = QLabel("Sin actualizar", self)
        self._last_update_label.setProperty("role", "muted")
        self._refresh_button = self._action_button("refresh", "Actualizar ahora")
        if self._open_settings is None:
            self._settings_button = self._action_button("settings", "Editar temas")
            self._settings_button.clicked.connect(self._open_topics_dialog)
        else:
            self._settings_button = self._action_button("settings", "Ajustes de Noticias")
            self._settings_button.clicked.connect(self._handle_settings_clicked)
        self._refresh_button.clicked.connect(self._handle_refresh_clicked)
        actions = self.header_actions_layout()
        actions.addWidget(self._last_update_label)
        actions.addWidget(self._refresh_button)
        actions.addWidget(self._settings_button)

    def _action_button(self, icon: str, tooltip: str) -> QPushButton:
        button = QPushButton(self)
        button.setProperty("variant", "icon")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFixedSize(BUTTON_SIZE, BUTTON_SIZE)
        button.setIcon(
            icon_for(icon, WIDGET_ACCENTS["news"], BUTTON_ICON_SIZE, self.devicePixelRatioF())
        )
        button.setIconSize(QSize(BUTTON_ICON_SIZE, BUTTON_ICON_SIZE))
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        return button

    def _build_content(self) -> None:
        content = QWidget(self)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(WIDGET_SPACING)

        self._filter_layout = QHBoxLayout()
        self._filter_layout.setContentsMargins(0, 0, 0, 0)
        self._filter_layout.setSpacing(WIDGET_SPACING)
        layout.addLayout(self._filter_layout)

        self._partial_error_label = QLabel("", content)
        self._partial_error_label.setProperty("role", "muted")
        self._partial_error_label.setStyleSheet(f"color: {COLORS['warning']};")
        self._partial_error_label.hide()
        layout.addWidget(self._partial_error_label)

        self._featured_card = FeaturedCard(self._prefs.news.featured_rotation_seconds)
        self._featured_card.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        layout.addWidget(self._featured_card)

        self._scroll = QScrollArea(content)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._cards_container = QWidget(self._scroll)
        self._cards_container.setObjectName(SCROLL_CONTENT_NAME)
        self._cards_layout = QVBoxLayout(self._cards_container)
        self._cards_layout.setContentsMargins(0, 0, 0, 0)
        self._cards_layout.setSpacing(WIDGET_SPACING)
        self._cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._scroll.setWidget(self._cards_container)
        layout.addWidget(self._scroll, 1)
        self.set_content(content)

    def _rebuild_filter_chips(self) -> None:
        if hasattr(self, "_filter_group"):
            self._filter_group.deleteLater()
        while self._filter_layout.count():
            item = self._filter_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        self._filter_group = QButtonGroup(self)
        self._filter_group.setExclusive(True)
        active_topics = [topic for topic in self._prefs.news.topics if topic.enabled]
        available_ids = {topic.id for topic in active_topics}
        if self._filter_id not in available_ids:
            self._filter_id = None

        all_chip = self._add_filter_chip("Todos", None)
        all_chip.setProperty("filterId", ALL_FILTER)
        all_chip.setChecked(self._filter_id is None)
        for topic in active_topics:
            chip = self._add_filter_chip(topic.name, topic.color)
            chip.setProperty("filterId", topic.id)
            chip.setChecked(self._filter_id == topic.id)
        self._filter_layout.addStretch()

    def _add_filter_chip(self, text: str, color: str | None) -> Chip:
        chip = Chip(text, color, self)
        chip.clicked.connect(self._handle_filter_clicked)
        self._filter_group.addButton(chip)
        self._filter_layout.addWidget(chip)
        return chip

    def _handle_filter_clicked(self, _checked: bool = False) -> None:
        button = self.sender()
        if not isinstance(button, QPushButton):
            return
        filter_id = str(button.property("filterId"))
        self._filter_id = None if filter_id == ALL_FILTER else filter_id
        self._render_items()

    def refresh(self) -> None:
        """Descarga las noticias activas fuera del hilo de interfaz."""
        if self._loading:
            return
        self._loading = True
        self._started = True
        self._refresh_button.setEnabled(False)
        self._settings_button.setEnabled(False)
        self.show_loading(LOADING_MESSAGE)
        topics = [topic.model_copy(deep=True) for topic in self._prefs.news.topics]
        self._worker = run_in_thread(
            self._aggregator.fetch_all,
            topics,
            self._prefs.news.max_age_days,
            on_success=self._handle_batch,
            on_error=self._handle_error,
        )

    def _handle_batch(self, result: object) -> None:
        self._finish_loading()
        if not isinstance(result, NewsBatch):
            self._show_failure(INVALID_BATCH_MESSAGE)
            return
        if self._all_topics_failed(result):
            self._show_failure(ALL_FAILED_MESSAGE)
            return

        self._items = list(result.items)
        current_ids = {item.id for item in self._items}
        self._new_ids = set() if self._known_ids is None else current_ids - self._known_ids
        self._known_ids = current_ids
        self._update_last_update(result.fetched_at)
        self._show_partial_errors(result.errors)
        self.show_content()
        self._render_items()

    def _handle_error(self, message: str) -> None:
        self._finish_loading()
        self._show_failure(message or ALL_FAILED_MESSAGE)

    def _finish_loading(self) -> None:
        self._worker = None
        self._loading = False
        self._refresh_button.setEnabled(True)
        self._settings_button.setEnabled(True)

    def _all_topics_failed(self, batch: NewsBatch) -> bool:
        enabled_topics = [topic for topic in self._prefs.news.topics if topic.enabled]
        return (
            not batch.items
            and bool(enabled_topics)
            and all(topic.id in batch.errors for topic in enabled_topics)
        )

    def _show_failure(self, message: str) -> None:
        self.show_error(message, self.refresh)

    def _update_last_update(self, fetched_at: datetime) -> None:
        relative = format_relative_time(fetched_at, datetime.now(UTC))
        text = "Actualizado ahora" if relative == "ahora" else f"Actualizado {relative}"
        self._last_update_label.setText(text)

    def _show_partial_errors(self, errors: dict[str, str]) -> None:
        if not errors:
            self._partial_error_label.hide()
            return
        names = [topic.name for topic in self._prefs.news.topics if topic.id in errors]
        self._partial_error_label.setText("No se actualizaron: " + ", ".join(names))
        self._partial_error_label.show()

    def _render_items(self) -> None:
        now = datetime.now(UTC)
        topics = {topic.id: topic for topic in self._prefs.news.topics}
        visible_items = (
            self._items
            if self._filter_id is None
            else [item for item in self._items if item.topic_id == self._filter_id]
        )
        self._featured_card.set_rotation_seconds(self._prefs.news.featured_rotation_seconds)
        self._featured_card.set_items(visible_items, topics, now)
        self._clear_news_cards()
        for item in visible_items:
            topic = topics.get(item.topic_id)
            if topic is None:
                continue
            card = NewsCard(item, topic, now, item.id in self._new_ids, self._cards_container)
            self._cards_layout.addWidget(card)
            self._news_cards.append(card)
        if not visible_items:
            message = (
                "No hay noticias para este tema"
                if self._filter_id is not None
                else "No se encontraron noticias"
            )
            empty_label = QLabel(message, self._cards_container)
            empty_label.setProperty("role", "muted")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._cards_layout.addWidget(empty_label)

    def _clear_news_cards(self) -> None:
        while self._cards_layout.count():
            item = self._cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._news_cards.clear()

    def _handle_settings_clicked(self, _checked: bool = False) -> None:
        if self._open_settings is not None:
            self._open_settings()

    def _open_topics_dialog(self) -> None:
        dialog = TopicsDialog(self._prefs.news.topics, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._prefs.news.topics = dialog.topics()
        self._persist_prefs()
        self._rebuild_filter_chips()
        self.refresh()

    def _handle_refresh_clicked(self, _checked: bool = False) -> None:
        self.refresh()

    def showEvent(self, event: QShowEvent) -> None:
        """Inicia la primera descarga cuando el widget se muestra."""
        super().showEvent(event)
        if not self._started:
            self.refresh()
