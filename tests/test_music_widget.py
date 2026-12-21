"""Pruebas de smoke del widget de música."""

from collections.abc import Callable

import httpx
from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QCheckBox,
    QLabel,
    QListWidget,
    QPushButton,
    QSlider,
    QTabWidget,
    QWidget,
)
from pytestqt.qtbot import QtBot

from pydesktop.config import Prefs
from pydesktop.core.images import ImageLoader
from pydesktop.services.youtube.api import YouTubeError
from pydesktop.services.youtube.models import VideoResult
from pydesktop.services.youtube.search import YouTubeSearchClient
from pydesktop.ui.theme.tokens import CONTROL_LARGE, ICON_LARGE, SPACE_XS, TOUCH_TARGET
from pydesktop.ui.widgets.music.music_widget import (
    RADIO_THUMBNAIL_HEIGHT,
    RADIO_THUMBNAIL_WIDTH,
    MusicWidget,
)
from pydesktop.ui.widgets.music.result_item import CARD_OBJECT_NAME, ResultItem


class _FakePlayer(QWidget):
    ready = Signal()
    state_changed = Signal(int)
    error = Signal(int)
    playlist_changed = Signal(object, int)

    def __init__(self) -> None:
        super().__init__()
        self.loaded: list[str] = []
        self.mixes: list[str] = []
        self.skips: list[str] = []
        self.volume = 0

    def load_video(self, video_id: str) -> None:
        self.loaded.append(video_id)

    def start_mix(self, video_id: str) -> None:
        self.mixes.append(video_id)

    def play(self) -> None:
        return None

    def pause(self) -> None:
        return None

    def set_volume(self, volume: int) -> None:
        self.volume = volume

    def next_video(self) -> None:
        self.skips.append("next")

    def previous_video(self) -> None:
        self.skips.append("previous")


class _FakeSearch:
    _api_key = "test-key"

    def __init__(self, videos: list[VideoResult]) -> None:
        self.videos = videos
        self.query = ""

    def search(self, query: str) -> list[VideoResult]:
        self.query = query
        return self.videos


class _FakeVideos:
    """Cliente de metadatos que responde lo que se le pide o falla."""

    _api_key = "test-key"

    def __init__(
        self,
        videos: dict[str, VideoResult] | None = None,
        error: str | None = None,
    ) -> None:
        self._videos = videos or {}
        self._error = error
        self.requested: list[list[str]] = []

    def videos(self, video_ids: list[str]) -> dict[str, VideoResult]:
        self.requested.append(list(video_ids))
        if self._error is not None:
            raise YouTubeError(self._error)
        known = self._videos
        return {video_id: known[video_id] for video_id in video_ids if video_id in known}


class _FakeImages:
    """Entrega una miniatura en cuanto se le pide, sin red."""

    def __init__(self) -> None:
        self.requested: list[str] = []

    def load(self, url: str, callback: Callable[[QPixmap], None]) -> None:
        self.requested.append(url)
        pixmap = QPixmap(RADIO_THUMBNAIL_WIDTH, RADIO_THUMBNAIL_HEIGHT)
        pixmap.fill(Qt.GlobalColor.white)
        callback(pixmap)


def _video(video_id: str) -> VideoResult:
    return VideoResult(
        video_id=video_id,
        title=f"Título {video_id}",
        channel="Canal",
        thumbnail_url=None,
    )


def _radio_video(video_id: str) -> VideoResult:
    return VideoResult(
        video_id=video_id,
        title=f"Título {video_id}",
        channel="Canal",
        thumbnail_url=f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg",
    )


def _widget(
    qtbot: QtBot,
    *,
    search: _FakeSearch | None = None,
    videos: _FakeVideos | None = None,
    prefs: Prefs | None = None,
    persist_prefs: Callable[[], None] | None = None,
    player: _FakePlayer | None = None,
    images: ImageLoader | _FakeImages | None = None,
) -> MusicWidget:
    """Construye el widget con dobles de red y devuelve el widget listo."""
    transport = httpx.MockTransport(lambda request: httpx.Response(200))
    with httpx.Client(transport=transport) as http:
        widget = MusicWidget(
            search if search is not None else _FakeSearch([]),
            videos if videos is not None else _FakeVideos(),
            images if images is not None else ImageLoader(http),
            prefs if prefs is not None else Prefs(),
            persist_prefs if persist_prefs is not None else lambda: None,
            player if player is not None else _FakePlayer(),
        )
        qtbot.addWidget(widget)
        return widget


