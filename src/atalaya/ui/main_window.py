"""Ventana principal de Atalaya."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from itertools import pairwise
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QGuiApplication, QScreen, QShowEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..config import Prefs, Settings
from ..core.images import ImageLoader
from ..core.secrets import SecretStore, resolve_youtube_key
from ..services.aoe2.client import Aoe2CompanionClient
from ..services.news.aggregator import NewsAggregator
from ..services.news.google_news import GoogleNewsProvider
from ..services.youtube.search import YouTubeSearchClient
from ..services.youtube.videos import YouTubeVideosClient
from .components.card import Card
from .settings.screens import available_screens
from .settings.settings_dialog import SettingsDialog, copy_prefs_into
from .theme.icons import icon_for
from .theme.qss import build_stylesheet
from .theme.tokens import CONTROL_LARGE, ICON_LARGE, SPACE_XS, WIDGET_ACCENTS
from .widgets.aoe2.aoe2_widget import Aoe2Widget
from .widgets.music.music_widget import MusicWidget
from .widgets.news.news_widget import NewsWidget

if TYPE_CHECKING:
    import httpx

    from ..core.autostart import RunRegistry

MODULE_STRETCHES = {"music": 3, "news": 3, "aoe2": 4}
GRID_STRETCHES = tuple(MODULE_STRETCHES.values())
GRID_SPACING = SPACE_XS
WINDOW_MARGINS = SPACE_XS
SETTINGS_BUTTON_SIZE = CONTROL_LARGE
SETTINGS_ICON_SIZE = ICON_LARGE


class MainWindow(QMainWindow):
    """Compone las tarjetas de los módulos activos y abre los Ajustes."""

    def __init__(
        self,
        prefs: Prefs,
        settings: Settings,
        http: httpx.Client,
        persist_prefs: Callable[[], None],
        *,
        secret_store: SecretStore | None = None,
        registry: RunRegistry | None = None,
        screens: Callable[[], list[QScreen]] = available_screens,
    ) -> None:
        super().__init__()
        self._prefs = prefs
        self._settings = settings
        self._http = http
        self._persist_prefs = persist_prefs
        self._secret_store = secret_store
        self._registry = registry
        self._screens = screens
        self._images = ImageLoader(http)
        self._cards: list[Card] = []
        self._modules: tuple[str, ...] = ()
        self._music_widget: MusicWidget | None = None
        self._tab_order_applied = False
        self.setWindowTitle("Atalaya")
        self._build_ui()

    @property
    def modules(self) -> tuple[str, ...]:
        """Módulos con tarjeta en la ventana, en orden de columnas."""
        return self._modules

    @property
    def youtube_api_key(self) -> str | None:
        """La clave que se usa ahora: entorno o ``.env`` y, si no, el llavero."""
        return resolve_youtube_key(self._settings.youtube_api_key, self._secret_store)

    def _build_ui(self) -> None:
        central_widget = QWidget(self)
        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(
            WINDOW_MARGINS, WINDOW_MARGINS, WINDOW_MARGINS, WINDOW_MARGINS
        )
        root_layout.setSpacing(GRID_SPACING)

        grid_layout = QGridLayout()
        grid_layout.setHorizontalSpacing(GRID_SPACING)
        grid_layout.setVerticalSpacing(GRID_SPACING)
        self._modules = self._prefs.modules.enabled() or ("music",)
        self._cards = []
        self._music_widget = None
        for column, module in enumerate(self._modules):
            card = self._build_card(module)
            grid_layout.addWidget(card, 0, column)
            grid_layout.setColumnStretch(column, MODULE_STRETCHES[module])
            self._cards.append(card)

        root_layout.addLayout(grid_layout, 1)
        self.setCentralWidget(central_widget)

    def _build_card(self, module: str) -> Card:
        if module == "music":
            key = self.youtube_api_key
            search = YouTubeSearchClient(
                self._http,
                key,
                max_results=self._prefs.music.max_results,
                music_only=self._prefs.music.music_category_only,
            )
            videos = YouTubeVideosClient(self._http, key)
            card = Card("Música", accent=WIDGET_ACCENTS["music"], icon="music")
            music = MusicWidget(search, videos, self._images, self._prefs, self._persist_prefs)
            music.settings_requested.connect(partial(self.open_settings, "music"))
            card.set_content(music)
            self._music_widget = music
            self._add_settings_button(card, "music", "Ajustes de Música")
            return card
        if module == "news":
            aggregator = NewsAggregator(
                GoogleNewsProvider(self._http), max_items=self._prefs.news.max_items
            )
            return NewsWidget(
                aggregator,
                self._prefs,
                self._persist_prefs,
                open_settings=partial(self.open_settings, "news"),
            )
        aoe2 = Aoe2Widget(Aoe2CompanionClient(self._http), self._prefs, self._persist_prefs)
        self._add_settings_button(aoe2, "aoe2", "Ajustes de AoE2")
        return aoe2

    def _add_settings_button(self, card: Card, module: str, tooltip: str) -> None:
        button = QPushButton(card)
        button.setObjectName(f"SettingsButton_{module}")
        button.setProperty("variant", "icon")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFixedSize(SETTINGS_BUTTON_SIZE, SETTINGS_BUTTON_SIZE)
        button.setIcon(
            icon_for(
                "settings", WIDGET_ACCENTS[module], SETTINGS_ICON_SIZE, self.devicePixelRatioF()
            )
        )
        button.setIconSize(QSize(SETTINGS_ICON_SIZE, SETTINGS_ICON_SIZE))
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.clicked.connect(partial(self.open_settings, module))
        card.header_actions_layout().addWidget(button)

    def create_settings_dialog(self, section: str = "general") -> SettingsDialog:
        """Construye la ventana de Ajustes sobre las preferencias actuales."""
        return SettingsDialog(
            self._prefs,
            http=self._http,
            secret_store=self._secret_store,
            env_key=self._settings.youtube_api_key,
            screens=self._screens,
            registry=self._registry,
            section=section,
            parent=self,
        )

    def open_settings(self, section: str = "general", _checked: bool = False) -> None:
        """Abre Ajustes y, si el usuario guarda, aplica los cambios."""
        dialog = self.create_settings_dialog(section)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.apply_settings(dialog.edited_prefs)

    def apply_settings(self, edited: Prefs) -> None:
        """Copia las preferencias editadas, las guarda y rehace la ventana."""
        previous_screen = self._prefs.ui.screen_index
        previous_scale = self._prefs.ui.ui_scale
        copy_prefs_into(self._prefs, edited)
        self._persist_prefs()
        if self._prefs.ui.ui_scale != previous_scale:
            application = QApplication.instance()
            if isinstance(application, QApplication):
                application.setStyleSheet(build_stylesheet(self._prefs.ui.ui_scale))
        self.rebuild()
        if self._prefs.ui.screen_index != previous_screen:
            self.move_to_screen(self._prefs.ui.screen_index)

    def rebuild(self) -> None:
        """Cierra las tarjetas (parando sockets y temporizadores) y las vuelve a crear."""
        for card in self._cards:
            card.close()
        old_central = self.takeCentralWidget()
        if old_central is not None:
            old_central.deleteLater()
        self._build_ui()
        self._tab_order_applied = False
        if self.isVisible():
            self._tab_order_applied = True
            self._apply_tab_order()

    def move_to_screen(self, index: int | None) -> None:
        """Lleva la ventana a otra pantalla, saliendo y volviendo a pantalla completa."""
        screens = self._screens()
        screen = screens[index] if index is not None and 0 <= index < len(screens) else None
        if screen is None:
            primary = QGuiApplication.primaryScreen()
            if primary is None:
                return
            screen = primary
        was_full_screen = self.isFullScreen()
        if was_full_screen:
            self.showNormal()
        self.setScreen(screen)
        frame = self.frameGeometry()
        frame.moveCenter(screen.availableGeometry().center())
        self.move(frame.topLeft())
        if was_full_screen:
            self.showFullScreen()

    def showEvent(self, event: QShowEvent) -> None:
        """Aplica el recorrido con Tab en la primera mostrada, ya con layout.

        Ordenar por posición en pantalla exige que los widgets tengan geometría.
        En el constructor todavía no la tienen y ``mapTo`` devuelve el origen
        para todos, así que el orden acaba siendo el de construcción.
        """
        super().showEvent(event)
        if not self._tab_order_applied:
            self._tab_order_applied = True
            self._apply_tab_order()

    def _apply_tab_order(self) -> None:
        """Fija el recorrido con Tab en el orden visual, de izquierda a derecha.

        Sin esto Qt recorre los controles en el orden en que se construyeron,
        que es el del código, no el de la pantalla. Con el anillo de foco ya
        visible (regla ``:focus`` de la hoja global) el recorrido tiene que
        coincidir con lo que el usuario ve, o el foco salta de columna.
        """
        chain = [widget for card in self._cards for widget in tab_order_controls(card)]
        for first, second in pairwise(chain):
            QWidget.setTabOrder(first, second)


TAB_CONTROLS = (
    QAbstractButton,
    QCheckBox,
    QComboBox,
    QLineEdit,
    QListWidget,
    QSlider,
    QTabWidget,
)


def tab_order_controls(root: QWidget) -> list[QWidget]:
    """Devuelve los controles visibles de un widget en el orden en que se ven.

    Se filtra por tipo y no por ``focusPolicy`` porque los contenedores tienen
    foco aunque no sean pulsables, y se descartan los ocultos porque un
    ``QStackedWidget`` deja sus páginas inactive pero ``nextInFocusChain`` las
    sigue recorriendo. El orden es por posición vertical dentro de la tarjeta,
    que es como el usuario lee la columna.
    """
    controls = [
        widget
        for widget in root.findChildren(QWidget)
        if isinstance(widget, TAB_CONTROLS) and not widget.isHidden()
    ]
    return sorted(controls, key=lambda widget: widget.mapTo(root, QPoint(0, 0)).y())
