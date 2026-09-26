"""Tarjeta clicable para una partida de Age of Empires II en directo."""

from datetime import UTC, datetime

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ....services.aoe2.models import LiveMatch, LivePlayer
from ....services.aoe2.urls import match_url
from ...components.clickable_card import CARD_PADDING, ClickableCard, passthrough
from ...components.elided_label import ElidedLabel
from ...theme.sheets import CardSurface, fill_sheet, watchable_card_sheet
from ...theme.tokens import COLORS, DOT_SMALL, SPACE_XS, WIDGET_ACCENTS
from .ranks import belongs_to_scope, format_rank, national_rank, world_rank

CARD_OBJECT_NAME = "MatchCard"
PLAYER_DOT_NAME = "MatchPlayerColor"
FIXED_COLUMN_PADDING = 2 * SPACE_XS
SECONDS_PER_MINUTE = 60
STAR_TEXT = "★"
EMPTY_VALUE = "—"
UNKNOWN_MAP = "Mapa desconocido"
UNKNOWN_ELAPSED = "Tiempo n/d"
UNKNOWN_ELO = "ELO n/d"
RANK_SAMPLE_TEXT = "#250"
NATIONAL_RANK_SAMPLE_TEXT = "ES #250"
ELO_SAMPLE_TEXT = "3000"
CIV_SAMPLE_TEXT = "Imperadores"
META_SAMPLE_TEXT = "21 min · ELO 3000"