def test_music_widget_shows_initial_empty_message(qtbot: QtBot) -> None:
    """Muestra el estado inicial centrado antes de buscar."""
    widget = _widget(qtbot)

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

    widget = _widget(qtbot, search=search, prefs=prefs, persist_prefs=persist_prefs, player=player)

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
        widget = MusicWidget(
            search,
            _FakeVideos(),
            ImageLoader(http),
            Prefs(),
            lambda: None,
            _FakePlayer(),
        )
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
    widget = _widget(qtbot, player=player)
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


def test_radio_button_matches_the_other_controls(qtbot: QtBot) -> None:
    """El botón de radio mide lo mismo que los otros tres y arranca apagado."""
    widget = _widget(qtbot)
    widget.show()

    buttons = [widget._previous_button, widget._play_button, widget._next_button]
    for button in [*buttons, widget._radio_button]:
        assert button.width() == CONTROL_LARGE
        assert button.height() == CONTROL_LARGE
        assert button.iconSize().width() == ICON_LARGE
        assert not button.icon().isNull()
        assert button.cursor().shape() == Qt.CursorShape.PointingHandCursor

    assert widget._radio_button.accessibleName() == "Radio"
    assert not widget._radio_button.isEnabled()


def test_radio_button_lights_up_with_a_video_and_starts_the_mix(qtbot: QtBot) -> None:
    """Con un vídeo cargado el botón se enciende y siembra el Mix de ese vídeo."""
    player = _FakePlayer()
    widget = _widget(qtbot, player=player)

    assert not widget._radio_button.isEnabled()
    widget.play_now(_video("semilla"))

    assert widget._radio_button.isEnabled()
    QTest.mouseClick(widget._radio_button, Qt.MouseButton.LeftButton)

    assert player.mixes == ["semilla"]
    assert widget._mode == "radio"
    assert widget.findChildren(QTabWidget)[0].tabText(1) == "Radio"


def test_autoplay_switch_starts_marked_and_saves_on_change(qtbot: QtBot) -> None:
    """El interruptor nace marcado y guarda la preferencia al cambiarlo."""
    prefs = Prefs()
    persisted: list[bool] = []
    widget = _widget(
        qtbot,
        prefs=prefs,
        persist_prefs=lambda: persisted.append(True),
    )
    check = widget.findChild(QCheckBox)
    assert check is not None
    assert check.text() == "Auto"
    assert check.isChecked()
    assert not persisted

    check.setChecked(False)
    assert prefs.music.autoplay_radio is False
    assert persisted == [True]

    check.setChecked(True)
    assert prefs.music.autoplay_radio is True
    assert persisted == [True, True]


def test_playing_a_result_leaves_the_radio_without_touching_the_queue(qtbot: QtBot) -> None:
    """Reproducir o encolar un resultado devuelve al modo cola con la cola intacta."""
    first = _video("first")
    second = _video("second")
    player = _FakePlayer()
    widget = _widget(qtbot, player=player)
    widget.add_to_queue(first)
    widget.add_to_queue(second)
    widget.play_now(first)
    queued_before = widget._queue.items

    widget._handle_radio_clicked()
    assert widget._mode == "radio"
    assert widget._queue.items == queued_before

    widget.add_to_queue(_video("tercero"))
    assert widget._mode == "queue"
    assert widget.findChildren(QTabWidget)[0].tabText(1) == f"Cola ({len(widget._queue.items)})"

    widget._handle_radio_clicked()
    assert widget._mode == "radio"
    widget.play_now(_video("cuarto"))
    assert widget._mode == "queue"
    assert widget.findChildren(QTabWidget)[0].tabText(1) == f"Cola ({len(widget._queue.items)})"
    assert player.loaded[-1] == "cuarto"


def test_skip_buttons_follow_the_active_mode(qtbot: QtBot) -> None:
    """En radio anterior y siguiente van al reproductor y la cola no se mueve."""
    first = _video("first")
    second = _video("second")
    player = _FakePlayer()
    widget = _widget(qtbot, player=player)
    widget.play_now(first)
    widget.add_to_queue(second)

    widget._handle_next_clicked()
    assert player.loaded == ["first", "second"]
    assert player.skips == []

    widget._handle_radio_clicked()
    widget._handle_next_clicked()
    widget._handle_previous_clicked()
    assert player.skips == ["next", "previous"]
    assert player.loaded == ["first", "second"]

    player.state_changed.emit(0)
    assert widget._queue.current_index == 1
    player.error.emit(101)
    assert widget._queue.current_index == 1


