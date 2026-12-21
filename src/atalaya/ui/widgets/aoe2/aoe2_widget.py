"""Widget de partidas y clasificación de Age of Empires II."""

from collections.abc import Callable
from datetime import UTC, datetime

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QCloseEvent, QShowEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QLabel,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ....config import Prefs
from ....core.workers import Worker, run_in_thread
from ....services.aoe2.client import SPAIN_COUNTRY, Aoe2CompanionClient
from ....services.aoe2.live_store import LiveMatchStore
from ....services.aoe2.models import LeaderboardPlayer, LiveMatch
from ....services.aoe2.urls import build_ongoing_socket_url
from ...components.card import Card
from ...components.chip import Chip
from ...theme.sheets import dot_sheet
from ...theme.tokens import COLORS, DOT_MEDIUM, SPACE_XS, SPLITTER_THICKNESS, WIDGET_ACCENTS
from .live_socket import OngoingMatchesSocket
from .match_card import MatchCard
from .ranks import active_scope
from .top_players_list import TopPlayersList

SECONDS_TO_MS = 1_000
MINUTE_SECONDS = 60
DEBOUNCE_MS = 300
ELAPSED_INTERVAL_MS = 30 * SECONDS_TO_MS
STATUS_DOT_NAME = "Aoe2SocketStatus"
STATUS_DOT_SIZE = DOT_MEDIUM
SCROLL_CONTENT_NAME = "ScrollAreaContent"
SPLITTER_TOP_SIZE = 600
SPLITTER_BOTTOM_SIZE = 400
SPLITTER_TOP_STRETCH = 3
SPLITTER_BOTTOM_STRETCH = 2
SCOPE_SPACING = SPACE_XS
SCOPE_OPTIONS = (("Global", None), ("España", SPAIN_COUNTRY))
NO_RANK = 1 << 30
LOADING_MESSAGE = "Actualizando clasificación…"
INVALID_PLAYERS_MESSAGE = "La clasificación de AoE2 no es válida."
STATUS_COLORS = {
    "connecting": COLORS["warning"],
    "connected": COLORS["success"],
    "reconnecting": COLORS["warning"],
    "disconnected": COLORS["danger"],
}
STATUS_TOOLTIPS = {
    "connecting": "Conectando",
    "connected": "Conectado",
    "reconnecting": "Reconectando",
    "disconnected": "Desconectado",
}


