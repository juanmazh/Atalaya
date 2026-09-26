"""Widget de música con reproductor, búsqueda y cola."""

from collections.abc import Callable

from PySide6.QtCore import QPoint, QSize, Qt, Slot
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ....config import Prefs
from ....core.images import ImageLoader
from ....core.workers import run_in_thread
from ....services.youtube.models import VideoResult
from ....services.youtube.queue import PlayQueue
from ....services.youtube.search import YouTubeSearchClient
from ...components.elided_label import ElidedLabel
from ...components.state_view import StateView
from ...theme.icons import icon_for
from ...theme.tokens import COLORS, CONTROL_LARGE, ICON_LARGE, SPACE_XS, WIDGET_ACCENTS
from .player_view import PlayerView
from .result_item import ResultItem

PLAYER_MIN_HEIGHT = 30 * SPACE_XS
VOLUME_MIN = 0
VOLUME_MAX = 100
CONTROL_SIZE = CONTROL_LARGE
CONTROL_ICON_SIZE = ICON_LARGE
PREVIOUS_ICON = "player-skip-back"
PLAY_ICON = "player-play"
PAUSE_ICON = "player-pause"
NEXT_ICON = "player-skip-forward"
PLAYING_STATES = (1, 3)
PLAYING_STATE = "playing"
PAUSED_STATE = "paused"
WIDGET_SPACING = SPACE_XS
SCROLL_CONTENT_NAME = "ScrollAreaContent"
SEARCH_PLACEHOLDER = "Buscar en YouTube"
MISSING_KEY_MESSAGE = "Añade PYDESKTOP_YOUTUBE_API_KEY a tu .env"
EMPTY_RESULTS_MESSAGE = "Busca un artista o una canción"
SEARCHING_MESSAGE = "Buscando…"
SEARCH_ERROR_MESSAGE = "No se pudo buscar en YouTube"
QUOTA_MESSAGE = "La cuota de YouTube se ha agotado"
QUEUE_TAB_INDEX = 1


