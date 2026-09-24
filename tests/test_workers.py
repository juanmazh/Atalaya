"""Pruebas de los workers de PyDesktop."""

from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from pydesktop.core.workers import run_in_thread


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

    with qtbot.waitSignal(worker.signals.succeeded, timeout=2000):
        pass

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

    with qtbot.waitSignal(worker.signals.failed, timeout=2000):
        pass

    assert results == []
    assert errors == ["fallo controlado"]
