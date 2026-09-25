"""Elemento visual de un resultado de YouTube."""

from collections.abc import Callable

from PySide6.QtCore import QSize, Qt, Slot
from PySide6.QtGui import QMouseEvent, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ....core.images import ImageLoader
from ....services.youtube.models import VideoResult
from ...components.elided_label import ElidedLabel
from ...theme.icons import icon_for
from ...theme.tokens import COLORS, WIDGET_ACCENTS

THUMBNAIL_WIDTH = 96
THUMBNAIL_HEIGHT = 54
ADD_BUTTON_SIZE = 44
BUTTON_ICON_SIZE = 22
ITEM_SPACING = 8


class ResultItem(QWidget):
    """Muestra una miniatura, el metadato y la acción de añadir."""

    def __init__(
        self,
        video: VideoResult,
        images: ImageLoader,
        on_play: Callable[[VideoResult], None],
        on_add: Callable[[VideoResult], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._video = video
        self._on_play = on_play
        self._on_add = on_add
        self.setObjectName("ResultItem")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(
            f"QWidget#ResultItem:hover {{ background-color: {COLORS['surface_alt']}; }}"
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(ITEM_SPACING)

        self._thumbnail = QLabel(self)
        self._thumbnail.setFixedSize(THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT)
        self._thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._thumbnail)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(ITEM_SPACING)
        self._title = ElidedLabel(video.title, max_lines=2, parent=self)
        text_layout.addWidget(self._title, 1)

        self._channel = QLabel(video.channel, self)
        self._channel.setProperty("role", "muted")
        text_layout.addWidget(self._channel)
        layout.addLayout(text_layout, 1)

        self._add_button = QPushButton(self)
        self._add_button.setProperty("variant", "icon")
        self._add_button.setFixedSize(ADD_BUTTON_SIZE, ADD_BUTTON_SIZE)
        self._add_button.setIcon(
            icon_for("plus", WIDGET_ACCENTS["music"], BUTTON_ICON_SIZE, self.devicePixelRatioF())
        )
        self._add_button.setIconSize(QSize(BUTTON_ICON_SIZE, BUTTON_ICON_SIZE))
        self._add_button.setToolTip("Añadir a la cola")
        self._add_button.setAccessibleName("Añadir a la cola")
        self._add_button.setVisible(True)
        self._add_button.clicked.connect(self._handle_add)
        layout.addWidget(self._add_button)

        if video.thumbnail_url is not None:
            images.load(video.thumbnail_url, self._set_thumbnail)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        """Reproduce el resultado con doble click fuera del botón de añadir."""
        if not self._add_button.geometry().contains(event.position().toPoint()):
            self._on_play(self._video)
        super().mouseDoubleClickEvent(event)

    @Slot(QPixmap)
    def _set_thumbnail(self, pixmap: QPixmap) -> None:
        self._thumbnail.setPixmap(
            pixmap.scaled(
                THUMBNAIL_WIDTH,
                THUMBNAIL_HEIGHT,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    @Slot(bool)
    def _handle_add(self, _checked: bool = False) -> None:
        self._on_add(self._video)
