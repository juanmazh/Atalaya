"""Puente QWebChannel para el reproductor de YouTube."""

from PySide6.QtCore import QObject, Signal, Slot


class PlayerBridge(QObject):
    """Recibe los eventos del reproductor desde JavaScript."""

    ready = Signal()
    state_changed = Signal(int)
    error = Signal(int)

    @Slot()
    def on_ready(self) -> None:
        """Notifica que el reproductor está listo."""
        self.ready.emit()

    @Slot(int)
    def on_state(self, state: int) -> None:
        """Notifica un cambio de estado de reproducción."""
        self.state_changed.emit(state)

    @Slot(int)
    def on_error(self, error: int) -> None:
        """Notifica un error de reproducción."""
        self.error.emit(error)
