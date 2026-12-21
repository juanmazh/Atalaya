"""Cola de reproducción de vídeos."""

from .models import VideoResult


class PlayQueue:
    """Gestiona el vídeo actual y los siguientes vídeos en cola."""

    def __init__(self) -> None:
        self._items: list[VideoResult] = []
        self._current_index: int | None = None

    def play_now(self, video: VideoResult) -> VideoResult:
        """Inserta un vídeo después del actual y lo reproduce."""
        if self._current_index is None:
            self._items.insert(0, video)
            self._current_index = 0
        else:
            self._current_index += 1
            self._items.insert(self._current_index, video)
        return video

    def play_index(self, index: int) -> VideoResult:
        """Selecciona y devuelve el vídeo de una posición concreta."""
        if not 0 <= index < len(self._items):
            raise IndexError("índice de cola fuera de rango")
        self._current_index = index
        return self._items[index]

    def add(self, video: VideoResult) -> None:
        """Añade un vídeo al final salvo duplicado consecutivo."""
        if not self._items or self._items[-1] != video:
            self._items.append(video)

    def next(self) -> VideoResult | None:
        """Avanza al siguiente vídeo, si existe."""
        if not self._items:
            return None
        if self._current_index is None:
            self._current_index = 0
        elif self._current_index >= len(self._items) - 1:
            return None
        else:
            self._current_index += 1
        return self.current

    def previous(self) -> VideoResult | None:
        """Retrocede al vídeo anterior, si existe."""
        if self._current_index is None or self._current_index == 0:
            return None
        self._current_index -= 1
        return self.current

    def remove(self, index: int) -> None:
        """Elimina un vídeo y conserva un índice actual válido."""
        if not 0 <= index < len(self._items):
            raise IndexError("índice de cola fuera de rango")
        was_current = index == self._current_index
        self._items.pop(index)
        if not self._items:
            self._current_index = None
        elif was_current:
            self._current_index = min(index, len(self._items) - 1)
        elif self._current_index is not None and index < self._current_index:
            self._current_index -= 1

    def clear(self) -> None:
        """Vacía la cola y restablece el vídeo actual."""
        self._items.clear()
        self._current_index = None

    @property
    def current(self) -> VideoResult | None:
        """Devuelve el vídeo actual."""
        if self._current_index is None:
            return None
        return self._items[self._current_index]

    @property
    def items(self) -> tuple[VideoResult, ...]:
        """Devuelve una instantánea de la cola."""
        return tuple(self._items)

    @property
    def current_index(self) -> int | None:
        """Devuelve el índice del vídeo actual."""
        return self._current_index
