"""Pruebas de smoke del widget de música."""

from collections.abc import Callable

import httpx
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QListWidget, QPushButton, QSlider, QTabWidget, QWidget
from pytestqt.qtbot import QtBot

from pydesktop.config import Prefs
from pydesktop.core.images import ImageLoader
from pydesktop.services.youtube.models import VideoResult
from pydesktop.services.youtube.search import YouTubeSearchClient
from pydesktop.ui.theme.tokens import CONTROL_LARGE, SPACE_XS, TOUCH_TARGET
from pydesktop.ui.widgets.music.music_widget import MusicWidget
from pydesktop.ui.widgets.music.result_item import CARD_OBJECT_NAME, ResultItem


class _FakePlayer(QWidget):
    ready = Signal()
    state_changed = Signal(int)
    error = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.loaded: list[str] = []
        self.volume = 0

    def load_video(self, video_id: str) -> None:
        self.loaded.append(video_id)

    def play(self) -> None:
        return None

    def pause(self) -> None:
        return None

    def set_volume(self, volume: int) -> None:
        self.volume = volume


class _FakeSearch:
    _api_key = "test-key"

    def __init__(self, videos: list[VideoResult]) -> None:
        self.videos = videos
        self.query = ""

    def search(self, query: str) -> list[VideoResult]:
        self.query = query
        return self.videos


class _FakeImages:
    def load(self, url: str, callback: Callable[[QPixmap], None]) -> None:
        del url, callback


def _video(video_id: str) -> VideoResult:
    return VideoResult(
        video_id=video_id,
        title=f"Título {video_id}",
        channel="Canal",
        thumbnail_url=None,
    )


def test_music_widget_shows_initial_empty_message(qtbot: QtBot) -> None:
    """Muestra el estado inicial centrado antes de buscar."""
    transport = httpx.MockTransport(lambda request: httpx.Response(200))
    with httpx.Client(transport=transport) as http:
        widget = MusicWidget(
            _FakeSearch([]),
            ImageLoader(http),
            Prefs(),
            lambda: None,
            _FakePlayer(),
        )
        qtbot.addWidget(widget)

        message = "Busca un artista o una canción"
        labels = [label for label in widget.findChildren(QLabel) if label.text() == message]
        assert len(labels) == 1
        assert labels[0].property("role") == "muted"
        assert labels[0].alignment() == Qt.AlignmentFlag.AlignCenter
        assert widget._results_stack.currentWidget() is widget._empty_view


def test_result_item_click_behavior(qtbot: QtBot) -> None:
    """Reproduce con doble click y añade solo con el botón +."""
    video = _video("result")
    played: list[VideoResult] = []
    added: list[VideoResult] = []
    item = ResultItem(video, _FakeImages(), played.append, added.append)
    qtbot.addWidget(item)
    item.resize(400, 80)
    item.show()

    QTest.mouseClick(
        item,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        QPoint(8, 8),
    )
    assert played == []

    QTest.mouseDClick(
        item,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        QPoint(8, 8),
    )
    assert played == [video]

    add_button = item.findChild(QPushButton)
    assert add_button is not None
    QTest.mouseClick(add_button, Qt.MouseButton.LeftButton)
    assert added == [video]
    assert played == [video]


def test_result_item_reaches_the_touch_targets(qtbot: QtBot) -> None:
    """El botón de añadir mide 48 px y la fila completa no baja de 44."""
    item = ResultItem(_video("result"), _FakeImages(), lambda _v: None, lambda _v: None)
    qtbot.addWidget(item)
    item.show()

    add_button = item.findChild(QPushButton)
    assert add_button is not None
    assert add_button.width() == CONTROL_LARGE
    assert add_button.height() == CONTROL_LARGE
    assert item.minimumHeight() >= TOUCH_TARGET
    assert item.height() >= TOUCH_TARGET


def test_result_item_spacing_comes_from_the_scale(qtbot: QtBot) -> None:
    """El espaciado de la fila dejó de ser una constante local."""
    item = ResultItem(_video("result"), _FakeImages(), lambda _v: None, lambda _v: None)
    qtbot.addWidget(item)

    assert item.layout().spacing() == SPACE_XS


