"""Páginas de la ventana de Ajustes.

Cada página carga una copia de las preferencias con ``load`` y la escribe con
``apply``. El diálogo y el asistente de primer arranque reutilizan las mismas
páginas, así que no hay dos formularios que mantener.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QScreen, QShowEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...config import MODULE_ORDER, Prefs
from ...core import autostart
from ...core.secrets import YOUTUBE_KEY_NAME, SecretStore
from ...core.workers import Worker, run_in_thread
from ...services.aoe2.client import SPAIN_COUNTRY
from ...services.youtube.api import QuotaExceededError, YouTubeError
from ...services.youtube.videos import YouTubeVideosClient
from ..theme.tokens import SPACE_MD, SPACE_XS
from ..widgets.news.topics_dialog import TopicsDialog
from .screens import describe_screen, identify_screens

if TYPE_CHECKING:
    import httpx

    from ...core.autostart import RunRegistry

MODULE_LABELS = {"music": "Música", "news": "Noticias", "aoe2": "AoE2 en directo"}
SCALE_OPTIONS = (0.75, 1.0, 1.25, 1.5, 1.75, 2.0)
MAX_RESULTS_OPTIONS = (10, 15, 25, 50)
REFRESH_OPTIONS = (5, 10, 15, 30, 60)
MAX_AGE_OPTIONS = (1, 3, 7, 14, 30)
TOP_N_OPTIONS = (50, 100, 250, 500)
SCOPE_OPTIONS = (("Mundial", None), ("España", SPAIN_COUNTRY))
PAGE_SPACING = SPACE_MD
ROW_SPACING = SPACE_XS
KEY_CHECK_VIDEO_ID = "jfKfPfyJRdk"
KEY_GUIDE_URL = "https://github.com/juanmazh/atalaya#clave-de-youtube"
PRIMARY_SCREEN_LABEL = "La pantalla principal de Windows"


def _closest_index(options: Sequence[float], value: float) -> int:
    return min(range(len(options)), key=lambda index: abs(options[index] - value))


def _combo(parent: QWidget, options: Sequence[float], suffix: str = "") -> QComboBox:
    combo = QComboBox(parent)
    combo.setCursor(Qt.CursorShape.PointingHandCursor)
    for option in options:
        text = f"{option:g}{suffix}" if isinstance(option, float) else f"{option}{suffix}"
        combo.addItem(text, option)
    return combo


def _select_value(combo: QComboBox, options: Sequence[float], value: float) -> None:
    combo.setCurrentIndex(_closest_index(options, value))


def _hint(text: str, parent: QWidget) -> QLabel:
    label = QLabel(text, parent)
    label.setProperty("role", "muted")
    label.setWordWrap(True)
    return label


class SettingsPage(QWidget):
    """Base de las páginas: título, layout y el contrato ``load``/``apply``."""

    title = ""
    section = ""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(PAGE_SPACING)
        heading = QLabel(self.title, self)
        heading.setProperty("role", "heading")
        self._layout.addWidget(heading)

    def finish_layout(self) -> None:
        """Empuja el contenido hacia arriba."""
        self._layout.addStretch(1)

    def load(self, prefs: Prefs) -> None:
        """Rellena los controles desde las preferencias."""

    def apply(self, prefs: Prefs) -> None:
        """Escribe en las preferencias lo que muestran los controles."""

    def commit(self) -> None:
        """Guarda lo que no vive en ``prefs.json`` (llavero, registro)."""

    def validation_error(self) -> str | None:
        """Devuelve un motivo para no poder guardar, o ``None``."""
        return None


class GeneralPage(SettingsPage):
    """Módulos visibles y arranque con Windows."""

    title = "General"
    section = "general"

    def __init__(
        self,
        registry: RunRegistry | None,
        parent: QWidget | None = None,
        *,
        show_autostart: bool = True,
    ) -> None:
        super().__init__(parent)
        self._registry = registry
        self._layout.addWidget(_hint("Elige qué tarjetas quieres ver.", self))
        self._module_checks: dict[str, QCheckBox] = {}
        for name in MODULE_ORDER:
            check = QCheckBox(MODULE_LABELS[name], self)
            check.setCursor(Qt.CursorShape.PointingHandCursor)
            check.toggled.connect(self._update_module_locks)
            self._module_checks[name] = check
            self._layout.addWidget(check)

        self._autostart_check = QCheckBox("Arrancar con Windows", self)
        self._autostart_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self._autostart_available = (
            show_autostart and registry is not None and autostart.is_supported()
        )
        self._autostart_check.setVisible(self._autostart_available)
        self._layout.addSpacing(ROW_SPACING)
        self._layout.addWidget(self._autostart_check)
        self.finish_layout()

    def module_check(self, name: str) -> QCheckBox:
        """Interruptor de un módulo, para tests y para el asistente."""
        return self._module_checks[name]

    @property
    def autostart_check(self) -> QCheckBox:
        """Interruptor de arranque con Windows."""
        return self._autostart_check

    def load(self, prefs: Prefs) -> None:
        for name, check in self._module_checks.items():
            check.blockSignals(True)
            check.setChecked(getattr(prefs.modules, name))
            check.blockSignals(False)
        self._update_module_locks()
        if self._autostart_available and self._registry is not None:
            self._autostart_check.setChecked(autostart.is_enabled(self._registry))

    def apply(self, prefs: Prefs) -> None:
        for name, check in self._module_checks.items():
            setattr(prefs.modules, name, check.isChecked())

    def commit(self) -> None:
        if self._autostart_available and self._registry is not None:
            enabled = self._autostart_check.isChecked()
            if enabled != autostart.is_enabled(self._registry):
                autostart.set_enabled(self._registry, enabled)

    def _update_module_locks(self, _checked: bool = False) -> None:
        """Impide apagar el último módulo encendido."""
        checked = [check for check in self._module_checks.values() if check.isChecked()]
        for check in self._module_checks.values():
            check.setEnabled(not (len(checked) == 1 and check.isChecked()))

    def validation_error(self) -> str | None:
        if not any(check.isChecked() for check in self._module_checks.values()):
            return "Deja al menos una tarjeta activa."
        return None


class ScreenPage(SettingsPage):
    """Pantalla donde se abre Atalaya y escala de la interfaz."""

    title = "Pantalla"
    section = "screen"

    def __init__(
        self,
        screens: Callable[[], list[QScreen]],
        parent: QWidget | None = None,
        *,
        identify_on_show: bool = True,
    ) -> None:
        super().__init__(parent)
        self._screens = screens
        self._identify_on_show = identify_on_show
        self._identified = False
        self._identifiers: list[QWidget] = []

        self._layout.addWidget(
            _hint("Pulsa Identificar para ver el número de cada pantalla.", self)
        )
        self._screen_list = QListWidget(self)
        self._screen_list.setCursor(Qt.CursorShape.PointingHandCursor)
        self._layout.addWidget(self._screen_list)
        self._identify_button = QPushButton("Identificar", self)
        self._identify_button.setProperty("variant", "ghost")
        self._identify_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._identify_button.clicked.connect(self.identify)
        self._layout.addWidget(self._identify_button, 0, Qt.AlignmentFlag.AlignLeft)

        form = QFormLayout()
        self._scale_combo = QComboBox(self)
        self._scale_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        for option in SCALE_OPTIONS:
            self._scale_combo.addItem(f"{round(option * 100)} %", option)
        form.addRow("Tamaño de la interfaz", self._scale_combo)
        self._layout.addLayout(form)
        self.finish_layout()

    @property
    def screen_list(self) -> QListWidget:
        """Lista de pantallas: la fila 0 es la principal de Windows."""
        return self._screen_list

    @property
    def scale_combo(self) -> QComboBox:
        """Selector de escala."""
        return self._scale_combo

    def load(self, prefs: Prefs) -> None:
        self._screen_list.clear()
        primary = QListWidgetItem(PRIMARY_SCREEN_LABEL)
        primary.setData(Qt.ItemDataRole.UserRole, None)
        self._screen_list.addItem(primary)
        screens = self._screens()
        for index, screen in enumerate(screens):
            item = QListWidgetItem(describe_screen(index, screen))
            item.setData(Qt.ItemDataRole.UserRole, index)
            self._screen_list.addItem(item)
        selected = prefs.ui.screen_index
        row = 0 if selected is None or not 0 <= selected < len(screens) else selected + 1
        self._screen_list.setCurrentRow(row)
        _select_value(self._scale_combo, SCALE_OPTIONS, prefs.ui.ui_scale)

    def apply(self, prefs: Prefs) -> None:
        item = self._screen_list.currentItem()
        prefs.ui.screen_index = None if item is None else item.data(Qt.ItemDataRole.UserRole)
        prefs.ui.ui_scale = float(self._scale_combo.currentData())

    def identify(self, _checked: bool = False) -> None:
        """Muestra el número de cada pantalla durante unos segundos."""
        self._identifiers = identify_screens(self._screens())

    def showEvent(self, event: QShowEvent) -> None:
        """Identifica las pantallas la primera vez que se ve la página."""
        super().showEvent(event)
        if self._identify_on_show and not self._identified and len(self._screens()) > 1:
            self._identified = True
            self.identify()


class MusicPage(SettingsPage):
    """Clave de YouTube y búsqueda."""

    title = "Música"
    section = "music"
    key_checked = Signal(str)

    def __init__(
        self,
        store: SecretStore | None,
        http: httpx.Client,
        env_key: str | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._store = store
        self._http = http
        self._env_key = env_key
        self._check_worker: Worker | None = None

        hint = _hint(
            "La búsqueda usa tu propia clave de la YouTube Data API v3. Es gratuita y se "
            "guarda en el Administrador de credenciales de Windows, nunca en un archivo. "
            f'<a href="{KEY_GUIDE_URL}">Cómo conseguirla</a>.',
            self,
        )
        hint.setTextFormat(Qt.TextFormat.RichText)
        hint.setOpenExternalLinks(True)
        self._layout.addWidget(hint)

        row = QHBoxLayout()
        row.setSpacing(ROW_SPACING)
        self._key_input = QLineEdit(self)
        self._key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._key_input.setPlaceholderText("Pega aquí tu clave de YouTube")
        self._key_input.textChanged.connect(self._on_key_edited)
        self._check_button = QPushButton("Comprobar", self)
        self._check_button.setProperty("variant", "ghost")
        self._check_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._check_button.clicked.connect(self.check_key)
        row.addWidget(self._key_input, 1)
        row.addWidget(self._check_button)
        self._layout.addLayout(row)

        self._key_status = QLabel("", self)
        self._key_status.setProperty("role", "muted")
        self._key_status.setWordWrap(True)
        self._layout.addWidget(self._key_status)
        if env_key:
            self._key_status.setText(
                "Ahora mismo manda la clave de ATALAYA_YOUTUBE_API_KEY (entorno o .env)."
            )

        form = QFormLayout()
        self._music_only_check = QCheckBox("Buscar solo música", self)
        self._music_only_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self._max_results_combo = _combo(self, MAX_RESULTS_OPTIONS)
        form.addRow("", self._music_only_check)
        form.addRow("Resultados por búsqueda", self._max_results_combo)
        self._layout.addLayout(form)
        self.finish_layout()

    @property
    def key_input(self) -> QLineEdit:
        """Campo de la clave."""
        return self._key_input

    @property
    def key_status(self) -> QLabel:
        """Línea de estado de la comprobación."""
        return self._key_status

    def load(self, prefs: Prefs) -> None:
        stored = self._store.get(YOUTUBE_KEY_NAME) if self._store is not None else None
        self._key_input.blockSignals(True)
        self._key_input.setText(stored or "")
        self._key_input.blockSignals(False)
        self._music_only_check.setChecked(prefs.music.music_category_only)
        _select_value(self._max_results_combo, MAX_RESULTS_OPTIONS, prefs.music.max_results)

    def apply(self, prefs: Prefs) -> None:
        prefs.music.music_category_only = self._music_only_check.isChecked()
        prefs.music.max_results = int(self._max_results_combo.currentData())

    def commit(self) -> None:
        if self._store is None:
            return
        key = self._key_input.text().strip()
        if key:
            self._store.set(YOUTUBE_KEY_NAME, key)
        else:
            self._store.delete(YOUTUBE_KEY_NAME)

    def check_key(self, _checked: bool = False) -> None:
        """Comprueba la clave con una llamada de 1 unidad fuera del hilo de interfaz."""
        key = self._key_input.text().strip()
        if not key:
            self._set_status("Escribe una clave para comprobarla.")
            return
        self._check_button.setEnabled(False)
        self._set_status("Comprobando…")
        # Hay que guardar el worker: si nadie lo referencia, sus señales se destruyen al
        # terminar y el resultado encolado no llega nunca a la interfaz.
        self._check_worker = run_in_thread(
            check_youtube_key,
            self._http,
            key,
            on_success=self._on_check_finished,
            on_error=self._on_check_finished,
        )

    def _on_check_finished(self, message: object) -> None:
        self._check_button.setEnabled(True)
        self._set_status(str(message))

    def _on_key_edited(self, _text: str) -> None:
        self._set_status("")

    def _set_status(self, message: str) -> None:
        self._key_status.setText(message)
        self.key_checked.emit(message)


KEY_VALID = "Clave válida: ya puedes buscar."
KEY_VALID_NO_QUOTA = "La clave es válida, pero hoy ya no le queda cuota."
KEY_INVALID = (
    "YouTube no acepta esta clave. Revisa que la copiaste entera y que la API está activada."
)
KEY_UNREACHABLE = "No se pudo contactar con YouTube para comprobarla."


def check_youtube_key(http: httpx.Client, key: str) -> str:
    """Devuelve un texto con el resultado de probar la clave (1 unidad de cuota)."""
    client = YouTubeVideosClient(http, key)
    try:
        client.videos([KEY_CHECK_VIDEO_ID])
    except QuotaExceededError:
        return KEY_VALID_NO_QUOTA
    except YouTubeError as error:
        if "HTTP" in str(error):
            return KEY_INVALID
        return KEY_UNREACHABLE
    return KEY_VALID


class NewsPage(SettingsPage):
    """Temas activos, editor de temas y frecuencia de Noticias."""

    title = "Noticias"
    section = "news"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._prefs: Prefs | None = None
        self._layout.addWidget(_hint("Marca los temas que quieres ver.", self))
        self._topic_list = QListWidget(self)
        self._topic_list.setCursor(Qt.CursorShape.PointingHandCursor)
        self._layout.addWidget(self._topic_list)
        self._edit_button = QPushButton("Editar temas…", self)
        self._edit_button.setProperty("variant", "ghost")
        self._edit_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._edit_button.clicked.connect(self._edit_topics)
        self._layout.addWidget(self._edit_button, 0, Qt.AlignmentFlag.AlignLeft)

        form = QFormLayout()
        self._refresh_combo = _combo(self, REFRESH_OPTIONS, " min")
        self._max_age_combo = _combo(self, MAX_AGE_OPTIONS, " días")
        form.addRow("Actualizar cada", self._refresh_combo)
        form.addRow("Noticias de hasta", self._max_age_combo)
        self._layout.addLayout(form)
        self.finish_layout()

    @property
    def topic_list(self) -> QListWidget:
        """Lista de temas con casilla."""
        return self._topic_list

    def load(self, prefs: Prefs) -> None:
        self._prefs = prefs
        self._fill_topics()
        _select_value(self._refresh_combo, REFRESH_OPTIONS, prefs.news.refresh_minutes)
        _select_value(self._max_age_combo, MAX_AGE_OPTIONS, prefs.news.max_age_days)

    def apply(self, prefs: Prefs) -> None:
        self._sync_checks(prefs)
        prefs.news.refresh_minutes = int(self._refresh_combo.currentData())
        prefs.news.max_age_days = int(self._max_age_combo.currentData())

    def _fill_topics(self) -> None:
        self._topic_list.clear()
        if self._prefs is None:
            return
        for topic in self._prefs.news.topics:
            item = QListWidgetItem(topic.name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if topic.enabled else Qt.CheckState.Unchecked)
            item.setData(Qt.ItemDataRole.UserRole, topic.id)
            self._topic_list.addItem(item)

    def _sync_checks(self, prefs: Prefs) -> None:
        checked = {
            self._topic_list.item(row).data(Qt.ItemDataRole.UserRole): (
                self._topic_list.item(row).checkState() == Qt.CheckState.Checked
            )
            for row in range(self._topic_list.count())
        }
        for topic in prefs.news.topics:
            if topic.id in checked:
                topic.enabled = checked[topic.id]

    def _edit_topics(self, _checked: bool = False) -> None:
        if self._prefs is None:
            return
        self._sync_checks(self._prefs)
        dialog = TopicsDialog(self._prefs.news.topics, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._prefs.news.topics = dialog.topics()
            self._fill_topics()


class Aoe2Page(SettingsPage):
    """Clasificación vigilada y perfiles seguidos de AoE2."""

    title = "AoE2 en directo"
    section = "aoe2"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        form = QFormLayout()
        self._scope_combo = QComboBox(self)
        self._scope_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        for label, country in SCOPE_OPTIONS:
            self._scope_combo.addItem(label, country)
        self._top_combo = _combo(self, TOP_N_OPTIONS)
        self._profiles_input = QLineEdit(self)
        self._profiles_input.setPlaceholderText("Por ejemplo: 3810018, 25193605")
        form.addRow("Clasificación", self._scope_combo)
        form.addRow("Jugadores del top", self._top_combo)
        form.addRow("Perfiles que sigues", self._profiles_input)
        self._layout.addLayout(form)
        self._layout.addWidget(
            _hint(
                "Los perfiles seguidos salen siempre arriba. Es el número que aparece en la "
                "dirección de su perfil en aoe2companion.com.",
                self,
            )
        )
        self.finish_layout()

    @property
    def profiles_input(self) -> QLineEdit:
        """Campo de perfiles seguidos."""
        return self._profiles_input

    def load(self, prefs: Prefs) -> None:
        scope = prefs.aoe2.country_filter if prefs.aoe2.country_filter == SPAIN_COUNTRY else None
        self._scope_combo.setCurrentIndex(self._scope_combo.findData(scope))
        _select_value(self._top_combo, TOP_N_OPTIONS, prefs.aoe2.top_n)
        self._profiles_input.setText(", ".join(str(pid) for pid in prefs.aoe2.watch_profile_ids))

    def apply(self, prefs: Prefs) -> None:
        prefs.aoe2.country_filter = self._scope_combo.currentData()
        prefs.aoe2.top_n = int(self._top_combo.currentData())
        prefs.aoe2.watch_profile_ids = parse_profile_ids(self._profiles_input.text())

    def validation_error(self) -> str | None:
        text = self._profiles_input.text()
        invalid = [part for part in _split_ids(text) if not part.isdigit()]
        if invalid:
            return f"Los perfiles de AoE2 son números: revisa «{invalid[0]}»."
        return None


def _split_ids(text: str) -> list[str]:
    return [part.strip() for part in text.replace(";", ",").split(",") if part.strip()]


def parse_profile_ids(text: str) -> list[int]:
    """Convierte "1, 2 ,3" en ``[1, 2, 3]`` sin repetidos y conservando el orden."""
    seen: dict[int, None] = {}
    for part in _split_ids(text):
        if part.isdigit():
            seen.setdefault(int(part), None)
    return list(seen)
