"""Pruebas de los workers de Atalaya."""

from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from atalaya.core.workers import run_in_thread


def _double(value: int) -> int:
    return value * 2


def _fail() -> None:
    raise RuntimeError("fallo controlado")


def test_worker_success(qtbot: QtBot) -> None:
    """Entrega el resultado y ejecuta la lambda en el hilo principal."""
    main_thread = QApplication.instance().thread()
    results: list[object] = []
    callback_threads: list[bool] = []
    errors: list[str] = []
    worker = run_in_thread(
        _double,
        21,
        on_success=lambda value: (
            results.append(value),
            callback_threads.append(QThread.currentThread() == main_thread),
        ),
        on_error=errors.append,
    )

    # Se espera al resultado y no a la señal: si el worker acaba antes de que
    # ``waitSignal`` conecte, la señal ya se emitió y el test se la pierde. La
    # referencia a ``worker`` tiene que seguir viva: sin ella sus señales se
    # destruyen y el resultado encolado no llega.
    qtbot.waitUntil(lambda: results != [], timeout=2000)
    assert worker.signals is not None

    assert results == [42]
    assert callback_threads == [True]
    assert errors == []


def test_worker_error(qtbot: QtBot) -> None:
    """Entrega el texto de una excepción sin propagarla al hilo de UI."""
    results: list[object] = []
    errors: list[str] = []
    worker = run_in_thread(
        _fail,
        on_success=results.append,
        on_error=errors.append,
    )

    qtbot.waitUntil(lambda: errors != [], timeout=2000)
    assert worker.signals is not None

    assert results == []
    assert errors == ["fallo controlado"]
