"""Vista QtWebEngine del reproductor de YouTube."""

import json
from importlib.resources import files

from PySide6.QtCore import QFile, QIODevice, QUrl, Signal
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QWidget

from ...theme.tokens import COLORS
from .player_bridge import PlayerBridge

BASE_URL = "https://pydesktop.local/"
QWEBCHANNEL_RESOURCE = ":/qtwebchannel/qwebchannel.js"
QWEBCHANNEL_MARKER = "/*__QWEBCHANNEL_JS__*/"
BACKGROUND_MARKER = "$player_bg"
PLAYER_RESOURCE = "player.html"
VIDEO_RATIO = 9 / 16


def _read_qwebchannel_script() -> str:
    resource = QFile(QWEBCHANNEL_RESOURCE)
    if not resource.open(QIODevice.OpenModeFlag.ReadOnly):
        raise RuntimeError("No se pudo cargar qwebchannel.js")
    return bytes(resource.readAll()).decode("utf-8")


class PlayerView(QWebEngineView):
    """Gestiona el HTML, QWebChannel y la cola de comandos del reproductor."""

    ready = Signal()
    state_changed = Signal(int)
    error = Signal(int)
    playlist_changed = Signal(object, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ready = False
        self._pending_commands: list[str] = []
        self._bridge = PlayerBridge(self)
        self._channel = QWebChannel(self.page())
        self._channel.registerObject("bridge", self._bridge)
        self.page().setWebChannel(self._channel)
        self._bridge.ready.connect(self._on_ready)
        self._bridge.state_changed.connect(self._on_state_changed)
        self._bridge.error.connect(self._on_error)
        self._bridge.playlist_changed.connect(self._on_playlist_changed)
        self.settings().setAttribute(
            QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture,
            False,
        )
        self.setHtml(self._build_html(), QUrl(BASE_URL))

    def _build_html(self) -> str:
        template = (
            files("pydesktop.ui.widgets.music")
            .joinpath(PLAYER_RESOURCE)
            .read_text(encoding="utf-8")
        )
        return template.replace(QWEBCHANNEL_MARKER, _read_qwebchannel_script()).replace(
            BACKGROUND_MARKER, COLORS["bg"]
        )

    def hasHeightForWidth(self) -> bool:
        """Mantiene la relación de aspecto 16:9."""
        return True

    def heightForWidth(self, width: int) -> int:
        """Calcula la altura correspondiente al ancho disponible."""
        return max(1, round(width * VIDEO_RATIO))

    def load_video(self, video_id: str) -> None:
        """Carga un vídeo mediante una llamada JSON segura."""
        self._run_command(f"window.pd.load({json.dumps(video_id)})")

    def start_mix(self, video_id: str) -> None:
        """Pide al reproductor el Mix automático de un vídeo."""
        self._run_command(f"window.pd.startMix({json.dumps(video_id)})")

    def play(self) -> None:
        """Pide al reproductor que continúe."""
        self._run_command("window.pd.play()")

    def pause(self) -> None:
        """Pide al reproductor que se detenga."""
        self._run_command("window.pd.pause()")

    def next_video(self) -> None:
        """Pide al reproductor la siguiente canción de su lista."""
        self._run_command("window.pd.next()")

    def previous_video(self) -> None:
        """Pide al reproductor la canción anterior de su lista."""
        self._run_command("window.pd.previous()")

    def set_volume(self, volume: int) -> None:
        """Establece el volumen mediante una llamada JSON segura."""
        self._run_command(f"window.pd.setVolume({json.dumps(int(volume))})")

    def _run_command(self, command: str) -> None:
        if self._ready:
            self.page().runJavaScript(command)
        else:
            self._pending_commands.append(command)

    def _on_ready(self) -> None:
        self._ready = True
        pending_commands = self._pending_commands
        self._pending_commands = []
        for command in pending_commands:
            self.page().runJavaScript(command)
        self.ready.emit()

    def _on_state_changed(self, state: int) -> None:
        self.state_changed.emit(state)

    def _on_error(self, error: int) -> None:
        self.error.emit(error)

    def _on_playlist_changed(self, video_ids: object, index: int) -> None:
        self.playlist_changed.emit(video_ids, index)
