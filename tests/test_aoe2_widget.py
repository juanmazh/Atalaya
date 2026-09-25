"""Pruebas del widget de AoE2 en directo."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QGridLayout, QLabel
from pytestqt.qtbot import QtBot

from pydesktop.config import Prefs
from pydesktop.services.aoe2.models import LeaderboardPlayer, LiveMatch, LivePlayer
from pydesktop.ui.widgets.aoe2.aoe2_widget import Aoe2Widget
from pydesktop.ui.widgets.aoe2.match_card import MatchCard

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "aoe2_ongoing_sample.jsonl"
EXPECTED_MATCH_COUNT = 8
CARD_NOW = datetime(2026, 9, 25, 20, 0, 0)


class _FakeClient:
    def __init__(self, player: LivePlayer) -> None:
        self._player = player
        self.calls: list[tuple[str, int]] = []

    def fetch_top_players(
        self,
        leaderboard_id: str = "rm_1v1",
        top_n: int = 250,
    ) -> list[LeaderboardPlayer]:
        self.calls.append((leaderboard_id, top_n))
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
    ) -> list[LeaderboardPlayer]:
        del leaderboard_id, top_n
        self.started.set()
        self.release.wait(timeout=5)
        self.finished.set()
        return []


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
    )


def test_match_card_1v1_uses_player_rows_and_team_separator(qtbot: QtBot) -> None:
    """Muestra dos filas y un separador en una partida 1v1."""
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


def test_aoe2_widget_renders_fixture_and_playing_counter(qtbot: QtBot) -> None:
    """Carga un top falso y renderiza las partidas del fixture real."""
    player = _first_live_player()
    client = _FakeClient(player)
    socket = _FakeSocket()
    prefs = Prefs()
    prefs.aoe2.watch_profile_ids = []
    widget = Aoe2Widget(client, prefs, socket)
    qtbot.addWidget(widget)

    widget.show()
    qtbot.waitUntil(lambda: bool(socket.urls))

    assert client.calls == [(prefs.aoe2.leaderboard_id, prefs.aoe2.top_n)]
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
    widget = Aoe2Widget(client, Prefs(), socket)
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