class Aoe2Widget(Card):
    """Compone las partidas en directo y la clasificación vigilada."""

    def __init__(
        self,
        client: Aoe2CompanionClient,
        prefs: Prefs,
        persist_prefs: Callable[[], None],
        socket: OngoingMatchesSocket | None = None,
    ) -> None:
        super().__init__(
            "AoE2 en directo",
            accent=WIDGET_ACCENTS["aoe2"],
            icon="sword",
        )
        self._client = client
        self._prefs = prefs
        self._persist_prefs = persist_prefs
        self._socket = socket if socket is not None else OngoingMatchesSocket(self)
        self._store = LiveMatchStore()
        self._players: list[LeaderboardPlayer] = []
        self._rank_by_profile: dict[int, int] = {}
        self._rank_country_by_profile: dict[int, int] = {}
        self._watch_profile_ids = set(prefs.aoe2.watch_profile_ids)
        self._subscribed_profile_ids: set[int] = set()
        self._socket_started = False
        self._match_cards: list[MatchCard] = []
        self._worker: Worker | None = None
        self._loading = False
        self._started = False
        self._closed = False

        self._build_header_actions()
        self._build_content()
        self._build_timers()
        self._connect_socket()
        self._render_matches()
        self._set_socket_status("disconnected")
        self.show_loading(LOADING_MESSAGE)

    @property
    def _scope_country(self) -> str | None:
        """País vigilado, o ``None`` en el ámbito mundial."""
        return active_scope(self._prefs.aoe2.country_filter)

    def _build_header_actions(self) -> None:
        self._scope_group, self._scope_chips = self._build_scope_selector()
        self._status_dot = QLabel(self)
        self._status_dot.setObjectName(STATUS_DOT_NAME)
        self._status_dot.setFixedSize(STATUS_DOT_SIZE, STATUS_DOT_SIZE)
        self._live_count_label = QLabel("0 en directo", self)
        self._live_count_label.setProperty("role", "body")
        actions = self.header_actions_layout()
        for chip in self._scope_chips:
            actions.addWidget(chip)
        actions.addSpacing(SCOPE_SPACING)
        actions.addWidget(self._status_dot)
        actions.addWidget(self._live_count_label)

    def _build_scope_selector(self) -> tuple[QButtonGroup, list[Chip]]:
        """Construye el selector de dos segmentos con el ámbito guardado marcado."""
        group = QButtonGroup(self)
        group.setExclusive(True)
        chips: list[Chip] = []
        for label, country in SCOPE_OPTIONS:
            chip = Chip(label, None, self)
            chip.setProperty("scope", country or "")
            group.addButton(chip)
            chips.append(chip)
        segment_width = max(chip.sizeHint().width() for chip in chips)
        for chip in chips:
            chip.setFixedWidth(segment_width)
            chip.clicked.connect(self._handle_scope_clicked)
        active = active_scope(self._prefs.aoe2.country_filter)
        for chip, (_, country) in zip(chips, SCOPE_OPTIONS, strict=True):
            chip.setChecked(country == active)
        return group, chips

    def _set_scope_enabled(self, enabled: bool) -> None:
        """Attenúa el selector mientras el widget está descargando."""
        for chip in self._scope_chips:
            chip.setEnabled(enabled)

    def _handle_scope_clicked(self, _checked: bool = False) -> None:
        """Guarda el ámbito elegido y descarga la clasificación de ese ámbito.

        Pulsar el segmento que ya está activo no hace nada: el guardián de
        ``refresh`` descartaría la descarga en silencio y el usuario no sabría
        por qué no pasa nada.
        """
        chip = self.sender()
        if chip not in self._scope_chips:
            return
        country = str(chip.property("scope")) or None
        if country == active_scope(self._prefs.aoe2.country_filter):
            return
        self._prefs.aoe2.country_filter = country
        self._persist_prefs()
        self.refresh()

    def _build_content(self) -> None:
        self._splitter = QSplitter(Qt.Orientation.Vertical, self)
        self._splitter.setChildrenCollapsible(False)
        self._splitter.setHandleWidth(SPLITTER_THICKNESS)

        self._matches_scroll = QScrollArea(self._splitter)
        self._matches_scroll.setWidgetResizable(True)
        self._matches_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._matches_scroll.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._matches_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._matches_container = QWidget(self._matches_scroll)
        self._matches_container.setObjectName(SCROLL_CONTENT_NAME)
        self._matches_layout = QVBoxLayout(self._matches_container)
        self._matches_layout.setContentsMargins(0, 0, 0, 0)
        self._matches_layout.setSpacing(SPACE_XS)
        self._matches_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._matches_scroll.setWidget(self._matches_container)

        self._top_players = TopPlayersList(self._splitter)
        self._splitter.addWidget(self._matches_scroll)
        self._splitter.addWidget(self._top_players)
        self._splitter.setStretchFactor(0, SPLITTER_TOP_STRETCH)
        self._splitter.setStretchFactor(1, SPLITTER_BOTTOM_STRETCH)
        self._splitter.setSizes([SPLITTER_TOP_SIZE, SPLITTER_BOTTOM_SIZE])
        self.set_content(self._splitter)

    def _build_timers(self) -> None:
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.timeout.connect(self._render_matches)

        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(ELAPSED_INTERVAL_MS)
        self._elapsed_timer.timeout.connect(self._update_elapsed)
        self._elapsed_timer.start()

        refresh_ms = (
            max(1, self._prefs.aoe2.leaderboard_refresh_minutes) * MINUTE_SECONDS * SECONDS_TO_MS
        )
        self._leaderboard_timer = QTimer(self)
        self._leaderboard_timer.setInterval(refresh_ms)
        self._leaderboard_timer.timeout.connect(self.refresh)
        self._leaderboard_timer.start()

    def _connect_socket(self) -> None:
        self._socket.message_received.connect(self.handle_message)
        self._socket.status_changed.connect(self._handle_socket_status)
        self.destroyed.connect(self._socket.stop)

    @Slot()
    def refresh(self) -> None:
        """Actualiza la clasificación fuera del hilo de interfaz."""
        if self._loading or self._closed:
            return
        self._loading = True
        self._started = True
        self.show_loading(LOADING_MESSAGE)
        self._set_scope_enabled(False)
        self._worker = run_in_thread(
            self._client.fetch_top_players,
            self._prefs.aoe2.leaderboard_id,
            self._prefs.aoe2.top_n,
            self._scope_country,
            on_success=self._handle_players,
            on_error=self._handle_players_error,
        )

    def _handle_players(self, result: object) -> None:
        self._finish_loading()
        if self._closed:
            return
        if not isinstance(result, list) or not all(
            isinstance(player, LeaderboardPlayer) for player in result
        ):
            self.show_error(INVALID_PLAYERS_MESSAGE, self.refresh)
            return

        self._players = list(result)
        self._rank_by_profile = {player.profile_id: player.rank for player in self._players}
        self._rank_country_by_profile = {
            player.profile_id: player.rank_country
            for player in self._players
            if player.rank_country is not None
        }
        self._top_players.set_players(self._players, scope_country=self._scope_country)
        self._update_subscribed_profiles()
        self.show_content()
        self._render_matches()

    def _handle_players_error(self, message: str) -> None:
        self._finish_loading()
        if self._closed:
            return
        self.show_error(message or "No se pudo actualizar la clasificación de AoE2.", self.refresh)

    def _finish_loading(self) -> None:
        self._worker = None
        self._loading = False
        self._set_scope_enabled(True)

    def _update_subscribed_profiles(self) -> None:
        profile_ids = {player.profile_id for player in self._players} | self._watch_profile_ids
        if self._socket_started and profile_ids == self._subscribed_profile_ids:
            return
        if self._socket_started:
            self._store.clear()
        self._subscribed_profile_ids = profile_ids
        url = build_ongoing_socket_url(profile_ids, self._prefs.aoe2.language)
        if self._socket_started:
            self._socket.restart(url)
        else:
            self._socket.start(url)
        self._socket_started = True

    @Slot(str)
    def handle_message(self, raw: str) -> None:
        """Aplica un mensaje del socket y agrupa los refrescos visuales."""
        if self._closed:
            return
        if self._store.apply_message(raw):
            self._render_timer.start(DEBOUNCE_MS)

    @Slot(str)
    def _handle_socket_status(self, status: str) -> None:
        if not self._closed:
            self._set_socket_status(status)

    def _set_socket_status(self, status: str) -> None:
        color = STATUS_COLORS.get(status, COLORS["danger"])
        tooltip = STATUS_TOOLTIPS.get(status, STATUS_TOOLTIPS["disconnected"])
        self._status_dot.setStyleSheet(dot_sheet(STATUS_DOT_NAME, color, STATUS_DOT_SIZE))
        self._status_dot.setToolTip(tooltip)
        self._status_dot.setAccessibleName(tooltip)

    def _render_matches(self) -> None:
        self._clear_match_cards()
        now = datetime.now(UTC)
        matches = sorted(self._store.matches(), key=self._match_sort_key)
        for match in matches:
            card = MatchCard(
                match,
                self._rank_by_profile,
                self._watch_profile_ids,
                now,
                self._matches_container,
                rank_country_by_profile=self._rank_country_by_profile,
                scope_country=self._scope_country,
            )
            self._matches_layout.addWidget(card)
            self._match_cards.append(card)
        if not matches:
            empty_label = QLabel("No hay partidas en directo", self._matches_container)
            empty_label.setProperty("role", "muted")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._matches_layout.addWidget(empty_label)
        self._update_live_status()

    def _match_sort_key(self, match: LiveMatch) -> tuple[bool, int, int]:
        watched = any(player.profile_id in self._watch_profile_ids for player in match.players)
        ranks = [self._player_rank(player.profile_id, player.rank) for player in match.players]
        best_rank = min(ranks, default=NO_RANK)
        return (not watched, best_rank, match.match_id)

    def _player_rank(self, profile_id: int, live_rank: int | None) -> int:
        if live_rank is not None:
            return live_rank
        return self._rank_by_profile.get(profile_id, NO_RANK)

    def _clear_match_cards(self) -> None:
        while self._matches_layout.count():
            item = self._matches_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._match_cards.clear()

    def _update_live_status(self) -> None:
        playing_profile_ids = self._store.playing_profile_ids()
        self._live_count_label.setText(f"{len(self._store.matches())} en directo")
        self._top_players.set_playing_profile_ids(playing_profile_ids)

    def _update_elapsed(self) -> None:
        now = datetime.now(UTC)
        for card in self._match_cards:
            card.set_now(now)

    def showEvent(self, event: QShowEvent) -> None:
        """Inicia la primera descarga cuando se muestra el widget."""
        super().showEvent(event)
        if not self._started:
            self.refresh()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Detiene timers y socket al cerrar el widget."""
        if not self._closed:
            self._closed = True
            self._render_timer.stop()
            self._elapsed_timer.stop()
            self._leaderboard_timer.stop()
            self._socket.stop()
        super().closeEvent(event)
