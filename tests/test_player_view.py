"""Pruebas del puente y de la vista del reproductor de YouTube."""

import json
import logging
from collections.abc import Callable

import pytest
from PySide6.QtCore import QObject, Signal
from pytestqt.qtbot import QtBot

from pydesktop.ui.widgets.music.player_bridge import PlayerBridge
from pydesktop.ui.widgets.music.player_view import PlayerView


def test_bridge_emits_the_playlist_it_receives(qtbot: QtBot) -> None:
    """Traduce el aviso JSON a la lista de ids y al índice."""
    bridge = PlayerBridge()
    received: list[tuple[object, int]] = []
    bridge.playlist_changed.connect(lambda ids, index: received.append((ids, index)))

    bridge.on_playlist_changed(json.dumps({"ids": ["uno", "dos", "tres"], "index": 1}))

    assert received == [(["uno", "dos", "tres"], 1)]


def test_bridge_accepts_an_empty_playlist(qtbot: QtBot) -> None:
    """Una lista vacía es un dato válido: el reproductor aún no la ha montado."""
    bridge = PlayerBridge()
    received: list[tuple[object, int]] = []
    bridge.playlist_changed.connect(lambda ids, index: received.append((ids, index)))

    bridge.on_playlist_changed(json.dumps({"ids": [], "index": -1}))

    assert received == [([], -1)]


@pytest.mark.parametrize(
    "payload",
    [
        "no es json",
        json.dumps([1, 2]),
        json.dumps({"ids": ["uno", 2], "index": 0}),
        json.dumps({"ids": "uno", "index": 0}),
        json.dumps({"ids": ["uno"]}),
        json.dumps({"ids": ["uno"], "index": "1"}),
        json.dumps({"ids": ["uno"], "index": True}),
    ],
    ids=[
        "texto",
        "lista",
        "id_no_texto",
        "ids_no_lista",
        "sin_indice",
        "indice_texto",
        "indice_booleano",
    ],
)
def test_bridge_discards_a_malformed_playlist(
    qtbot: QtBot,
    caplog: pytest.LogCaptureFixture,
    payload: str,
) -> None:
    """Un aviso raro se descarta con un aviso en el log y no rompe nada."""
    bridge = PlayerBridge()
    received: list[tuple[object, int]] = []
    bridge.playlist_changed.connect(lambda ids, index: received.append((ids, index)))

    with caplog.at_level(logging.WARNING):
        bridge.on_playlist_changed(payload)

    assert received == []
    assert "lista" in caplog.text


class _SpyView(QObject):
    """Sustituto de ``PlayerView`` que solo anota las órdenes de JavaScript."""

    playlist_changed = Signal(object, int)

    def __init__(self, run: Callable[[str], None]) -> None:
        super().__init__()
        self._run = run

    def _run_command(self, command: str) -> None:
        self._run(command)

    def start_mix(self, video_id: str) -> None:
        self._run_command(f"window.pd.startMix({json.dumps(video_id)})")

    def next_video(self) -> None:
        self._run_command("window.pd.next()")

    def previous_video(self) -> None:
        self._run_command("window.pd.previous()")


def test_view_sends_the_mix_and_the_skip_commands() -> None:
    """Las cuatro órdenes nuevas llegan al reproductor con el id escapado."""
    commands: list[str] = []
    view = _SpyView(commands.append)

    view.start_mix('id"con comilla')
    view.next_video()
    view.previous_video()

    assert commands == [
        'window.pd.startMix("id\\"con comilla")',
        "window.pd.next()",
        "window.pd.previous()",
    ]


def test_view_queues_commands_until_the_player_is_ready(qtbot: QtBot) -> None:
    """Las llamadas anteriores a ``ready`` esperan a que el reproductor esté listo."""
    view = PlayerView()
    qtbot.addWidget(view)
    executed: list[str] = []
    view.page().runJavaScript = executed.append  # type: ignore[method-assign]

    view.start_mix("n61ULEU7CO0")
    view.next_video()
    view.previous_video()
    assert executed == []

    view._on_ready()
    assert executed == [
        'window.pd.startMix("n61ULEU7CO0")',
        "window.pd.next()",
        "window.pd.previous()",
    ]


def test_view_reexports_the_playlist_signal(qtbot: QtBot) -> None:
    """La señal de la vista repite lo que dice el bridge."""
    view = PlayerView()
    qtbot.addWidget(view)
    received: list[tuple[object, int]] = []
    view.playlist_changed.connect(lambda ids, index: received.append((ids, index)))

    view._on_playlist_changed(["uno", "dos"], 3)

    assert received == [(["uno", "dos"], 3)]


def test_view_html_exposes_the_mix_api(qtbot: QtBot) -> None:
    """La página cargada en el reproductor expone el Mix y avisa de su lista."""
    view = PlayerView()
    qtbot.addWidget(view)

    html = view._build_html()
    for expected in (
        "window.pd = {",
        "startMix:",
        "next:",
        "previous:",
        "on_playlist_changed",
        "MIX_PREFIX = 'RD'",
        "MIX_START_INDEX = 1",
    ):
        assert expected in html
