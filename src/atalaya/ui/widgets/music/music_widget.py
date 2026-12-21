"""Widget de música con reproductor, búsqueda, cola y radio automática."""

from collections.abc import Callable

from PySide6.QtCore import QPoint, QSize, Qt, Signal, Slot
from PySide6.QtGui import QBrush, QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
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
from ....services.youtube.api import MISSING_KEY_TEXT
from ....services.youtube.models import VideoResult
from ....services.youtube.queue import PlayQueue
from ....services.youtube.search import YouTubeSearchClient
from ....services.youtube.videos import YouTubeVideosClient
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
RADIO_ICON = "radio"
PLAYING_STATES = (1, 3)
EMBED_ERRORS = (101, 150)
PLAYING_STATE = "playing"
PAUSED_STATE = "paused"
WIDGET_SPACING = SPACE_XS
SCROLL_CONTENT_NAME = "ScrollAreaContent"
SEARCH_PLACEHOLDER = "Buscar en YouTube"
MISSING_KEY_MESSAGE = MISSING_KEY_TEXT
CONFIGURE_KEY_TEXT = "Configurar clave"
EMPTY_RESULTS_MESSAGE = "Busca un artista o una canción"
SEARCHING_MESSAGE = "Buscando…"
SEARCH_ERROR_MESSAGE = "No se pudo buscar en YouTube"
QUOTA_MESSAGE = "La cuota de YouTube se ha agotado"
QUEUE_TAB_INDEX = 1

# Los dos modos de reproducción son excluyentes: en cola manda PlayQueue y en
# radio manda la lista que lleva el reproductor. Nunca los dos a la vez.
QUEUE_MODE = "queue"
RADIO_MODE = "radio"
QUEUE_TAB_TITLE = "Cola"
RADIO_TAB_TITLE = "Radio"
QUEUE_END_MESSAGE = "Fin de la cola"
EMBED_ERROR_MESSAGE = "Este vídeo no permite reproducción embebida"
CURRENT_MARKER = "▶ "
RADIO_BUTTON_TOOLTIP = "Radio"
AUTOPLAY_LABEL = "Auto"
AUTOPLAY_TOOLTIP = "Seguir con el Mix automático al acabar la cola"
RADIO_STATUS_MESSAGE = "Mix automático"
RADIO_TITLES_ERROR = "No se pudieron cargar los títulos del mix"
# La miniatura sale de la relación 16:9 del ancho, como la de ResultItem.
RADIO_THUMBNAIL_WIDTH = 6 * SPACE_XS
RADIO_THUMBNAIL_HEIGHT = 27