class MusicWidget(QWidget):
    """Compone el reproductor, los controles, la búsqueda y la cola."""

    def __init__(
        self,
        search: YouTubeSearchClient,
        images: ImageLoader,
        prefs: Prefs,
        persist_prefs: Callable[[], None],
        player: PlayerView | None = None,
    ) -> None:
        super().__init__()
        self._search = search
        self._images = images
        self._prefs: Prefs = prefs
        self._persist_prefs = persist_prefs
        self._player = player if player is not None else PlayerView()
        self._queue = PlayQueue()
        self._results_items: list[ResultItem] = []
        self._results_page: QWidget | None = None
        self._last_query = ""
        self.setObjectName("MusicWidget")
        self._build_ui()
        self._connect_player()
        self._volume_slider.blockSignals(True)
        self._volume_slider.setValue(self._prefs.music.volume)
        self._volume_slider.blockSignals(False)
        self._player.set_volume(self._prefs.music.volume)
        if not self._has_api_key():
            self._show_missing_key()
        else:
            self._show_empty_results()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(WIDGET_SPACING)

        self._player.setMinimumHeight(PLAYER_MIN_HEIGHT)
        layout.addWidget(self._player, 1)

        self._now_playing = ElidedLabel("Nada reproduciéndose", max_lines=1, parent=self)
        self._now_playing.setProperty("role", "body")
        layout.addWidget(self._now_playing)
        layout.addLayout(self._build_controls())

        self._search_input = QLineEdit(self)
        self._search_input.setPlaceholderText(SEARCH_PLACEHOLDER)
        self._search_input.returnPressed.connect(self._start_search)
        layout.addWidget(self._search_input)

        self._status_label = QLabel("", self)
        self._status_label.setProperty("role", "muted")
        layout.addWidget(self._status_label)
        layout.addWidget(self._build_tabs(), 1)

    def _build_controls(self) -> QHBoxLayout:
        controls = QHBoxLayout()
        controls.setSpacing(WIDGET_SPACING)
        self._previous_button = self._control_button(PREVIOUS_ICON, "Anterior")
        self._play_button = self._control_button(PLAY_ICON, "Reproducir")
        self._set_play_button_state(PAUSED_STATE)
        self._next_button = self._control_button(NEXT_ICON, "Siguiente")
        self._previous_button.clicked.connect(self._handle_previous_clicked)
        self._play_button.clicked.connect(self._handle_play_clicked)
        self._next_button.clicked.connect(self._handle_next_clicked)
        controls.addWidget(self._previous_button)
        controls.addWidget(self._play_button)
        controls.addWidget(self._next_button)

        self._volume_slider = QSlider(Qt.Orientation.Horizontal, self)
        self._volume_slider.setRange(VOLUME_MIN, VOLUME_MAX)
        self._volume_slider.setToolTip("Volumen")
        self._volume_slider.valueChanged.connect(self._on_volume_changed)
        self._volume_slider.sliderReleased.connect(self._on_volume_released)
        controls.addWidget(self._volume_slider)
        return controls

    def _control_button(self, icon: str, tooltip: str) -> QPushButton:
        button = QPushButton(self)
        button.setProperty("variant", "icon")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFixedSize(CONTROL_SIZE, CONTROL_SIZE)
        button.setIcon(
            icon_for(icon, WIDGET_ACCENTS["music"], CONTROL_ICON_SIZE, self.devicePixelRatioF())
        )
        button.setIconSize(QSize(CONTROL_ICON_SIZE, CONTROL_ICON_SIZE))
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        return button

    def _set_play_button_state(self, state: str) -> None:
        """Actualiza el estado y el icono del botón de reproducción."""
        self._play_button.setProperty("state", state)
        icon = PAUSE_ICON if state == PLAYING_STATE else PLAY_ICON
        self._play_button.setIcon(
            icon_for(icon, WIDGET_ACCENTS["music"], CONTROL_ICON_SIZE, self.devicePixelRatioF())
        )

    def _build_tabs(self) -> QTabWidget:
        tabs = QTabWidget(self)
        self._results_stack = QStackedWidget(tabs)
        self._results_scroll = QScrollArea(self._results_stack)
        self._results_scroll.setWidgetResizable(True)
        self._results_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._results_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._results_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._results_container = QWidget(self._results_scroll)
        self._results_container.setObjectName(SCROLL_CONTENT_NAME)
        self._results_layout = QVBoxLayout(self._results_container)
        self._results_layout.setContentsMargins(0, 0, 0, 0)
        self._results_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._results_scroll.setWidget(self._results_container)
        self._results_stack.addWidget(self._results_scroll)

        self._empty_view = QWidget(self._results_stack)
        empty_layout = QVBoxLayout(self._empty_view)
        empty_layout.setContentsMargins(0, 0, 0, 0)
        empty_layout.addStretch()
        self._empty_label = QLabel(EMPTY_RESULTS_MESSAGE, self._empty_view)
        self._empty_label.setProperty("role", "muted")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setWordWrap(True)
        empty_layout.addWidget(self._empty_label)
        empty_layout.addStretch()
        self._results_stack.addWidget(self._empty_view)

        self._missing_key_view = StateView("!", MISSING_KEY_MESSAGE, self._results_stack)
        self._results_stack.addWidget(self._missing_key_view)

        self._searching_view = StateView("…", SEARCHING_MESSAGE, self._results_stack)
        self._results_stack.addWidget(self._searching_view)

        self._search_error_view = StateView("!", SEARCH_ERROR_MESSAGE, self._results_stack)
        self._search_error_view.set_retry_callback(self._retry_search)
        self._results_stack.addWidget(self._search_error_view)
        self._results_page = self._empty_view
        results_tab = QWidget(tabs)
        results_layout = QVBoxLayout(results_tab)
        results_layout.setContentsMargins(0, 0, 0, 0)
        results_layout.addWidget(self._results_stack)
        tabs.addTab(results_tab, "Resultados")

        self._queue_list = QListWidget(tabs)
        self._queue_list.setAlternatingRowColors(False)
        self._queue_list.itemClicked.connect(self._on_queue_item_clicked)
        self._queue_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._queue_list.customContextMenuRequested.connect(self._show_queue_menu)
        queue_tab = QWidget(tabs)
        queue_layout = QVBoxLayout(queue_tab)
        queue_layout.setContentsMargins(0, 0, 0, 0)
        queue_layout.addWidget(self._queue_list)
        tabs.addTab(queue_tab, "Cola (0)")
        self._queue_tab = tabs
        return tabs

    def _connect_player(self) -> None:
        state_signal = getattr(self._player, "state_changed", None)
        error_signal = getattr(self._player, "error", None)
        if state_signal is not None:
            state_signal.connect(self._on_player_state)
        if error_signal is not None:
            error_signal.connect(self._on_player_error)

    def _has_api_key(self) -> bool:
        if not hasattr(self._search, "_api_key"):
            return True
        return bool(getattr(self._search, "_api_key", None))

    def _show_empty_results(self, query: str | None = None) -> None:
        message = EMPTY_RESULTS_MESSAGE if query is None else f"Sin resultados para «{query}»"
        self._empty_label.setText(message)
        self._show_results_page(self._empty_view)

    def _show_missing_key(self) -> None:
        self._show_results_page(self._missing_key_view)
        self._status_label.setText(MISSING_KEY_MESSAGE)

    def _show_results_page(self, page: QWidget) -> None:
        """Muestra una página de la pestaña de resultados y la recuerda."""
        self._results_page = page
        self._results_stack.setCurrentWidget(page)

    def _restore_results_page(self) -> None:
        self._results_stack.setCurrentWidget(self._results_page or self._empty_view)

    def search(self, query: str) -> None:
        """Ejecuta una búsqueda desde la interfaz."""
        self._search_input.setText(query)
        self._start_search()

    def _start_search(self) -> None:
        query = self._search_input.text().strip()
        if not query:
            return
        self._last_query = query
        self._results_stack.setCurrentWidget(self._searching_view)
        self._status_label.setText(SEARCHING_MESSAGE)
        run_in_thread(
            self._search.search,
            query,
            on_success=self._show_results,
            on_error=self._handle_search_error,
        )

    @Slot()
    def _retry_search(self) -> None:
        """Repite la última búsqueda después de un error."""
        if self._last_query:
            self.search(self._last_query)

    def _show_results(self, results: object) -> None:
        if not isinstance(results, list) or not all(
            isinstance(result, VideoResult) for result in results
        ):
            self._show_search_error("La respuesta de YouTube no es válida")
            return
        self._clear_results()
        for video in results:
            item = ResultItem(video, self._images, self.play_now, self.add_to_queue)
            self._results_layout.addWidget(item)
            self._results_items.append(item)
        if results:
            self._show_results_page(self._results_scroll)
            self._status_label.setText(f"{len(results)} resultado(s)")
        else:
            query = self._search_input.text().strip()
            self._show_empty_results(query)
            self._status_label.setText("Sin resultados")

    def _clear_results(self) -> None:
        while self._results_layout.count():
            item = self._results_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._results_items.clear()

    def _handle_search_error(self, message: str) -> None:
        if MISSING_KEY_MESSAGE in message:
            self._show_missing_key()
        elif "cuota" in message.casefold():
            self._status_label.setText(QUOTA_MESSAGE)
            self._restore_results_page()
        else:
            self._show_search_error(message)

    def _show_search_error(self, message: str) -> None:
        """Muestra el error de búsqueda con su acción de reintento."""
        detail = f"{SEARCH_ERROR_MESSAGE}: {message}" if message else SEARCH_ERROR_MESSAGE
        self._search_error_view.set_message(detail)
        self._results_stack.setCurrentWidget(self._search_error_view)

    def play_now(self, video: VideoResult) -> None:
        """Selecciona un vídeo y lo reproduce inmediatamente."""
        self._queue.play_now(video)
        self._load_current(video)
        self._update_queue_tab()

    def add_to_queue(self, video: VideoResult) -> None:
        """Añade un vídeo al final de la cola."""
        self._queue.add(video)
        self._update_queue_tab()

    def _load_current(self, video: VideoResult) -> None:
        self._player.load_video(video.video_id)
        self._now_playing.set_full_text(video.title)
        self._status_label.setText("Reproduciendo")

    @Slot(bool)
    def _handle_previous_clicked(self, _checked: bool = False) -> None:
        self._previous_video()

    @Slot(bool)
    def _handle_play_clicked(self, _checked: bool = False) -> None:
        if self._play_button.property("state") == PLAYING_STATE:
            self._player.pause()
        else:
            self._player.play()

    @Slot(bool)
    def _handle_next_clicked(self, _checked: bool = False) -> None:
        self._next_video()

    def _previous_video(self) -> None:
        video = self._queue.previous()
        if video is not None:
            self._load_current(video)
            self._update_queue_tab()

    def _next_video(self) -> None:
        video = self._queue.next()
        if video is not None:
            self._load_current(video)
            self._update_queue_tab()

    @Slot(QListWidgetItem)
    def _on_queue_item_clicked(self, item: QListWidgetItem) -> None:
        row = self._queue_list.row(item)
        video = self._queue.play_index(row)
        self._load_current(video)
        self._update_queue_tab()

    @Slot(QPoint)
    def _show_queue_menu(self, position: QPoint) -> None:
        item = self._queue_list.itemAt(position)
        if item is None:
            return
        row = self._queue_list.row(item)
        menu = QMenu(self)
        remove_action = menu.addAction("Quitar de la cola")
        if menu.exec(self._queue_list.mapToGlobal(position)) == remove_action:
            self._queue.remove(row)
            self._update_queue_tab()

    @Slot(int)
    def _on_player_state(self, state: int) -> None:
        button_state = PLAYING_STATE if state in PLAYING_STATES else PAUSED_STATE
        self._set_play_button_state(button_state)
        if state == 0:
            next_video = self._queue.next()
            if next_video is not None:
                self._load_current(next_video)
                self._update_queue_tab()
            else:
                self._status_label.setText("Fin de la cola")

    @Slot(int)
    def _on_player_error(self, error: int) -> None:
        if error in (101, 150):
            self._status_label.setText("Este vídeo no permite reproducción embebida")
            next_video = self._queue.next()
            if next_video is not None:
                self._load_current(next_video)
                self._update_queue_tab()

    @Slot(int)
    def _on_volume_changed(self, volume: int) -> None:
        self._player.set_volume(volume)

    @Slot()
    def _on_volume_released(self) -> None:
        """Guarda el volumen en las preferencias al soltar el slider."""
        self._prefs.music.volume = self._volume_slider.value()
        self._persist_prefs()

    def _update_queue_tab(self) -> None:
        self._queue_tab.setTabText(QUEUE_TAB_INDEX, f"Cola ({len(self._queue.items)})")
        self._queue_list.clear()
        for index, video in enumerate(self._queue.items):
            prefix = "▶ " if index == self._queue.current_index else ""
            item = QListWidgetItem(f"{prefix}{video.title} — {video.channel}")
            if index == self._queue.current_index:
                item.setForeground(QBrush(QColor(COLORS["accent"])))
            self._queue_list.addItem(item)
