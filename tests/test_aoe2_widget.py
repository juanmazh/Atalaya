"""Pruebas del widget de AoE2 en directo."""

import json
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event

import pytest
from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFrame, QGridLayout, QLabel, QPushButton
from pytestqt.qtbot import QtBot

from pydesktop.config import Prefs
from pydesktop.services.aoe2.client import SPAIN_COUNTRY, Aoe2Error
from pydesktop.services.aoe2.models import LeaderboardPlayer, LiveMatch, LivePlayer
from pydesktop.services.aoe2.urls import player_url
from pydesktop.ui.components.clickable_card import CARD_PADDING
from pydesktop.ui.components.elided_label import ElidedLabel
from pydesktop.ui.theme.qss import build_stylesheet
from pydesktop.ui.theme.tokens import (
    BORDER_FOCUS,
    BORDER_SUBTLE,
    CONTROL_LARGE,
    DOT_SMALL,
    SPACE_XS,
)
from pydesktop.ui.widgets.aoe2.aoe2_widget import Aoe2Widget
from pydesktop.ui.widgets.aoe2.match_card import CARD_OBJECT_NAME, PLAYER_DOT_NAME, MatchCard
from pydesktop.ui.widgets.aoe2.top_players_list import TOP_PLAYERS_LIST_NAME, TopPlayersList

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "aoe2_ongoing_sample.jsonl"
EXPECTED_MATCH_COUNT = 8
CARD_NOW = datetime(2026, 9, 25, 20, 0, 0)
GLOBAL_PROFILE_IDS = (11, 22)
SPAIN_PROFILE_IDS = (33, 44)


def _no_persist() -> None:
    """Callback de persistencia para los tests que no comprueban el guardado."""


@pytest.fixture
def global_sheet(qapp: QApplication) -> Iterator[None]:
    """Aplica la hoja global como hace la aplicación, para poder medir los controles.

    El alto de 48 px de un control sale del ``min-height`` de la hoja, no de una
    constante del widget, así que sin ella el test mediría el botón sin estilar.
    """
    previous = qapp.styleSheet()
    qapp.setStyleSheet(build_stylesheet(1.0))
    try:
        yield
    finally:
        qapp.setStyleSheet(previous)


class _FakeClient:
    def __init__(self, player: LivePlayer) -> None:
        self._player = player
        self.calls: list[tuple[str, int, str | None]] = []

    def fetch_top_players(
        self,
        leaderboard_id: str = "rm_1v1",
        top_n: int = 250,
        country: str | None = None,
    ) -> list[LeaderboardPlayer]:
        self.calls.append((leaderboard_id, top_n, country))
        return [
            LeaderboardPlayer(
                profile_id=self._player.profile_id,
                name=self._player.name or "Jugador",
                rank=self._player.rank or 1,
                rating=self._player.rating or 1500,
            )
        ]


class _BlockingClient:
    def __init__(self) -> None:
        self.started = Event()
        self.release = Event()
        self.finished = Event()

    def fetch_top_players(
        self,
        leaderboard_id: str = "rm_1v1",
        top_n: int = 250,
        country: str | None = None,
    ) -> list[LeaderboardPlayer]:
        del leaderboard_id, top_n, country
        self.started.set()
        self.release.wait(timeout=5)
        self.finished.set()
        return []


