"""Vista de estado para contenidos cargando o con errores."""

from collections.abc import Callable

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from ..theme.tokens import SPACE_LG, SPACE_SM

ICON_ROLE = "display"
MESSAGE_ROLE = "body"
BUTTON_TEXT = "Reintentar"
CONTENT_PADDING = SPACE_LG
CONTENT_SPACING = SPACE_SM


class StateView(QWidget):
    """Muestra un icono, un mensaje y una acción opcional."""

    def __init__(
        self,
        icon: str,
        message: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._retry_callback: Callable[[], None] | None = None
        self.setObjectName("StateView")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            CONTENT_PADDING, CONTENT_PADDING, CONTENT_PADDING, CONTENT_PADDING
        )
        layout.setSpacing(CONTENT_SPACING)
        layout.addStretch()

        self._icon_label = QLabel(icon, self)
        self._icon_label.setProperty("role", ICON_ROLE)
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._icon_label)

        self._message_label = QLabel(message, self)
        self._message_label.setProperty("role", MESSAGE_ROLE)
        self._message_label.setWordWrap(True)
        self._message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._message_label)

        self._retry_button = QPushButton(BUTTON_TEXT, self)
        self._retry_button.setObjectName("RetryButton")
        self._retry_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._retry_button.clicked.connect(self._on_retry)
        self._retry_button.hide()
        layout.addWidget(self._retry_button, 0, Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()

    def set_icon(self, icon: str) -> None:
        """Cambia el icono textual de la vista."""
        self._icon_label.setText(icon)

    def set_message(self, message: str) -> None:
        """Cambia el mensaje de la vista."""
        self._message_label.setText(message)

    def set_retry_callback(
        self, callback: Callable[[], None] | None, text: str = BUTTON_TEXT
    ) -> None:
        """Configura la acción opcional del botón y su texto (por defecto, reintentar)."""
        self._retry_callback = callback
        self._retry_button.setText(text)
        self._retry_button.setVisible(callback is not None)

    @Slot(bool)
    def _on_retry(self, _checked: bool = False) -> None:
        if self._retry_callback is not None:
            self._retry_callback()
