"""WebSocket con reconexión para las partidas de AoE2 en directo."""

from functools import partial
from time import monotonic

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QAbstractSocket, QNetworkRequest
from PySide6.QtWebSockets import QWebSocket

from ....core.http import USER_AGENT

SECONDS_TO_MS = 1_000
PING_INTERVAL_MS = 30 * SECONDS_TO_MS
BACKOFF_RESET_SECONDS = 60
BACKOFF_RESET_MS = BACKOFF_RESET_SECONDS * SECONDS_TO_MS
INITIAL_BACKOFF_SECONDS = 2
MAX_BACKOFF_SECONDS = 60
GENERATION_PROPERTY = "pydesktopConnectionGeneration"

STATUS_CONNECTING = "connecting"
STATUS_CONNECTED = "connected"
STATUS_RECONNECTING = "reconnecting"
STATUS_DISCONNECTED = "disconnected"


class OngoingMatchesSocket(QObject):
    """Mantiene la conexión con las partidas en curso."""

    message_received = Signal(str)
    status_changed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._socket: QWebSocket | None = None
        self._ping_timer = QTimer(self)
        self._ping_timer.setInterval(PING_INTERVAL_MS)
        self._ping_timer.timeout.connect(self._send_ping)
        self._url: str | None = None
        self._started = False
        self._connected = False
        self._connected_at: float | None = None
        self._connection_token = 0
        self._generation = 0
        self._reconnect_token = 0
        self._backoff_seconds = INITIAL_BACKOFF_SECONDS
        self._reconnect_pending = False

    def start(self, url: str) -> None:
        """Inicia la conexión a la URL indicada."""
        self._generation += 1
        self._reconnect_token += 1
        self._url = url
        self._started = True
        self._connected = False
        self._connected_at = None
        self._reconnect_pending = False
        self._backoff_seconds = INITIAL_BACKOFF_SECONDS
        self._ping_timer.stop()
        self.status_changed.emit(STATUS_CONNECTING)
        self._replace_socket(self._generation)
        self._open(self._generation)

    def stop(self) -> None:
        """Detiene la conexión e invalida los reintentos pendientes."""
        self._generation += 1
        self._reconnect_token += 1
        self._started = False
        self._connected = False
        self._connected_at = None
        self._reconnect_pending = False
        self._url = None
        self._ping_timer.stop()
        self._dispose_socket()
        self.status_changed.emit(STATUS_DISCONNECTED)

    def restart(self, url: str) -> None:
        """Reinicia la conexión con una URL nueva."""
        self.start(url)

    def _replace_socket(self, generation: int) -> None:
        self._dispose_socket()
        socket = QWebSocket(parent=self)
        socket.setProperty(GENERATION_PROPERTY, generation)
        socket.connected.connect(self._on_connected)
        socket.disconnected.connect(self._on_disconnected)
        socket.errorOccurred.connect(self._on_error)
        socket.textMessageReceived.connect(self._on_text_message_received)
        self._socket = socket

    def _dispose_socket(self) -> None:
        current = self._socket
        self._socket = None
        if current is not None:
            current.abort()
            current.deleteLater()

    def _open(self, generation: int) -> None:
        if not self._is_current(generation) or self._socket is None:
            return
        request = QNetworkRequest(QUrl(self._url or ""))
        request.setRawHeader(b"User-Agent", USER_AGENT.encode("utf-8"))
        self._socket.open(request)

    def _on_connected(self) -> None:
        generation = self._sender_generation()
        if generation is None or not self._is_current(generation) or self._connected:
            return
        self._connected = True
        self._reconnect_token += 1
        self._reconnect_pending = False
        self._connection_token += 1
        connected_at = monotonic()
        self._connected_at = connected_at
        self._ping_timer.start()
        QTimer.singleShot(
            BACKOFF_RESET_MS,
            self,
            partial(
                self._reset_backoff,
                generation,
                self._connection_token,
                connected_at,
            ),
        )
        self.status_changed.emit(STATUS_CONNECTED)

    def _on_disconnected(self) -> None:
        generation = self._sender_generation()
        if generation is None or not self._is_current(generation):
            return
        self._connected = False
        self._connected_at = None
        self._ping_timer.stop()
        self._discard_sender()
        self._schedule_reconnect(generation)

    def _on_error(self, _error: QAbstractSocket.SocketError) -> None:
        generation = self._sender_generation()
        if generation is None or not self._is_current(generation):
            return
        self._connected = False
        self._connected_at = None
        self._ping_timer.stop()
        self._schedule_reconnect(generation)

    def _schedule_reconnect(self, generation: int) -> None:
        if not self._is_current(generation) or self._reconnect_pending:
            return
        delay_seconds = self._backoff_seconds
        self._backoff_seconds = min(delay_seconds * 2, MAX_BACKOFF_SECONDS)
        self._reconnect_token += 1
        reconnect_token = self._reconnect_token
        self._reconnect_pending = True
        self.status_changed.emit(STATUS_RECONNECTING)
        QTimer.singleShot(
            delay_seconds * SECONDS_TO_MS,
            self,
            partial(self._reconnect, generation, reconnect_token),
        )

    def _reconnect(self, generation: int, reconnect_token: int) -> None:
        if reconnect_token != self._reconnect_token or not self._is_current(generation):
            return
        self._reconnect_pending = False
        self._replace_socket(generation)
        self._open(generation)

    def _reset_backoff(
        self,
        generation: int,
        connection_token: int,
        connected_at: float,
    ) -> None:
        if (
            generation != self._generation
            or connection_token != self._connection_token
            or not self._started
            or not self._connected
            or self._connected_at != connected_at
            or monotonic() - connected_at < BACKOFF_RESET_SECONDS
        ):
            return
        self._backoff_seconds = INITIAL_BACKOFF_SECONDS

    def _send_ping(self) -> None:
        if self._started and self._connected and self._socket is not None:
            self._socket.ping()

    def _on_text_message_received(self, message: str) -> None:
        generation = self._sender_generation()
        if generation is not None and self._is_current(generation):
            self.message_received.emit(message)

    def _discard_sender(self) -> None:
        sender = self.sender()
        if not isinstance(sender, QWebSocket):
            return
        if sender is self._socket:
            self._socket = None
        sender.deleteLater()

    def _sender_generation(self) -> int | None:
        sender = self.sender()
        if not isinstance(sender, QWebSocket) or sender is not self._socket:
            return None
        generation = sender.property(GENERATION_PROPERTY)
        return generation if isinstance(generation, int) else None

    def _is_current(self, generation: int) -> bool:
        return generation == self._generation and self._started and self._url is not None
