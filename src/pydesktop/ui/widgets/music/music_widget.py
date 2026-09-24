"""Widget de música con reproductor, búsqueda y cola."""

from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt, Slot
from PySide6.QtGui import QBrush, QColor, QFontMetrics, QResizeEvent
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
    QSizePolicy,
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
from ...components.state_view import StateView
from ...theme.tokens import COLORS
from .player_view import PlayerView
from .result_item import ResultItem

PLAYER_MIN_HEIGHT = 240
VOLUME_MIN = 0
VOLUME_MAX = 100
CONTROL_SIZE = 44
PLAY_ICON = "\u25b6"
PAUSE_ICON = "\u23f8"
WIDGET_SPACING = 8
SEARCH_PLACEHOLDER = "Buscar en YouTube"
MISSING_KEY_MESSAGE = "Añade PYDESKTOP_YOUTUBE_API_KEY a tu .env"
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
        self.setObjectName("MusicWidget")
        self._build_ui()
        self._connect_player()
        self._volume_slider.blockSignals(True)
        self._volume_slider.setValue(self._prefs.music.volume)
        self._volume_slider.blockSignals(False)
        self._player.set_volume(self._prefs.music.volume)
        if not self._has_api_key():
            self._show_missing_key()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(WIDGET_SPACING)

        self._player.setMinimumHeight(PLAYER_MIN_HEIGHT)
        layout.addWidget(self._player, 1)

        self._now_playing_full_text = "Nada reproduciéndose"
        self._now_playing = QLabel(self._now_playing_full_text, self)
        self._now_playing.setProperty("role", "body")
        self._now_playing.setWordWrap(False)
        self._now_playing.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._now_playing.setToolTip(self._now_playing_full_text)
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

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Recalcula el título reproducido al cambiar el ancho."""
        super().resizeEvent(event)
        if hasattr(self, "_now_playing"):
            self._update_now_playing_text()

    def _update_now_playing_text(self) -> None:
        width = max(1, self._now_playing.width())
        metrics = QFontMetrics(self._now_playing.font())
        self._now_playing.setText(
            metrics.elidedText(self._now_playing_full_text, Qt.TextElideMode.ElideRight, width)
        )
        self._now_playing.setToolTip(self._now_playing_full_text)

    def _build_controls(self) -> QHBoxLayout:
        controls = QHBoxLayout()
        controls.setSpacing(WIDGET_SPACING)
        self._previous_button = self._control_button("\u23ee", "Anterior")
        self._play_button = self._control_button(PLAY_ICON, "Reproducir")
        self._next_button = self._control_button("\u23ed", "Siguiente")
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
        controls.addWidget(self._volume_slider)
        return controls

    def _control_button(self, text: str, tooltip: str) -> QPushButton:
        button = QPushButton(text, self)
        button.setProperty("variant", "icon")
        button.setFixedSize(CONTROL_SIZE, CONTROL_SIZE)
        button.setStyleSheet("font-size: 20px;")
        button.setToolTip(tooltip)
        return button

    def _build_tabs(self) -> QTabWidget:
        tabs = QTabWidget(self)
        self._results_stack = QStackedWidget(tabs)
        self._results_scroll = QScrollArea(self._results_stack)
        self._results_scroll.setWidgetResizable(True)
        self._results_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._results_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._results_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._results_container = QWidget(self._results_scroll)
        self._results_layout = QVBoxLayout(self._results_container)
        self._results_layout.setContentsMargins(0, 0, 0, 0)
        self._results_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._results_scroll.setWidget(self._results_container)
        self._results_stack.addWidget(self._results_scroll)

        self._missing_key_view = StateView("!", MISSING_KEY_MESSAGE, self._results_stack)
        self._results_stack.addWidget(self._missing_key_view)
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

    def _show_missing_key(self) -> None:
        self._results_stack.setCurrentWidget(self._missing_key_view)
        self._status_label.setText(MISSING_KEY_MESSAGE)

    def search(self, query: str) -> None:
        """Ejecuta una búsqueda desde la interfaz."""
        self._search_input.setText(query)
        self._start_search()

    def _start_search(self) -> None:
        query = self._search_input.text().strip()
        if not query:
            return
        self._results_stack.setCurrentWidget(self._results_scroll)
        self._status_label.setText("Buscando…")
        run_in_thread(
            self._search.search,
            query,
            on_success=self._show_results,
            on_error=self._handle_search_error,
        )

    def _show_results(self, results: object) -> None:
        if not isinstance(results, list) or not all(
            isinstance(result, VideoResult) for result in results
        ):
            self._status_label.setText("La respuesta de YouTube no es válida")
            return
        self._clear_results()
        for video in results:
            item = ResultItem(video, self._images, self.play_now, self.add_to_queue)
            self._results_layout.addWidget(item)
            self._results_items.append(item)
        if not results:
            self._results_layout.addWidget(QLabel("No se encontraron vídeos", self))
        self._results_stack.setCurrentWidget(self._results_scroll)
        self._status_label.setText(f"{len(results)} resultado(s)")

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
            self._status_label.setText("La cuota de YouTube se ha agotado")
        else:
            self._status_label.setText(message)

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
        self._now_playing_full_text = video.title
        self._update_now_playing_text()
        self._status_label.setText("Reproduciendo")

    @Slot(bool)
    def _handle_previous_clicked(self, _checked: bool = False) -> None:
        self._previous_video()

    @Slot(bool)
    def _handle_play_clicked(self, _checked: bool = False) -> None:
        if self._play_button.text() == PAUSE_ICON:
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
        self._play_button.setText(PAUSE_ICON if state in (1, 3) else PLAY_ICON)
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
        self._prefs.music.volume = volume
        self._player.set_volume(volume)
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