class MusicWidget(QWidget):
    """Compone el reproductor, los controles, la búsqueda y la cola o la radio."""

    settings_requested = Signal()

    def __init__(
        self,
        search: YouTubeSearchClient,
        videos: YouTubeVideosClient,
        images: ImageLoader,
        prefs: Prefs,
        persist_prefs: Callable[[], None],
        player: PlayerView | None = None,
    ) -> None:
        super().__init__()
        self._search = search
        self._videos = videos
        self._images = images
        self._prefs: Prefs = prefs
        self._persist_prefs = persist_prefs
        self._player = player if player is not None else PlayerView()
        self._queue = PlayQueue()
        self._mode = QUEUE_MODE
        self._radio_ids: tuple[str, ...] = ()
        self._radio_videos: dict[str, VideoResult] = {}
        self._radio_index: int | None = None
        self._radio_metadata_pending = False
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
        self._update_radio_button()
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
        self._radio_button = self._control_button(RADIO_ICON, RADIO_BUTTON_TOOLTIP)
        self._previous_button.clicked.connect(self._handle_previous_clicked)
        self._play_button.clicked.connect(self._handle_play_clicked)
        self._next_button.clicked.connect(self._handle_next_clicked)
        self._radio_button.clicked.connect(self._handle_radio_clicked)
        controls.addWidget(self._previous_button)
        controls.addWidget(self._play_button)
        controls.addWidget(self._next_button)
        controls.addWidget(self._radio_button)

        # El interruptor se construye antes que el slider para que el recorrido con
        # Tab siga el orden visual: los controles de la fila se crean de izquierda
        # a derecha porque tab_order_controls solo desempata por construcción.
        self._autoplay_check = QCheckBox(AUTOPLAY_LABEL, self)
        self._autoplay_check.setToolTip(AUTOPLAY_TOOLTIP)
        self._autoplay_check.setAccessibleName(AUTOPLAY_TOOLTIP)
        self._autoplay_check.blockSignals(True)
        self._autoplay_check.setChecked(self._prefs.music.autoplay_radio)
        self._autoplay_check.blockSignals(False)
        self._autoplay_check.toggled.connect(self._on_autoplay_toggled)
        controls.addWidget(self._autoplay_check)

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
        self._missing_key_view.set_retry_callback(self.settings_requested.emit, CONFIGURE_KEY_TEXT)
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
        self._queue_list.setIconSize(QSize(RADIO_THUMBNAIL_WIDTH, RADIO_THUMBNAIL_HEIGHT))
        self._queue_list.itemClicked.connect(self._on_queue_item_clicked)
        self._queue_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._queue_list.customContextMenuRequested.connect(self._show_queue_menu)
        queue_tab = QWidget(tabs)
        queue_layout = QVBoxLayout(queue_tab)
        queue_layout.setContentsMargins(0, 0, 0, 0)
        queue_layout.addWidget(self._queue_list)
        tabs.addTab(queue_tab, f"{QUEUE_TAB_TITLE} (0)")
        self._queue_tab = tabs
        return tabs

    def _connect_player(self) -> None:
        state_signal = getattr(self._player, "state_changed", None)
        error_signal = getattr(self._player, "error", None)
        playlist_signal = getattr(self._player, "playlist_changed", None)
        if state_signal is not None:
            state_signal.connect(self._on_player_state)
        if error_signal is not None:
            error_signal.connect(self._on_player_error)
        if playlist_signal is not None:
            playlist_signal.connect(self._on_playlist_changed)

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
        self._leave_radio()
        self._queue.play_now(video)
        self._load_current(video)
        self._update_queue_tab()

    def add_to_queue(self, video: VideoResult) -> None:
        """Añade un vídeo al final de la cola."""
        self._leave_radio()
        self._queue.add(video)
        self._update_queue_tab()

    def _load_current(self, video: VideoResult) -> None:
        self._player.load_video(video.video_id)
        self._now_playing.set_full_text(video.title)
        self._status_label.setText("Reproduciendo")
        self._update_radio_button()

    def _current_video_id(self) -> str | None:
        """Devuelve el identificador de lo que suena, venga de la cola o del mix."""
        radio_index = self._radio_index if self._mode == RADIO_MODE else None
        if radio_index is not None and 0 <= radio_index < len(self._radio_ids):
            return self._radio_ids[radio_index]
        current = self._queue.current
        return current.video_id if current is not None else None

    def _update_radio_button(self) -> None:
        """Enciende el botón de radio solo cuando hay un vídeo que sembrar."""
        self._radio_button.setEnabled(self._current_video_id() is not None)

    def _enter_radio(self, video_id: str) -> None:
        """Arranca el Mix automático de un vídeo y pasa al modo radio."""
        self._mode = RADIO_MODE
        self._radio_ids = ()
        self._radio_videos = {}
        self._radio_index = None
        self._radio_metadata_pending = False
        self._player.start_mix(video_id)
        self._now_playing.set_full_text(RADIO_STATUS_MESSAGE)
        self._status_label.setText(RADIO_STATUS_MESSAGE)
        self._update_queue_tab()

    def _leave_radio(self) -> None:
        """Vuelve al modo cola sin tocar la cola, que sigue como estaba."""
        if self._mode != RADIO_MODE:
            return
        self._mode = QUEUE_MODE
        self._radio_ids = ()
        self._radio_videos = {}
        self._radio_index = None
        self._radio_metadata_pending = False
        self._update_queue_tab()
        self._update_radio_button()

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

    @Slot(bool)
    def _handle_radio_clicked(self, _checked: bool = False) -> None:
        video_id = self._current_video_id()
        if video_id is not None:
            self._enter_radio(video_id)

    def _previous_video(self) -> None:
        if self._mode == RADIO_MODE:
            self._player.previous_video()
            return
        video = self._queue.previous()
        if video is not None:
            self._load_current(video)
            self._update_queue_tab()

    def _next_video(self) -> None:
        if self._mode == RADIO_MODE:
            self._player.next_video()
            return
        video = self._queue.next()
        if video is not None:
            self._load_current(video)
            self._update_queue_tab()

    @Slot(QListWidgetItem)
    def _on_queue_item_clicked(self, item: QListWidgetItem) -> None:
        if self._mode == RADIO_MODE:
            return
        row = self._queue_list.row(item)
        video = self._queue.play_index(row)
        self._load_current(video)
        self._update_queue_tab()

    @Slot(QPoint)
    def _show_queue_menu(self, position: QPoint) -> None:
        if self._mode == RADIO_MODE:
            return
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
        if state != 0:
            return
        if self._mode == RADIO_MODE:
            return
        next_video = self._queue.next()
        if next_video is not None:
            self._load_current(next_video)
            self._update_queue_tab()
            return
        self._start_radio_if_autoplay()

    def _start_radio_if_autoplay(self) -> None:
        """Enciende la radio al acabarse la cola, si el interruptor lo pide."""
        current = self._queue.current
        if self._prefs.music.autoplay_radio and current is not None:
            self._enter_radio(current.video_id)
            return
        self._status_label.setText(QUEUE_END_MESSAGE)

    @Slot(int)
    def _on_player_error(self, error: int) -> None:
        if error not in EMBED_ERRORS:
            return
        self._status_label.setText(EMBED_ERROR_MESSAGE)
        if self._mode == RADIO_MODE:
            return
        next_video = self._queue.next()
        if next_video is not None:
            self._load_current(next_video)
            self._update_queue_tab()

    @Slot(object, int)
    def _on_playlist_changed(self, video_ids: object, index: int) -> None:
        if not isinstance(video_ids, list) or not all(
            isinstance(video_id, str) for video_id in video_ids
        ):
            return
        self._radio_ids = tuple(video_ids)
        self._radio_index = index
        if self._mode != RADIO_MODE:
            return
        self._update_queue_tab()
        self._update_radio_button()
        self._load_radio_metadata()

    def _load_radio_metadata(self) -> None:
        """Pide los metadatos de los identificadores del mix que faltan."""
        missing = [video_id for video_id in self._radio_ids if video_id not in self._radio_videos]
        if not missing or self._radio_metadata_pending:
            return
        self._radio_metadata_pending = True
        run_in_thread(
            self._videos.videos,
            missing,
            on_success=self._on_radio_videos,
            on_error=self._on_radio_videos_error,
        )

    @Slot(object)
    def _on_radio_videos(self, videos: object) -> None:
        self._radio_metadata_pending = False
        if isinstance(videos, dict):
            self._radio_videos.update(
                {
                    video_id: video
                    for video_id, video in videos.items()
                    if isinstance(video, VideoResult)
                }
            )
        self._update_queue_tab()
        self._update_now_playing()

    @Slot(str)
    def _on_radio_videos_error(self, message: str) -> None:
        """Avisa del fallo sin detener el Mix, que sigue sonando."""
        self._radio_metadata_pending = False
        detail = f"{RADIO_TITLES_ERROR}: {message}" if message else RADIO_TITLES_ERROR
        self._status_label.setText(detail)

    def _update_now_playing(self) -> None:
        """Muestra el título de la canción del mix cuando ya se conoce."""
        if self._mode != RADIO_MODE:
            return
        current = self._current_video_id()
        video = self._radio_videos.get(current) if current is not None else None
        self._now_playing.set_full_text(video.title if video is not None else RADIO_STATUS_MESSAGE)

    @Slot(bool)
    def _on_autoplay_toggled(self, checked: bool) -> None:
        self._prefs.music.autoplay_radio = checked
        self._persist_prefs()

    @Slot(int)
    def _on_volume_changed(self, volume: int) -> None:
        self._player.set_volume(volume)

    @Slot()
    def _on_volume_released(self) -> None:
        """Guarda el volumen en las preferencias al soltar el slider."""
        self._prefs.music.volume = self._volume_slider.value()
        self._persist_prefs()

    def _update_queue_tab(self) -> None:
        if self._mode == RADIO_MODE:
            self._queue_tab.setTabText(QUEUE_TAB_INDEX, RADIO_TAB_TITLE)
            self._paint_radio_list()
            return
        self._queue_tab.setTabText(QUEUE_TAB_INDEX, f"{QUEUE_TAB_TITLE} ({len(self._queue.items)})")
        self._queue_list.clear()
        for index, video in enumerate(self._queue.items):
            is_current = index == self._queue.current_index
            prefix = CURRENT_MARKER if is_current else ""
            item = QListWidgetItem(f"{prefix}{video.title} — {video.channel}")
            if is_current:
                item.setForeground(QBrush(QColor(COLORS["accent"])))
            self._queue_list.addItem(item)

    def _paint_radio_list(self) -> None:
        """Pinta el Mix con lo que hay: identificadores primero, títulos después."""
        self._queue_list.clear()
        for row, video_id in enumerate(self._radio_ids):
            video = self._radio_videos.get(video_id)
            is_current = row == self._radio_index
            text = video_id if video is None else f"{video.title} — {video.channel}"
            item = QListWidgetItem(f"{CURRENT_MARKER}{text}" if is_current else text)
            item.setData(Qt.ItemDataRole.UserRole, video_id)
            if is_current:
                item.setForeground(QBrush(QColor(COLORS["accent"])))
            self._queue_list.addItem(item)
            if video is not None and video.thumbnail_url is not None:
                self._images.load(
                    video.thumbnail_url,
                    lambda pixmap, row=row, video_id=video_id: self._set_radio_thumbnail(
                        row, video_id, pixmap
                    ),
                )

    @Slot(int, str, QPixmap)
    def _set_radio_thumbnail(self, row: int, video_id: str, pixmap: QPixmap) -> None:
        """Pone la miniatura en su fila si la fila sigue siendo la misma."""
        item = self._queue_list.item(row)
        if item is None or item.data(Qt.ItemDataRole.UserRole) != video_id:
            return
        item.setIcon(QIcon(pixmap))
