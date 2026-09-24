"""Pruebas de la cola de reproducción."""

import pytest

from pydesktop.services.youtube.models import VideoResult
from pydesktop.services.youtube.queue import PlayQueue


def _video(video_id: str) -> VideoResult:
    return VideoResult(
        video_id=video_id,
        title=video_id,
        channel="Canal",
        thumbnail_url=None,
    )


def test_play_now_inserts_after_current() -> None:
    """Inserta el vídeo play_now después del actual y lo selecciona."""
    queue = PlayQueue()
    first = _video("a")
    second = _video("b")
    selected = _video("selected")
    queue.add(first)
    queue.add(second)

    assert queue.play_now(selected) is selected
    assert queue.items == (selected, first, second)
    assert queue.current is selected
    assert queue.current_index == 0


def test_play_index_selects_requested_video() -> None:
    """Selecciona directamente un vídeo y rechaza índices inválidos."""
    queue = PlayQueue()
    first = _video("a")
    second = _video("b")
    queue.add(first)
    queue.add(second)

    assert queue.play_index(1) is second
    assert queue.current is second
    assert queue.current_index == 1
    with pytest.raises(IndexError):
        queue.play_index(2)


def test_next_and_previous_stop_at_extremes() -> None:
    """Detiene la navegación en el primero y el último elemento."""
    queue = PlayQueue()
    first = _video("a")
    second = _video("b")
    third = _video("c")
    queue.add(first)
    queue.add(second)
    queue.add(third)

    assert queue.next() is first
    assert queue.previous() is None
    assert queue.next() is second
    assert queue.previous() is first
    assert queue.next() is second
    assert queue.next() is third
    assert queue.next() is None


def test_remove_current_selects_following_video() -> None:
    """Al quitar el actual selecciona el siguiente disponible."""
    queue = PlayQueue()
    first = _video("a")
    second = _video("b")
    third = _video("c")
    queue.add(first)
    queue.add(second)
    queue.add(third)
    queue.next()
    queue.next()

    queue.remove(1)

    assert queue.items == (first, third)
    assert queue.current is third
    assert queue.current_index == 1


def test_add_ignores_consecutive_duplicates_and_clear_resets() -> None:
    """Evita duplicados consecutivos y limpia el estado completo."""
    queue = PlayQueue()
    video = _video("a")
    queue.add(video)
    queue.add(video)
    queue.add(video)
    queue.next()

    assert queue.items == (video,)
    assert queue.current is video

    queue.clear()

    assert queue.items == ()
    assert queue.current is None
    assert queue.current_index is None