class _ScopedClient:
    """Cliente que devuelve un top distinto según el ámbito solicitado."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, int, str | None]] = []

    def fetch_top_players(
        self,
        leaderboard_id: str = "rm_1v1",
        top_n: int = 250,
        country: str | None = None,
    ) -> list[LeaderboardPlayer]:
        self.calls.append((leaderboard_id, top_n, country))
        profile_ids = SPAIN_PROFILE_IDS if country == SPAIN_COUNTRY else GLOBAL_PROFILE_IDS
        return [
            LeaderboardPlayer(
                profile_id=profile_id,
                rank=index,
                name=f"P{profile_id}",
                rating=2500,
                country=country or "us",
                rank_country=index,
            )
            for index, profile_id in enumerate(profile_ids, start=1)
        ]


class _FailingScopedClient(_ScopedClient):
    """Cliente que falla solo a partir de la segunda descarga, la del cambio de ámbito."""

    def __init__(self) -> None:
        super().__init__()
        self.failed = False

    def fetch_top_players(
        self,
        leaderboard_id: str = "rm_1v1",
        top_n: int = 250,
        country: str | None = None,
    ) -> list[LeaderboardPlayer]:
        players = super().fetch_top_players(leaderboard_id, top_n, country)
        if country == SPAIN_COUNTRY:
            self.failed = True
            raise Aoe2Error("No se pudo contactar con AoE2 Companion")
        return players


class _FakeSocket(QObject):
    message_received = Signal(str)
    status_changed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []
        self.restarted_urls: list[str] = []
        self.stop_count = 0

    def start(self, url: str) -> None:
        self.urls.append(url)

    def stop(self) -> None:
        self.stop_count += 1

    def restart(self, url: str) -> None:
        self.restarted_urls.append(url)


def _first_live_player() -> LivePlayer:
    events = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    player_data = events[0]["data"]["players"][0]
    return LivePlayer.model_validate(player_data)


def _player(
    profile_id: int,
    team: int,
    *,
    rank: int | None = None,
    name: str | None = None,
    rank_country: int | None = None,
    country: str | None = "es",
) -> LivePlayer:
    return LivePlayer(
        profile_id=profile_id,
        name=name or f"Player {profile_id}",
        rating=2000 + profile_id % 1000,
        civ_name="Mongoles",
        color_hex=None,
        team=team,
        slot=profile_id % 8,
        rank=rank,
        rank_country=rank_country,
        country=country,
    )


def _match_with_players(*profile_ids: int) -> LiveMatch:
    return LiveMatch(
        match_id=1,
        started=CARD_NOW - timedelta(minutes=21),
        map_name="Arabia",
        average_rating=2901.4,
        players=[_player(profile_id, profile_id) for profile_id in profile_ids],
    )


def test_match_card_separates_watched_state_from_hover(qtbot: QtBot) -> None:
    """Una partida vigilada y otra normal no pueden pintar el mismo estado."""
    watched = MatchCard(_match_with_players(1, 2), {}, {1}, CARD_NOW)
    normal = MatchCard(_match_with_players(3, 4), {}, set(), CARD_NOW)
    qtbot.addWidget(watched)
    qtbot.addWidget(normal)

    assert watched.styleSheet() != normal.styleSheet()
    for state in (":hover", ":focus", ":pressed"):
        assert f"QWidget#{CARD_OBJECT_NAME}{state}" in watched.styleSheet()
    assert _resting_border(watched.styleSheet()) == BORDER_FOCUS
    assert _resting_border(normal.styleSheet()) == BORDER_SUBTLE


def _resting_border(sheet: str) -> str:
    """Devuelve el color del borde del estado de reposo, el de sin ratón encima."""
    resting = sheet.split(f"QWidget#{CARD_OBJECT_NAME}:hover")[0]
    return resting.split("border: ")[-1].split(" solid ")[-1].split(";")[0]


def test_match_card_uses_the_shared_surface_tokens(qtbot: QtBot) -> None:
    """El punto del jugador y el padding salen de los tokens, no de constantes."""
    card = MatchCard(_match_with_players(1, 2), {}, set(), CARD_NOW)
    qtbot.addWidget(card)
    dot = card.findChild(QFrame, PLAYER_DOT_NAME)

    assert dot is not None
    assert dot.width() == DOT_SMALL
    assert card.layout().contentsMargins().left() == CARD_PADDING
    assert card.layout().spacing() == SPACE_XS


def test_top_player_rows_open_on_single_click_and_show_hover(qtbot: QtBot) -> None:
    """Las filas del top-250 son pulsables con un click y avisan con el hover.

    Antes había que hacer doble click, que con touchpad es un gesto incómodo, y
    la fila no tenía ningún estado: no se veía que se pudiera pulsar.
    """
    players = [
        LeaderboardPlayer(profile_id=index, rank=index, name=f"J{index}", rating=2000)
        for index in (1, 2, 3)
    ]
    list_widget = TopPlayersList()
    qtbot.addWidget(list_widget)
    list_widget.set_players(players)
    list_widget.show()
    qtbot.waitExposed(list_widget)

    assert list_widget._list.cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert f"QListWidget#{TOP_PLAYERS_LIST_NAME}::item:hover" in build_stylesheet(1.0)

    opened: list[QUrl] = []
    list_widget._list.itemClicked.disconnect()
    list_widget._list.itemClicked.connect(
        lambda item: opened.append(QUrl(player_url(item.data(Qt.ItemDataRole.UserRole))))
    )
    QTest.mouseClick(
        list_widget._list.viewport(),
        Qt.MouseButton.LeftButton,
        pos=list_widget._list.visualItemRect(list_widget._list.item(0)).center(),
    )

    assert opened == [QUrl(player_url(1))]


def test_match_card_1v1_uses_player_rows_and_team_separator(qtbot: QtBot) -> None:
    match = LiveMatch(
        match_id=1,
        started=CARD_NOW - timedelta(minutes=21),
        map_name="Arabia",
        average_rating=2901.4,
        players=[_player(1, 1, rank=10), _player(2, 2)],
    )
    card = MatchCard(match, {}, set(), CARD_NOW)
    qtbot.addWidget(card)

    rows = card.findChildren(QLabel, "MatchPlayerName")
    separators = card.findChildren(QLabel, "MatchTeamSeparator")
    assert len(rows) == 2
    assert len(separators) == 1
    assert separators[0].text() == "vs"
    assert isinstance(card._players_layout, QGridLayout)
    assert all(card._players_layout.columnMinimumWidth(column) > 0 for column in range(2, 5))
    assert card._metadata_label.full_text() == "21 min · ELO 2901"


def test_match_card_2v2_stacks_players_and_marks_missing_rank(qtbot: QtBot) -> None:
    """Apila cuatro jugadores y muestra un guion cuando falta el rank."""
    match = LiveMatch(
        match_id=2,
        players=[
            _player(1, 1, rank=25),
            _player(2, 1, rank=80),
            _player(3, 2),
            _player(4, 2, rank=120),
        ],
    )
    card = MatchCard(match, {}, set(), CARD_NOW)
    qtbot.addWidget(card)

    rows = card.findChildren(QLabel, "MatchPlayerName")
    separators = card.findChildren(QLabel, "MatchTeamSeparator")
    ranks = card.findChildren(QLabel, "MatchPlayerRank")
    assert len(rows) == 4
    assert len(separators) == 1
    assert [rank.text() for rank in ranks].count("—") == 1


def test_scope_selector_looks_like_a_segmented_control(
    qtbot: QtBot,
    global_sheet: None,
) -> None:
    """Dos segmentos del mismo tamaño, con el ámbito guardado marcado y sin banderas."""
    prefs = Prefs()
    prefs.aoe2.country_filter = SPAIN_COUNTRY
    widget = Aoe2Widget(_FakeClient(_first_live_player()), prefs, _no_persist, _FakeSocket())
    qtbot.addWidget(widget)
    widget.show()
    qtbot.waitExposed(widget)

    labels = [chip.text() for chip in widget._scope_chips]
    assert labels == ["Global", "España"]
    assert not any(ord(character) > 0x2100 for label in labels for character in label)
    assert [chip.isChecked() for chip in widget._scope_chips] == [False, True]
    assert [chip.height() for chip in widget._scope_chips] == [CONTROL_LARGE] * 2
    assert len({chip.width() for chip in widget._scope_chips}) == 1


def test_scope_selector_defaults_to_global(qtbot: QtBot) -> None:
    """Sin preferencia guardada el segmento activo es el mundial."""
    widget = Aoe2Widget(_FakeClient(_first_live_player()), Prefs(), _no_persist, _FakeSocket())
    qtbot.addWidget(widget)

    assert [chip.isChecked() for chip in widget._scope_chips] == [True, False]


def test_scope_selector_ignores_an_unknown_country_in_prefs(qtbot: QtBot) -> None:
    """Un valor desconocido en ``prefs.json`` arranca en el ámbito mundial."""
    prefs = Prefs()
    prefs.aoe2.country_filter = "fr"
    widget = Aoe2Widget(_FakeClient(_first_live_player()), prefs, _no_persist, _FakeSocket())
    qtbot.addWidget(widget)

    assert [chip.isChecked() for chip in widget._scope_chips] == [True, False]


def test_scope_selector_is_disabled_while_downloading(qtbot: QtBot) -> None:
    """Los dos segmentos se atenúan durante la descarga y vuelven al terminar."""
    client = _BlockingClient()
    widget = Aoe2Widget(client, Prefs(), _no_persist, _FakeSocket())
    qtbot.addWidget(widget)

    widget.show()
    qtbot.waitUntil(client.started.is_set)
    assert [chip.isEnabled() for chip in widget._scope_chips] == [False, False]

    client.release.set()
    qtbot.waitUntil(lambda: all(chip.isEnabled() for chip in widget._scope_chips))
    assert [chip.isEnabled() for chip in widget._scope_chips] == [True, True]


def test_clicking_the_active_scope_does_not_download_again(qtbot: QtBot) -> None:
    """Pulsar el segmento ya activo no dispara una segunda descarga."""
    client = _FakeClient(_first_live_player())
    prefs = Prefs()
    prefs.aoe2.watch_profile_ids = []
    widget = Aoe2Widget(client, prefs, _no_persist, _FakeSocket())
    qtbot.addWidget(widget)

    widget.show()
    qtbot.waitUntil(lambda: len(client.calls) == 1)
    widget._scope_chips[0].click()
    qtbot.wait(50)

    assert len(client.calls) == 1


def test_switching_scope_saves_the_pref_and_restarts_the_socket(qtbot: QtBot) -> None:
    """Elegir España guarda la preferencia y resuscribe el socket con los ids nuevos."""
    client = _ScopedClient()
    socket = _FakeSocket()
    prefs = Prefs()
    prefs.aoe2.watch_profile_ids = [999]
    saved: list[int] = []
    widget = Aoe2Widget(client, prefs, lambda: saved.append(1), socket)
    qtbot.addWidget(widget)

    widget.show()
    qtbot.waitUntil(lambda: bool(socket.urls))
    global_url = socket.urls[0]
    assert "profile_ids=11,22,999" in global_url

    widget.handle_message(FIXTURE_PATH.read_text(encoding="utf-8").strip())
    qtbot.waitUntil(lambda: len(widget.findChildren(MatchCard)) == EXPECTED_MATCH_COUNT)

    widget._scope_chips[1].click()
    qtbot.waitUntil(lambda: bool(socket.restarted_urls))

    assert prefs.aoe2.country_filter == SPAIN_COUNTRY
    assert saved == [1]
    assert client.calls[-1][2] == SPAIN_COUNTRY
    assert widget._store.matches() == []
    assert "profile_ids=33,44,999" in socket.restarted_urls[0]

    widget._scope_chips[0].click()
    qtbot.waitUntil(lambda: len(socket.restarted_urls) == 2)

    assert prefs.aoe2.country_filter is None
    assert saved == [1, 1]
    assert client.calls[-1][2] is None
    assert socket.restarted_urls[1] == global_url


def test_failing_scope_download_keeps_the_previous_subscription(qtbot: QtBot) -> None:
    """Si la descarga del ámbito nuevo falla, la escucha anterior sigue en su sitio."""
    client = _FailingScopedClient()
    socket = _FakeSocket()
    prefs = Prefs()
    prefs.aoe2.watch_profile_ids = []
    widget = Aoe2Widget(client, prefs, _no_persist, socket)
    qtbot.addWidget(widget)

    widget.show()
    qtbot.waitUntil(lambda: bool(socket.urls))
    global_url = socket.urls[0]
    widget._scope_chips[1].click()
    qtbot.waitUntil(lambda: client.failed)
    retry_button = widget._error_view.findChild(QPushButton, "RetryButton")
    qtbot.waitUntil(lambda: retry_button is not None and retry_button.isVisible())

    assert socket.restarted_urls == []
    assert socket.urls == [global_url]
    assert [chip.isChecked() for chip in widget._scope_chips] == [False, True]
    assert all(chip.isEnabled() for chip in widget._scope_chips)


def test_switching_scope_shows_the_national_rank_of_the_new_top(qtbot: QtBot) -> None:
    """Las filas del top descargado se leen con el prefijo del ámbito nuevo."""
    client = _ScopedClient()
    prefs = Prefs()
    prefs.aoe2.watch_profile_ids = []
    widget = Aoe2Widget(client, prefs, _no_persist, _FakeSocket())
    qtbot.addWidget(widget)

    widget.show()
    qtbot.waitUntil(lambda: bool(widget._players))
    widget._scope_chips[1].click()
    qtbot.waitUntil(lambda: set(widget._rank_country_by_profile) == set(SPAIN_PROFILE_IDS))

    rows = widget._top_players.findChildren(ElidedLabel)
    assert "ES #1" in [label.text() for label in rows]
    assert widget._top_players._count_label.text() == "0 jugando de 2"


def test_match_card_shows_the_national_rank_in_spain_scope(qtbot: QtBot) -> None:
    """En ámbito España la fila se lee "ES #3" y la columna se ensancha."""
    match = LiveMatch(
        match_id=1,
        started=CARD_NOW - timedelta(minutes=21),
        players=[_player(1, 1, rank=118, rank_country=3)],
    )
    national = MatchCard(
        match,
        {},
        set(),
        CARD_NOW,
        rank_country_by_profile={},
        scope_country=SPAIN_COUNTRY,
    )
    qtbot.addWidget(national)

    ranks = national.findChildren(QLabel, "MatchPlayerRank")
    assert [rank.text() for rank in ranks] == ["ES #3"]
    assert national._rank_width > MatchCard(match, {}, set(), CARD_NOW)._rank_width


def test_match_card_shows_the_world_rank_in_global_scope(qtbot: QtBot) -> None:
    """En Global la fila se lee "#118" aunque el jugador traiga puesto nacional."""
    match = LiveMatch(
        match_id=1,
        started=CARD_NOW - timedelta(minutes=21),
        players=[_player(1, 1, rank=118, rank_country=3)],
    )
    card = MatchCard(match, {}, set(), CARD_NOW)
    qtbot.addWidget(card)

    ranks = card.findChildren(QLabel, "MatchPlayerRank")
    assert [rank.text() for rank in ranks] == ["#118"]


def test_widget_in_spain_scope_never_shows_a_foreign_national_rank(qtbot: QtBot) -> None:
    """Con el fixture real, el jugador estadounidense sale con su puesto mundial.

    Es el caso que se vio en la aplicación: en ámbito España, Red Phosphoru
    (rank 122, rankCountry 5) aparecía como "ES #5" cuando ese 5 es su puesto en
    Estados Unidos.
    """
    client = _FakeClient(_first_live_player())
    prefs = Prefs()
    prefs.aoe2.country_filter = SPAIN_COUNTRY
    prefs.aoe2.watch_profile_ids = []
    widget = Aoe2Widget(client, prefs, _no_persist, _FakeSocket())
    qtbot.addWidget(widget)

    widget.show()
    qtbot.waitUntil(lambda: bool(widget._players))
    widget.handle_message(FIXTURE_PATH.read_text(encoding="utf-8").strip())
    qtbot.waitUntil(lambda: len(widget.findChildren(MatchCard)) == EXPECTED_MATCH_COUNT)

    ranks = [label.text() for label in widget.findChildren(QLabel, "MatchPlayerRank")]
    assert ranks
    assert "ES #5" not in ranks
    assert "#122" in ranks


def test_match_card_does_not_borrow_the_spanish_rank_of_a_foreign_player(qtbot: QtBot) -> None:
    """Un rival de otro país muestra su puesto mundial, no un "ES" que no es suyo.

    En el widget español el rival de otra partida aparecía como "ES #97" con un
    número del ranking de su propio país.
    """
    match = LiveMatch(
        match_id=3,
        players=[
            _player(1, 1, rank=118, rank_country=97),
            _player(2, 2, rank=640, rank_country=12, country="cn"),
        ],
    )
    card = MatchCard(
        match,
        {},
        set(),
        CARD_NOW,
        rank_country_by_profile={},
        scope_country=SPAIN_COUNTRY,
    )
    qtbot.addWidget(card)

    ranks = card.findChildren(QLabel, "MatchPlayerRank")
    assert [rank.text() for rank in ranks] == ["ES #97", "#640"]


def test_match_card_falls_back_to_the_world_rank_without_national_rank(qtbot: QtBot) -> None:
    """Sin puesto nacional se muestra el mundial, y sin ninguno, un guion."""
    match = LiveMatch(
        match_id=2,
        players=[_player(1, 1, rank=118), _player(2, 1)],
    )
    card = MatchCard(
        match,
        {},
        set(),
        CARD_NOW,
        rank_country_by_profile={2: 9},
        scope_country=SPAIN_COUNTRY,
    )
    qtbot.addWidget(card)

    ranks = card.findChildren(QLabel, "MatchPlayerRank")
    assert [rank.text() for rank in ranks] == ["#118", "ES #9"]


def test_top_players_show_the_rank_of_their_scope_and_count_playing(qtbot: QtBot) -> None:
    """Cada fila muestra el puesto de su ámbito y el contador dice "N jugando de 250"."""
    players = [
        LeaderboardPlayer(
            profile_id=profile_id,
            rank=rank,
            name=f"J{profile_id}",
            rating=2500,
            country="es",
            rank_country=rank,
        )
        for profile_id, rank in ((1, 118), (2, 3))
    ]
    top_250 = players + [
        LeaderboardPlayer(profile_id=100 + index, rank=index, name=f"P{index}", rating=2500)
        for index in range(3, 251)
    ]

    for scope_country, expected_first in ((SPAIN_COUNTRY, "ES #118"), (None, "#118")):
        list_widget = TopPlayersList()
        qtbot.addWidget(list_widget)
        list_widget.set_players(top_250, scope_country=scope_country)
        list_widget.set_playing_profile_ids({2})
        list_widget.show()
        qtbot.waitExposed(list_widget)

        rows = list_widget.findChildren(ElidedLabel)
        assert expected_first in [label.text() for label in rows]
        assert list_widget._count_label.text() == "1 jugando de 250"
        assert list_widget.playing_count() == 1


def test_aoe2_widget_renders_fixture_and_playing_counter(qtbot: QtBot) -> None:
    """Carga un top falso y renderiza las partidas del fixture real."""
    player = _first_live_player()
    client = _FakeClient(player)
    socket = _FakeSocket()
    prefs = Prefs()
    prefs.aoe2.watch_profile_ids = []
    widget = Aoe2Widget(client, prefs, _no_persist, socket)
    qtbot.addWidget(widget)

    widget.show()
    qtbot.waitUntil(lambda: bool(socket.urls))

    assert client.calls == [(prefs.aoe2.leaderboard_id, prefs.aoe2.top_n, None)]
    assert str(player.profile_id) in socket.urls[0]
    socket.status_changed.emit("connected")
    assert widget._status_dot.toolTip() == "Conectado"

    widget.handle_message(FIXTURE_PATH.read_text(encoding="utf-8").strip())
    qtbot.waitUntil(lambda: len(widget.findChildren(MatchCard)) == EXPECTED_MATCH_COUNT)

    assert widget._live_count_label.text() == "8 en directo"
    assert widget._top_players.playing_count() == 1
    assert widget._top_players._count_label.text() == "1 jugando de 1"

    widget.close()
    assert socket.stop_count >= 1


def test_aoe2_widget_does_not_reopen_socket_after_close(qtbot: QtBot) -> None:
    """Un worker terminado después del cierre no vuelve a abrir el socket."""
    client = _BlockingClient()
    socket = _FakeSocket()
    widget = Aoe2Widget(client, Prefs(), _no_persist, socket)
    qtbot.addWidget(widget)

    widget.show()
    qtbot.waitUntil(client.started.is_set)
    widget.close()
    client.release.set()

    qtbot.waitUntil(client.finished.is_set)
    qtbot.wait(50)
    assert socket.urls == []
    assert socket.restarted_urls == []


def test_match_card_formats_naive_start_time(qtbot: QtBot) -> None:
    """Renderiza una fecha naive sin lanzar una comparación entre zonas horarias."""
    now = datetime(2026, 9, 25, 20, 0, 0)
    match = LiveMatch(match_id=1, started=now - timedelta(minutes=23))
    card = MatchCard(match, {}, set(), now)
    qtbot.addWidget(card)

    assert card._metadata_label.full_text() == "23 min · ELO n/d"