class MatchCard(ClickableCard):
    """Muestra una partida y abre la URL del jugador mejor clasificado."""

    def __init__(
        self,
        match: LiveMatch,
        rank_by_profile: dict[int, int],
        watch_profile_ids: set[int],
        now: datetime,
        parent: QWidget | None = None,
        *,
        rank_country_by_profile: dict[int, int] | None = None,
        scope_country: str | None = None,
    ) -> None:
        super().__init__(CARD_OBJECT_NAME, parent=parent)
        self._match = match
        self._rank_by_profile = rank_by_profile
        self._rank_country_by_profile = rank_country_by_profile or {}
        self._scope_country = scope_country
        self._watch_profile_ids = watch_profile_ids
        self._now = now
        self._match_url: str | None = self._build_match_url()
        self._rank_width = self._sample_width(
            NATIONAL_RANK_SAMPLE_TEXT if scope_country else RANK_SAMPLE_TEXT
        )
        self._elo_width = self._sample_width(ELO_SAMPLE_TEXT)
        self._civ_width = self._sample_width(CIV_SAMPLE_TEXT)
        self._metadata_width = self._sample_width(META_SAMPLE_TEXT)
        self._apply_watched_state()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(CARD_PADDING, CARD_PADDING, CARD_PADDING, CARD_PADDING)
        layout.setSpacing(SPACE_XS)
        self._build_header(layout, now)
        self._build_teams(layout)

    def _apply_watched_state(self) -> None:
        """Distingue las partidas con un jugador vigilado con un borde de acento."""
        self.setStyleSheet(
            watchable_card_sheet(
                CARD_OBJECT_NAME,
                CardSurface(),
                watched=self._has_watched_player(),
                watch_color=WIDGET_ACCENTS["aoe2"],
            )
        )

    def set_now(self, now: datetime) -> None:
        """Actualiza el tiempo transcurrido mostrado en la cabecera."""
        self._now = now
        self._metadata_label.set_full_text(self._metadata_text(now))

    def activate(self) -> None:
        """Abre la partida con el botón principal del ratón."""
        if self._match_url is not None:
            QDesktopServices.openUrl(QUrl(self._match_url))

    def _build_header(self, layout: QVBoxLayout, now: datetime) -> None:
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(SPACE_XS)

        self._map_label = ElidedLabel(
            self._match.map_name or UNKNOWN_MAP,
            max_lines=1,
            parent=self,
        )
        self._map_label.setStyleSheet(f"color: {WIDGET_ACCENTS['aoe2']}; font-weight: 600;")
        passthrough(self._map_label)
        header.addWidget(self._map_label, 1)

        self._metadata_label = ElidedLabel(
            self._metadata_text(now),
            max_lines=1,
            parent=self,
        )
        self._metadata_label.setFixedWidth(self._metadata_width)
        self._set_muted(self._metadata_label)
        passthrough(self._metadata_label)
        header.addWidget(self._metadata_label)
        layout.addLayout(header)

    def _build_teams(self, layout: QVBoxLayout) -> None:
        self._players_layout = QGridLayout()
        self._players_layout.setContentsMargins(0, 0, 0, 0)
        self._players_layout.setHorizontalSpacing(SPACE_XS)
        self._players_layout.setVerticalSpacing(SPACE_XS)
        self._set_fixed_column(self._players_layout, 0, DOT_SMALL)
        self._set_fixed_column(self._players_layout, 2, self._rank_width)
        self._set_fixed_column(self._players_layout, 3, self._elo_width)
        self._set_fixed_column(self._players_layout, 4, self._civ_width)
        self._players_layout.setColumnStretch(1, 1)

        teams = self._match.teams()
        team_keys = sorted(teams, key=lambda team: (team is None, team or 0))
        row = 0
        for index, team_key in enumerate(team_keys):
            if index:
                self._add_team_separator(row)
                row += 1
            for player in teams[team_key]:
                self._add_player(row, player)
                row += 1
        layout.addLayout(self._players_layout)

    def _add_team_separator(self, row: int) -> None:
        separator = QLabel("vs", self)
        separator.setObjectName("MatchTeamSeparator")
        self._set_muted(separator)
        separator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        passthrough(separator)
        self._players_layout.addWidget(separator, row, 0, 1, 5)

    def _add_player(self, row: int, player: LivePlayer) -> None:
        dot = QFrame(self)
        dot.setObjectName(PLAYER_DOT_NAME)
        dot.setFixedSize(DOT_SMALL, DOT_SMALL)
        dot.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        dot.setStyleSheet(fill_sheet(PLAYER_DOT_NAME, player.color_hex or COLORS["text_muted"]))
        passthrough(dot)
        self._players_layout.addWidget(dot, row, 0, Qt.AlignmentFlag.AlignVCenter)

        name_label = ElidedLabel(self._player_name(player), max_lines=1, parent=self)
        name_label.setObjectName("MatchPlayerName")
        passthrough(name_label)
        self._players_layout.addWidget(name_label, row, 1)

        rank = self._display_rank_for(player)
        rank_label = ElidedLabel(rank, max_lines=1, parent=self)
        rank_label.setObjectName("MatchPlayerRank")
        rank_label.setFixedWidth(self._rank_width)
        if rank == EMPTY_VALUE:
            self._set_muted(rank_label)
        else:
            rank_label.setStyleSheet(f"color: {WIDGET_ACCENTS['aoe2']};")
        passthrough(rank_label)
        self._players_layout.addWidget(rank_label, row, 2, Qt.AlignmentFlag.AlignVCenter)

        elo_label = ElidedLabel(
            str(player.rating) if player.rating is not None else EMPTY_VALUE,
            max_lines=1,
            parent=self,
        )
        elo_label.setObjectName("MatchPlayerElo")
        elo_label.setFixedWidth(self._elo_width)
        self._set_muted(elo_label)
        passthrough(elo_label)
        self._players_layout.addWidget(elo_label, row, 3, Qt.AlignmentFlag.AlignVCenter)

        civ_label = ElidedLabel(player.civ_name or EMPTY_VALUE, max_lines=1, parent=self)
        civ_label.setObjectName("MatchPlayerCivilization")
        civ_label.setFixedWidth(self._civ_width)
        self._set_muted(civ_label)
        passthrough(civ_label)
        self._players_layout.addWidget(civ_label, row, 4, Qt.AlignmentFlag.AlignVCenter)

    def _player_name(self, player: LivePlayer) -> str:
        name = player.name or f"Jugador {player.profile_id}"
        if player.profile_id in self._watch_profile_ids:
            return f"{STAR_TEXT} {name}"
        return name

    def _metadata_text(self, now: datetime) -> str:
        return f"{self._elapsed_text(now)} · {self._average_elo_text()}"

    def _elapsed_text(self, now: datetime) -> str:
        elapsed_seconds = self._elapsed_seconds(now)
        if elapsed_seconds is None:
            return UNKNOWN_ELAPSED
        minutes = max(0, int(elapsed_seconds // SECONDS_PER_MINUTE))
        return f"{minutes} min"

    def _elapsed_seconds(self, now: datetime) -> float | None:
        started = self._match.started
        if started is None:
            return None
        if started.tzinfo is None:
            started = started.replace(tzinfo=UTC)
        if now.tzinfo is None:
            now = now.replace(tzinfo=UTC)
        return (now - started).total_seconds()

    def _average_elo_text(self) -> str:
        if self._match.average_rating is None:
            return UNKNOWN_ELO
        return f"ELO {self._match.average_rating:.0f}"

    def _rank_for(self, player: LivePlayer) -> int | None:
        """Puesto mundial del jugador, para ordenar y para abrir su perfil."""
        return world_rank(player.rank, self._rank_by_profile, player.profile_id)

    def _display_rank_for(self, player: LivePlayer) -> str:
        """Puesto del jugador con el formato de su ámbito, o un guion si se desconoce.

        En el ámbito de un país cae al puesto mundial cuando el jugador no es de ese
        país o su puesto nacional no se conoce, porque el número global sigue siendo
        mejor que un guion y que un puesto que no es de esta clasificación.
        """
        if belongs_to_scope(player.country, self._scope_country):
            rank = national_rank(
                player.rank_country,
                self._rank_country_by_profile,
                player.profile_id,
            )
            if rank is not None:
                return format_rank(rank, national=True)
        return format_rank(self._rank_for(player))

    def _has_watched_player(self) -> bool:
        return any(player.profile_id in self._watch_profile_ids for player in self._match.players)

    def _build_match_url(self) -> str | None:
        best_player = self._best_player()
        if best_player is None:
            return None
        return match_url(best_player.profile_id, self._match.match_id)

    def _best_player(self) -> LivePlayer | None:
        ranked_players = [(self._rank_for(player), player) for player in self._match.players]
        if not ranked_players:
            return None
        return min(
            ranked_players,
            key=lambda item: (item[0] is None, item[0] if item[0] is not None else 0),
        )[1]

    def _sample_width(self, sample: str) -> int:
        return self.fontMetrics().horizontalAdvance(sample) + FIXED_COLUMN_PADDING

    @staticmethod
    def _set_fixed_column(layout: QGridLayout, column: int, width: int) -> None:
        layout.setColumnMinimumWidth(column, width)

    @staticmethod
    def _set_muted(widget: QWidget) -> None:
        widget.setProperty("role", "muted")
        widget.setStyleSheet(f"color: {COLORS['text_muted']};")
