"""Pruebas del cliente de clasificación de AoE2 Companion."""

import copy
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from pydesktop.services.aoe2.client import SPAIN_COUNTRY, Aoe2CompanionClient, Aoe2Error
from pydesktop.services.aoe2.models import LeaderboardPlayer

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "aoe2_leaderboard_sample.json"


def _fixture_payload() -> dict[str, Any]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def _player(rank: int) -> dict[str, Any]:
    return {
        "profileId": 1_000_000 + rank,
        "name": f"Player {rank}",
        "rank": rank,
        "rating": 3000 - rank,
    }


def test_fetch_top_players_parses_real_leaderboard_fixture() -> None:
    """Convierte el fixture real y envía la página solicitada."""
    calls: list[httpx.Request] = []
    payload = copy.deepcopy(_fixture_payload())

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json=payload)

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        players = Aoe2CompanionClient(http).fetch_top_players(top_n=10)

    assert len(players) == 10
    assert players[0].profile_id == 199325
    assert players[0].name == "VIT | Hera"
    assert players[0].rating == 3080
    assert players[0].country == "ca"
    assert players[0].last_match_time == datetime(2026, 9, 24, 17, 16, 9, tzinfo=UTC)
    assert len(calls) == 1
    assert calls[0].url.path.endswith("/leaderboards/rm_1v1")
    assert calls[0].url.params["page"] == "1"
    assert calls[0].url.params["per_page"] == "100"


def test_fetch_top_players_paginates_sorts_and_truncates() -> None:
    """Descarga las páginas necesarias y conserva los mejores ranks."""
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        page = int(request.url.params["page"])
        last_rank = page * 100
        ranks = list(range(last_rank, last_rank - 100, -1))
        return httpx.Response(200, json={"players": [_player(rank) for rank in ranks]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        players = Aoe2CompanionClient(http).fetch_top_players(top_n=205)

    assert [request.url.params["page"] for request in calls] == ["1", "2", "3"]
    assert len(players) == 205
    assert [player.rank for player in players] == list(range(1, 206))


def test_fetch_top_players_sends_country_when_scope_is_a_country() -> None:
    """Acota el ranking a un país mandando ``country`` en las tres páginas."""
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        page = int(request.url.params["page"])
        last_rank = page * 100
        ranks = list(range(last_rank, last_rank - 100, -1))
        return httpx.Response(200, json={"players": [_player(rank) for rank in ranks]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        players = Aoe2CompanionClient(http).fetch_top_players(top_n=250, country=SPAIN_COUNTRY)

    assert [request.url.params["country"] for request in calls] == ["es", "es", "es"]
    assert [request.url.params["page"] for request in calls] == ["1", "2", "3"]
    assert len(players) == 250


def test_fetch_top_players_omits_country_in_global_scope() -> None:
    """En el ámbito mundial la petición no lleva ningún parámetro de país."""
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"players": [_player(1)]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        Aoe2CompanionClient(http).fetch_top_players(top_n=3)

    assert ["country" in request.url.params for request in calls] == [False]


def test_leaderboard_player_keeps_the_national_rank_of_the_fixture() -> None:
    """El puesto nacional del fixture llega aparte del puesto mundial."""
    players = [LeaderboardPlayer.model_validate(raw) for raw in _fixture_payload()["players"]]

    assert players[0].rank == 1
    assert players[0].rank_country == 1
    assert players[0].country == "ca"


def test_leaderboard_player_without_national_rank_converts_to_none() -> None:
    """Un jugador sin ``rankCountry`` se convierte con el puesto nacional desconocido."""
    player = LeaderboardPlayer.model_validate(_player(3))

    assert player.rank == 3
    assert player.rank_country is None


def test_leaderboard_player_accepts_snake_case_fields() -> None:
    """Acepta nombres de campo en snake_case además de sus alias camelCase."""
    player = LeaderboardPlayer.model_validate(
        {
            "profile_id": 42,
            "name": "Player",
            "rank": 7,
            "rating": 1800,
            "last_match_time": "2026-09-24T20:00:00Z",
        }
    )

    assert player.profile_id == 42
    assert player.last_match_time == datetime(2026, 9, 24, 20, tzinfo=UTC)


def test_empty_leaderboard_returns_empty_list() -> None:
    """Devuelve una lista vacía cuando la respuesta no contiene jugadores."""
    with httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={}))
    ) as http:
        players = Aoe2CompanionClient(http).fetch_top_players(top_n=3)

    assert players == []


def test_leaderboard_http_error_raises_aoe2_error() -> None:
    """Convierte un código HTTP no exitoso en Aoe2Error."""
    with (
        httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(503))) as http,
        pytest.raises(Aoe2Error),
    ):
        Aoe2CompanionClient(http).fetch_top_players(top_n=3)


def test_leaderboard_request_error_raises_aoe2_error() -> None:
    """Convierte un fallo de conexión en Aoe2Error."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as http,
        pytest.raises(Aoe2Error),
    ):
        Aoe2CompanionClient(http).fetch_top_players(top_n=3)


def test_leaderboard_invalid_json_raises_aoe2_error() -> None:
    """Convierte una respuesta sin JSON válido en Aoe2Error."""
    with (
        httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200))) as http,
        pytest.raises(Aoe2Error),
    ):
        Aoe2CompanionClient(http).fetch_top_players(top_n=3)
