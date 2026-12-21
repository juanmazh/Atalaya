"""Puente QWebChannel para el reproductor de YouTube."""

import json
import logging
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot

LOGGER = logging.getLogger(__name__)


class PlayerBridge(QObject):
    """Recibe los eventos del reproductor desde JavaScript."""

    ready = Signal()
    state_changed = Signal(int)
    error = Signal(int)
    playlist_changed = Signal(object, int)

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

    @Slot(str)
    def on_playlist_changed(self, payload: str) -> None:
        """Notifica la lista del reproductor y el índice del que suena.

        El aviso llega como texto JSON porque ``QWebChannel`` no tiene un tipo
        de array con conversiones fiables. Un aviso que no encaja se descarta con
        un aviso en el log: el reproductor manda lo que manda y un dato raro no
        puede dejar la lista a medias ni tumbar la aplicación.
        """
        playlist = _parse_playlist(payload)
        if playlist is None:
            return
        self.playlist_changed.emit(playlist[0], playlist[1])


def _parse_playlist(payload: str) -> tuple[list[str], int] | None:
    """Convierte el aviso del reproductor en identificadores e índice."""
    try:
        data: Any = json.loads(payload)
    except ValueError:
        LOGGER.warning("El reproductor mandó una lista que no es JSON")
        return None
    if not isinstance(data, dict):
        LOGGER.warning("El reproductor mandó una lista que no es un objeto")
        return None

    video_ids = data.get("ids")
    index = data.get("index")
    if not isinstance(video_ids, list) or not all(isinstance(item, str) for item in video_ids):
        LOGGER.warning("El reproductor mandó una lista sin identificadores de texto")
        return None
    if not isinstance(index, int) or isinstance(index, bool):
        LOGGER.warning("El reproductor mandó un índice de lista que no es un entero")
        return None
    return list(video_ids), index
