"""Ejecución de tareas bloqueantes fuera del hilo de interfaz."""

import logging
from collections.abc import Callable

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal

LOGGER = logging.getLogger(__name__)


class WorkerSignals(QObject):
    """Señales de resultado de una tarea en segundo plano."""

    succeeded = Signal(object)
    failed = Signal(str)


class Worker(QRunnable):
    """Ejecuta una función y publica su resultado mediante señales."""

    def __init__(
        self,
        fn: Callable[..., object],
        args: tuple[object, ...],
        kwargs: dict[str, object],
        signals: WorkerSignals,
    ) -> None:
        super().__init__()
        self.signals = signals
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:
        """Ejecuta la función y notifica su resultado."""
        try:
            result = self._fn(*self._args, **self._kwargs)
        except Exception as error:
            LOGGER.exception("La tarea en segundo plano falló")
            self.signals.failed.emit(str(error))
        else:
            self.signals.succeeded.emit(result)
        finally:
            _ACTIVE_WORKERS.discard(self)


_ACTIVE_WORKERS: set[Worker] = set()


def run_in_thread[T](
    fn: Callable[..., T],
    *args: object,
    on_success: Callable[[T], None],
    on_error: Callable[[str], None],
    **kwargs: object,
) -> Worker:
    """Ejecuta una función en el grupo global de hilos de Qt."""
    signals = WorkerSignals()
    worker = Worker(fn, args, kwargs, signals)
    # La conexión encolada mantiene lambdas y partials en el hilo que creó las señales.
    signals.succeeded.connect(on_success, type=Qt.ConnectionType.QueuedConnection)
    signals.failed.connect(on_error, type=Qt.ConnectionType.QueuedConnection)
    _ACTIVE_WORKERS.add(worker)
    QThreadPool.globalInstance().start(worker)
    return worker
