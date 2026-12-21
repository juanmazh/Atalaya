"""Elemento visual de un resultado de YouTube."""

from collections.abc import Callable

from PySide6.QtCore import QSize, Qt, Slot
from PySide6.QtGui import QMouseEvent, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ....core.images import ImageLoader
from ....services.youtube.models import VideoResult
from ...components.clickable_card import ClickableCard
from ...components.elided_label import ElidedLabel
from ...theme.icons import icon_for
from ...theme.tokens import CONTROL_LARGE, ICON_LARGE, SPACE_XS, WIDGET_ACCENTS

CARD_OBJECT_NAME = "ResultItem"
THUMBNAIL_WIDTH = 12 * SPACE_XS
THUMBNAIL_HEIGHT = 54
ROW_MINIMUM_HEIGHT = CONTROL_LARGE
ADD_BUTTON_TOOLTIP = "Añadir a la cola"


class ResultItem(ClickableCard):
    """Muestra una miniatura, el metadato y la acción de añadir."""

    def __init__(
        self,
        video: VideoResult,
        images: ImageLoader,
        on_play: Callable[[VideoResult], None],
        on_add: Callable[[VideoResult], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(CARD_OBJECT_NAME, parent=parent)
        self._video = video
        self._on_play = on_play
        self._on_add = on_add
        self.setMinimumHeight(ROW_MINIMUM_HEIGHT)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_XS)

        self._thumbnail = QLabel(self)
        self._thumbnail.setFixedSize(THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT)
        self._thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._thumbnail)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(SPACE_XS)
        self._title = ElidedLabel(video.title, max_lines=2, parent=self)
        text_layout.addWidget(self._title, 1)

        self._channel = QLabel(video.channel, self)
        self._channel.setProperty("role", "muted")
        text_layout.addWidget(self._channel)
        layout.addLayout(text_layout, 1)

        self._add_button = QPushButton(self)
        self._add_button.setProperty("variant", "icon")
        self._add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_button.setFixedSize(CONTROL_LARGE, CONTROL_LARGE)
        self._add_button.setIcon(
            icon_for("plus", WIDGET_ACCENTS["music"], ICON_LARGE, self.devicePixelRatioF())
        )
        self._add_button.setIconSize(QSize(ICON_LARGE, ICON_LARGE))
        self._add_button.setToolTip(ADD_BUTTON_TOOLTIP)
        self._add_button.setAccessibleName(ADD_BUTTON_TOOLTIP)
        self._add_button.clicked.connect(self._handle_add)
        layout.addWidget(self._add_button)

        if video.thumbnail_url is not None:
            images.load(video.thumbnail_url, self._set_thumbnail)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        """Reproduce el resultado con doble click fuera del botón de añadir.

        ``activate`` se deja sin sobrescribir a propósito: un click simple no
        reproduce ni añade nada, como antes de migrar a ``ClickableCard``. Añadir
        es del botón y reproducir, del doble click.
        """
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