def test_ending_the_queue_starts_the_radio_when_autoplay_is_on(qtbot: QtBot) -> None:
    """Al terminarse la cola con "Auto" marcado arranca el Mix del último vídeo."""
    first = _video("first")
    player = _FakePlayer()
    prefs = Prefs()
    widget = _widget(qtbot, player=player, prefs=prefs)
    widget.play_now(first)

    player.state_changed.emit(0)

    assert player.mixes == ["first"]
    assert widget._mode == "radio"
    assert widget.findChildren(QTabWidget)[0].tabText(1) == "Radio"
    assert widget._status_label.text() != "Fin de la cola"


def test_ending_the_queue_stops_when_autoplay_is_off(qtbot: QtBot) -> None:
    """Con "Auto" desmarcado la cola se acaba avisando y sin radio."""
    player = _FakePlayer()
    prefs = Prefs()
    prefs.music.autoplay_radio = False
    widget = _widget(qtbot, player=player, prefs=prefs)
    widget.play_now(_video("first"))

    player.state_changed.emit(0)

    assert player.mixes == []
    assert widget._mode == "queue"
    assert widget._status_label.text() == "Fin de la cola"
    assert widget.findChildren(QTabWidget)[0].tabText(1) == "Cola (1)"


def test_playlist_notice_paints_the_ids_and_asks_for_the_metadata(qtbot: QtBot) -> None:
    """El aviso del reproductor pinta el Mix con ids y pide los metadatos."""
    ids = [f"mix{index}" for index in range(12)]
    videos = _FakeVideos({video_id: _radio_video(video_id) for video_id in ids})
    player = _FakePlayer()
    widget = _widget(qtbot, player=player, videos=videos, images=_FakeImages())
    widget.play_now(_video("semilla"))
    widget._handle_radio_clicked()

    player.playlist_changed.emit(list(ids), 3)

    queue_list = widget.findChild(QListWidget)
    assert queue_list is not None
    assert queue_list.count() == 12
    assert queue_list.item(3).text() == f"▶ {ids[3]}"
    assert queue_list.item(4).text() == ids[4]

    qtbot.waitUntil(lambda: videos.requested == [ids])
    qtbot.waitUntil(lambda: queue_list.item(0).text() == f"Título {ids[0]} — Canal")
    assert queue_list.item(3).text() == f"▶ Título {ids[3]} — Canal"
    assert not queue_list.item(0).icon().isNull()
    assert widget._now_playing.text() == f"Título {ids[3]}"


def test_playlist_notice_keeps_the_ids_when_the_metadata_fails(qtbot: QtBot) -> None:
    """Si los títulos no llegan, el Mix sigue sonando y el aviso lo explica."""
    ids = [f"mix{index}" for index in range(3)]
    videos = _FakeVideos(error="YouTube devolvió un error HTTP 500")
    player = _FakePlayer()
    widget = _widget(qtbot, player=player, videos=videos)
    widget.play_now(_video("semilla"))
    widget._handle_radio_clicked()

    player.playlist_changed.emit(list(ids), 1)
    qtbot.waitUntil(lambda: "títulos del mix" in widget._status_label.text())

    queue_list = widget.findChild(QListWidget)
    assert queue_list is not None
    assert queue_list.item(1).text() == f"▶ {ids[1]}"
    assert player.mixes == ["semilla"]


def test_radio_list_is_read_only(qtbot: QtBot) -> None:
    """En radio un clic en la fila no reproduce ni quita nada."""
    ids = ["mix0", "mix1"]
    videos = _FakeVideos({video_id: _radio_video(video_id) for video_id in ids})
    player = _FakePlayer()
    widget = _widget(qtbot, player=player, videos=videos, images=_FakeImages())
    widget.play_now(_video("semilla"))
    widget._handle_radio_clicked()
    player.playlist_changed.emit(list(ids), 0)
    qtbot.waitUntil(lambda: widget._queue_list.item(0).text() == "▶ Título mix0 — Canal")

    queue_list = widget.findChild(QListWidget)
    assert queue_list is not None
    row = queue_list.visualItemRect(queue_list.item(1))
    QTest.mouseClick(
        queue_list.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        row.center(),
    )
    widget._show_queue_menu(row.center())

    assert player.loaded == ["semilla"]
    assert player.skips == []
    assert queue_list.count() == 2
    assert widget._queue.current_index == 0
    assert queue_list.iconSize() == QSize(RADIO_THUMBNAIL_WIDTH, RADIO_THUMBNAIL_HEIGHT)
