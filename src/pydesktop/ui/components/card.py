"""Tarjeta base para los widgets de PyDesktop."""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..theme.icons import load_icon
from ..theme.sheets import card_header_sheet
from ..theme.tokens import (
    CARD_HEADER_HEIGHT,
    CONTROL_TINT_ALPHA,
    ICON_MEDIUM,
    SPACE_MD,
    SPACE_XS,
)
from .state_view import StateView

HEADER_OBJECT_NAME = "CardHeader"
HEADER_PADDING_HORIZONTAL = SPACE_MD
HEADER_PADDING_VERTICAL = SPACE_XS
BODY_PADDING = SPACE_MD
CONTENT_SPACING = SPACE_XS
LOADING_TEXT = "Cargando\u2026"


class Card(QFrame):
    """Contenedor con cabecera, contenido y estados de carga o error."""

    def __init__(
        self,
        title: str,
        subtitle: str | None = None,
        parent: QWidget | None = None,
        *,
        accent: str | None = None,
        icon: str | None = None,
    ) -> None:
        super().__init__(parent)
        self._content: QWidget | None = None
        self.setObjectName("Card")

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(self._build_header(title, subtitle, accent, icon))

        self._stack = QStackedWidget(self)
        self._content_page = QWidget(self._stack)
        self._content_layout = QVBoxLayout(self._content_page)
        self._content_layout.setContentsMargins(
            BODY_PADDING, BODY_PADDING, BODY_PADDING, BODY_PADDING
        )
        self._content_layout.setSpacing(CONTENT_SPACING)
        self._stack.addWidget(self._content_page)

        self._loading_view = StateView("\u2026", LOADING_TEXT, self._stack)
        self._error_view = StateView("!", "", self._stack)
        self._stack.addWidget(self._loading_view)
        self._stack.addWidget(self._error_view)
        root_layout.addWidget(self._stack, 1)
        self._stack.setCurrentWidget(self._content_page)

    def _build_header(
        self,
        title: str,
        subtitle: str | None,
        accent: str | None,
        icon: str | None,
    ) -> QWidget:
        header = QWidget(self)
        header.setObjectName(HEADER_OBJECT_NAME)
        header.setFixedHeight(CARD_HEADER_HEIGHT)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(
            HEADER_PADDING_HORIZONTAL,
            HEADER_PADDING_VERTICAL,
            HEADER_PADDING_HORIZONTAL,
            HEADER_PADDING_VERTICAL,
        )
        header_layout.setSpacing(CONTENT_SPACING)

        title_label = QLabel(title, header)
        title_label.setProperty("role", "title")
        title_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        if accent is not None:
            title_label.setStyleSheet(f"color: {accent};")
            header.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            header.setStyleSheet(
                card_header_sheet(HEADER_OBJECT_NAME, accent, tint_alpha=CONTROL_TINT_ALPHA)
            )
            if icon is not None:
                icon_label = QLabel(header)
                icon_label.setPixmap(load_icon(icon, accent, ICON_MEDIUM, self.devicePixelRatioF()))
                header_layout.addWidget(icon_label)
        header_layout.addWidget(title_label)

        if subtitle is not None:
            subtitle_label = QLabel(subtitle, header)
            subtitle_label.setProperty("role", "muted")
            header_layout.addWidget(subtitle_label)

        self._header_actions_layout = QHBoxLayout()
        self._header_actions_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.addStretch(1)
        header_layout.addLayout(self._header_actions_layout)
        return header

    def header_actions_layout(self) -> QHBoxLayout:
        """Devuelve la zona de acciones de la cabecera."""
        return self._header_actions_layout

    def set_content(self, widget: QWidget) -> None:
        """Sustituye el contenido principal de la tarjeta."""
        if self._content is not None:
            self._content_layout.removeWidget(self._content)
            self._content.deleteLater()
        self._content = widget
        self._content_layout.addWidget(widget)
        self.show_content()

    def show_content(self) -> None:
        """Muestra la página de contenido."""
        self._stack.setCurrentWidget(self._content_page)

    def show_loading(self, text: str = LOADING_TEXT) -> None:
        """Muestra el estado de carga."""
        self._loading_view.set_message(text)
        self._loading_view.set_retry_callback(None)
        self._stack.setCurrentWidget(self._loading_view)

    def show_error(self, message: str, on_retry: Callable[[], None]) -> None:
        """Muestra el estado de error y su acción de reintento."""
        self._error_view.set_message(message)
        self._error_view.set_retry_callback(on_retry)
        self._stack.setCurrentWidget(self._error_view)
