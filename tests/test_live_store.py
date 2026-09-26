"""Pruebas del almacén de partidas en directo de AoE2."""

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from pydesktop.services.aoe2.live_store import LiveMatchStore
from pydesktop.services.aoe2.models import LivePlayer
from pydesktop.services.aoe2.urls import (
    build_ongoing_socket_url,
    match_url,
    player_url,
)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "aoe2_ongoing_sample.jsonl"


def _event(event_type: str, data: dict[str, Any]) -> str:
    return json.dumps([{"type": event_type, "data": data}], ensure_ascii=False)


def test_apply_real_ongoing_fixture() -> None:
    """Reproduce el mensaje real y valida sus ocho partidas."""
    store = LiveMatchStore()
    messages = FIXTURE_PATH.read_text(encoding="utf-8").splitlines()
    changed = False

    for message in messages:
        changed = store.apply_message(message) or changed

    assert changed is True
    assert len(store.matches()) == 8
    first_match = store.matches()[0]
    assert first_match.match_id == 508956893
    assert first_match.map_name == "Desierto de Arabia"
    assert first_match.started == datetime(2026, 9, 24, 21, 8, 24, tzinfo=UTC)
    assert first_match.elapsed(datetime(2026, 9, 24, 21, 38, 24, tzinfo=UTC)) == timedelta(
        minutes=30
    )
    assert first_match.players[0].civ_name == "Muiscas"
    assert first_match.players[0].rank == 122
    assert 10266593 in store.playing_profile_ids()


def test_live_player_keeps_the_national_rank_of_the_fixture() -> None:
    """El evento en vivo trae el puesto nacional del jugador junto al mundial."""
    events = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    player = LivePlayer.model_validate(events[0]["data"]["players"][0])

    assert player.rank == 122
    assert player.rank_country == 5


def test_store_adds_updates_and_removes_matches() -> None:
    """Aplica altas, fusiones y borrados sin perder los campos no enviados."""
    store = LiveMatchStore()
    added = _event(
        "matchAdded",
        {
            "match_id": 42,
            "map_name": "Arabia",
            "players": [
                {"profile_id": 2, "name": "Second", "slot": 1},
                {"profile_id": 1, "name": "First", "slot": 0},
            ],
        },
    )

    assert store.apply_message(added) is True
    assert store.apply_message(added) is False
    assert store.apply_message(_event("matchUpdated", {"matchId": 42, "mapName": "Arena"})) is True
    assert (
        store.apply_message(_event("matchUpdated", {"match_id": 42, "map_name": "Mongolia"}))
        is True
    )
    match = store.matches()[0]
    assert match.map_name == "Mongolia"
    assert [player.name for player in match.teams()[None]] == ["First", "Second"]
    assert store.apply_message(_event("matchUpdated", {"matchId": 43, "mapName": "Steppe"})) is True
    assert len(store.matches()) == 2
    assert store.apply_message(_event("matchRemoved", {"match_id": 42})) is True
    assert store.apply_message(_event("matchRemoved", {"matchId": 43})) is True
    assert store.matches() == []


def test_store_ignores_missing_removal_pong_and_invalid_json(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Ignora mensajes inocuos o inválidos y registra una advertencia."""
    store = LiveMatchStore()

    with caplog.at_level(logging.WARNING):
        assert store.apply_message(_event("matchRemoved", {"matchId": 999})) is False
        assert store.apply_message(json.dumps({"type": "pong"})) is False
        assert store.apply_message("not-json") is False
        assert store.apply_message(json.dumps([{"type": "unknown", "data": {}}])) is False

    assert store.matches() == []
    assert len(caplog.records) == 2
    assert all(record.levelno == logging.WARNING for record in caplog.records)


def test_store_ignores_malformed_known_events() -> None:
    """No propaga errores de validación de eventos conocidos."""
    store = LiveMatchStore()

    assert store.apply_message(_event("matchAdded", {"mapName": "Sin id"})) is False
    assert store.apply_message(json.dumps([{"type": "matchRemoved", "data": {}}])) is False
    assert store.matches() == []


def test_store_clear_removes_every_match() -> None:
    """Vacía por completo el estado almacenado."""
    store = LiveMatchStore()
    store.apply_message(_event("matchAdded", {"matchId": 1}))

    store.clear()

    assert store.matches() == []
    assert store.playing_profile_ids() == set()


def test_build_ongoing_socket_url_sorts_and_deduplicates_ids() -> None:
    """Construye la URL acordada con identificadores únicos y ordenados."""
    url = build_ongoing_socket_url([3, 1, 2, 1], "en")

    assert url == (
        "wss://socket.aoe2companion.com/listen"
        "?handler=ongoing-matches&language=en&profile_ids=1,2,3"
    )


def test_public_player_and_match_urls() -> None:
    """Construye las URLs públicas de perfiles y partidas."""
    assert player_url(123) == "https://www.aoe2companion.com/players/123"
    assert match_url(123, 456) == ("https://www.aoe2companion.com/players/123/matches/456")
