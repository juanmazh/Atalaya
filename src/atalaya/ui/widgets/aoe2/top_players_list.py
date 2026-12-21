"""Lista compacta de jugadores de la clasificación de AoE2."""

from PySide6.QtCore import QSize, Qt, QUrl, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ....services.aoe2.models import LeaderboardPlayer
from ....services.aoe2.urls import player_url
from ...components.elided_label import ElidedLabel
from ...theme.sheets import fill_sheet
from ...theme.tokens import COLORS, DOT_SMALL, SPACE_2XS, SPACE_XS
from .ranks import belongs_to_scope, format_rank

ROW_OBJECT_NAME = "TopPlayerRow"
PLAYING_DOT_NAME = "PlayingDot"
TOP_PLAYERS_LIST_NAME = "TopPlayersListWidget"
RANK_SAMPLE_TEXT = "#250"
NATIONAL_RANK_SAMPLE_TEXT = "ES #250"
RATING_SAMPLE_TEXT = "3000"
ROW_HEIGHT = 6 * SPACE_XS
ROW_HORIZONTAL_MARGIN = SPACE_XS
ROW_VERTICAL_MARGIN = SPACE_2XS
COUNTRY_WIDTH = 5 * SPACE_XS
COLUMN_PADDING = 2 * SPACE_XS
DOT_SIZE = DOT_SMALL
UNKNOWN_COUNTRY = "—"
PLAYING_TOOLTIP = "Jugando"