def test_result_item_exposes_the_four_states(qtbot: QtBot) -> None:
    """La fila migrada ya no escribe su hover a mano."""
    item = ResultItem(_video("result"), _FakeImages(), lambda _v: None, lambda _v: None)
    qtbot.addWidget(item)

    for state in (":hover", ":focus", ":pressed"):
        assert f"QWidget#{CARD_OBJECT_NAME}{state}" in item.styleSheet()


def test_music_widget_search_play_and_queue(qtbot: QtBot) -> None:
    """Busca sin red, reproduce con un doble y actualiza la cola."""
    first = _video("first")
    second = _video("second")
    search = _FakeSearch([first, second])
    player = _FakePlayer()
    prefs = Prefs()
    persisted: list[bool] = []

    def persist_prefs() -> None:
        persisted.append(True)

    transport = httpx.MockTransport(lambda request: httpx.Response(200))
    with httpx.Client(transport=transport) as http:
        widget = MusicWidget(
            search,
            ImageLoader(http),
            prefs,
            persist_prefs,
            player,
        )
        qtbot.addWidget(widget)

        widget.search("lofi")
        qtbot.waitUntil(lambda: search.query == "lofi")
        qtbot.waitUntil(lambda: widget.findChildren(QTabWidget)[0].count() == 2)

        widget.play_now(first)
        widget.add_to_queue(second)

        assert player.loaded == ["first"]
        assert widget._now_playing.text() == "Título first"
        assert widget.findChildren(QTabWidget)[0].tabText(1) == "Cola (2)"

        widget.findChild(QSlider).setValue(33)
        assert player.volume == 33
        assert prefs.music.volume == 60
        assert not persisted

        widget.findChild(QSlider).sliderReleased.emit()
        assert prefs.music.volume == 33
        assert persisted

        player.state_changed.emit(1)
        assert widget._play_button.property("state") == "playing"
        assert not widget._play_button.icon().isNull()
        player.state_changed.emit(2)
        assert widget._play_button.property("state") == "paused"
        assert not widget._play_button.icon().isNull()

        player.state_changed.emit(0)
        assert player.loaded == ["first", "second"]


def test_music_widget_search_error_offers_retry(qtbot: QtBot) -> None:
    """Un error de búsqueda muestra el estado de error y permite reintentar."""
    requested_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        return httpx.Response(500, request=request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        search = YouTubeSearchClient(http, "test-key")
        widget = MusicWidget(search, ImageLoader(http), Prefs(), lambda: None, _FakePlayer())
        qtbot.addWidget(widget)

        widget.search("lofi")
        assert widget._results_stack.currentWidget() is widget._searching_view
        qtbot.waitUntil(lambda: widget._results_stack.currentWidget() is widget._search_error_view)
        assert len(requested_urls) == 1

        retry_button = widget._search_error_view.findChild(QPushButton, "RetryButton")
        assert retry_button is not None
        widget.show()

        QTest.mouseClick(retry_button, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: len(requested_urls) == 2)


def test_music_widget_queue_click_plays_index(qtbot: QtBot) -> None:
    """Un click en la cola selecciona y reproduce ese índice."""
    first = _video("first")
    second = _video("second")
    player = _FakePlayer()
    transport = httpx.MockTransport(lambda request: httpx.Response(200))
    with httpx.Client(transport=transport) as http:
        widget = MusicWidget(
            _FakeSearch([]),
            ImageLoader(http),
            Prefs(),
            lambda: None,
            player,
        )
        qtbot.addWidget(widget)
        widget.add_to_queue(first)
        widget.add_to_queue(second)

        queue_list = widget.findChild(QListWidget)
        assert queue_list is not None
        queue_item = queue_list.item(1)
        assert queue_item is not None
        QTest.mouseClick(
            queue_list.viewport(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            queue_list.visualItemRect(queue_item).center(),
        )

        assert player.loaded == ["second"]
        assert widget._queue.current_index == 1