class _PlayerRow(QWidget):
    """Muestra los datos compactos de un jugador."""

    def __init__(
        self,
        player: LeaderboardPlayer,
        is_playing: bool,
        scope_country: str | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.player = player
        self.setObjectName(ROW_OBJECT_NAME)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedHeight(ROW_HEIGHT)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(
            ROW_HORIZONTAL_MARGIN,
            ROW_VERTICAL_MARGIN,
            ROW_HORIZONTAL_MARGIN,
            ROW_VERTICAL_MARGIN,
        )
        layout.setSpacing(SPACE_XS)

        rank_sample = NATIONAL_RANK_SAMPLE_TEXT if scope_country else RANK_SAMPLE_TEXT
        rank_label = ElidedLabel(
            format_rank(_display_rank(player, scope_country), national=bool(scope_country)),
            max_lines=1,
            parent=self,
        )
        rank_label.setProperty("role", "muted")
        rank_label.setFixedWidth(_column_width(rank_label, rank_sample))
        rank_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(rank_label)

        self.name_label = ElidedLabel(player.name, max_lines=1, parent=self)
        self.name_label.setProperty("role", "body")
        layout.addWidget(self.name_label, 1)

        rating_label = ElidedLabel(str(player.rating), max_lines=1, parent=self)
        rating_label.setProperty("role", "muted")
        rating_label.setFixedWidth(_column_width(rating_label, RATING_SAMPLE_TEXT))
        rating_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(rating_label)

        country_text = (player.country or UNKNOWN_COUNTRY).upper()
        country_label = ElidedLabel(country_text, max_lines=1, parent=self)
        country_label.setProperty("role", "muted")
        country_label.setFixedWidth(COUNTRY_WIDTH)
        country_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(country_label)

        self.playing_dot = QFrame(self)
        self.playing_dot.setObjectName(PLAYING_DOT_NAME)
        self.playing_dot.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.playing_dot.setFixedSize(DOT_SIZE, DOT_SIZE)
        if is_playing:
            self.playing_dot.setStyleSheet(fill_sheet(PLAYING_DOT_NAME, COLORS["success"]))
            self.playing_dot.setToolTip(PLAYING_TOOLTIP)
            self.playing_dot.setAccessibleName(PLAYING_TOOLTIP)
        layout.addWidget(self.playing_dot)


def _display_rank(player: LeaderboardPlayer, scope_country: str | None) -> int | None:
    """Puesto del jugador en el ámbito en el que se descargó la lista.

    En el ámbito de un país cae al puesto mundial cuando el jugador no es de ese
    país o su puesto nacional no se conoce.
    """
    if belongs_to_scope(player.country, scope_country) and player.rank_country is not None:
        return player.rank_country
    return player.rank


def _column_width(label: ElidedLabel, sample: str) -> int:
    """Ancho de una columna alineada, medido del texto de ejemplo más largo.

    Igual que en ``MatchCard``: un ancho fijo escrito a mano se descuadra en
    cuanto cambia la tipografía o la escala de la interfaz.
    """
    return label.fontMetrics().horizontalAdvance(sample) + COLUMN_PADDING


class TopPlayersList(QWidget):
    """Muestra el top de jugadores y quienes están jugando."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._players: list[LeaderboardPlayer] = []
        self._playing_profile_ids: set[int] = set()
        self._scope_country: str | None = None
        self._rows: list[_PlayerRow] = []
        self._build_ui()
        self._render_players()

    def _build_ui(self) -> None:
        """Construye el filtro, el contador y la lista."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_XS)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(SPACE_XS)
        self._only_playing = QCheckBox("Solo jugando", self)
        self._only_playing.setToolTip("Mostrar solo jugadores jugando")
        self._only_playing.setCursor(Qt.CursorShape.PointingHandCursor)
        self._only_playing.toggled.connect(self._render_players)
        controls.addWidget(self._only_playing)
        controls.addStretch()
        self._count_label = QLabel(self)
        self._count_label.setProperty("role", "muted")
        self._count_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        controls.addWidget(self._count_label)
        layout.addLayout(controls)

        self._list = QListWidget(self)
        self._list.setObjectName(TOP_PLAYERS_LIST_NAME)
        self._list.setCursor(Qt.CursorShape.PointingHandCursor)
        self._list.setUniformItemSizes(True)
        self._list.setWordWrap(False)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._list.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._list.itemClicked.connect(self._open_player)
        layout.addWidget(self._list, 1)

    def set_players(
        self,
        players: list[LeaderboardPlayer],
        *,
        scope_country: str | None = None,
    ) -> None:
        """Actualiza el top manteniendo el filtro seleccionado."""
        self._players = list(players)
        self._scope_country = scope_country
        self._render_players()

    def set_playing_profile_ids(self, profile_ids: set[int]) -> None:
        """Actualiza los perfiles que están jugando."""
        self._playing_profile_ids = set(profile_ids)
        self._render_players()

    def playing_count(self) -> int:
        """Cuenta los jugadores del top que están jugando."""
        top_profile_ids = {player.profile_id for player in self._players}
        return len(top_profile_ids & self._playing_profile_ids)

    def _render_players(self, _checked: bool = False) -> None:
        """Reconstruye las filas visibles y actualiza el contador."""
        self._list.clear()
        self._rows.clear()
        only_playing = self._only_playing.isChecked()
        for player in self._players:
            is_playing = player.profile_id in self._playing_profile_ids
            if only_playing and not is_playing:
                continue
            self._add_player_row(player, is_playing)
        self._update_count()

    def _add_player_row(self, player: LeaderboardPlayer, is_playing: bool) -> None:
        """Añade una fila compacta para un jugador."""
        item = QListWidgetItem(self._list)
        item.setData(Qt.ItemDataRole.UserRole, player.profile_id)
        item.setSizeHint(QSize(0, ROW_HEIGHT))
        item.setToolTip(player.name)
        row = _PlayerRow(player, is_playing, self._scope_country, self._list.viewport())
        self._list.setItemWidget(item, row)
        self._rows.append(row)

    def _update_count(self) -> None:
        """Actualiza el contador de jugadores en directo."""
        self._count_label.setText(f"{self.playing_count()} jugando de {len(self._players)}")

    @Slot(QListWidgetItem)
    def _open_player(self, item: QListWidgetItem) -> None:
        """Abre el perfil público del jugador de la fila con un solo click.

        Antes hacía falta doble click, que con touchpad es un gesto incómodo y
        no tenía ninguna señal de que la fila fuera pulsable.
        """
        profile_id = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(profile_id, int):
            QDesktopServices.openUrl(QUrl(player_url(profile_id)))
