"""Elemento visual de un resultado de YouTube."""

from collections.abc import Callable

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QFontMetrics, QMouseEvent, QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ....core.images import ImageLoader
from ....services.youtube.models import VideoResult
from ...theme.tokens import COLORS

THUMBNAIL_WIDTH = 96
THUMBNAIL_HEIGHT = 54
TITLE_HEIGHT = 44
ADD_BUTTON_SIZE = 44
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
        self._full_title = video.title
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
        self._title = QLabel(self._full_title, self)
        self._title.setMaximumHeight(TITLE_HEIGHT)
        self._title.setToolTip(self._full_title)
        self._title.setWordWrap(False)
        self._title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        text_layout.addWidget(self._title, 1)

        self._channel = QLabel(video.channel, self)
        self._channel.setProperty("role", "muted")
        text_layout.addWidget(self._channel)
        layout.addLayout(text_layout, 1)

        self._add_button = QPushButton("\uff0b", self)
        self._add_button.setProperty("variant", "icon")
        self._add_button.setFixedSize(ADD_BUTTON_SIZE, ADD_BUTTON_SIZE)
        self._add_button.setStyleSheet("font-size: 20px;")
        self._add_button.setToolTip("Añadir a la cola")
        self._add_button.setVisible(True)
        self._add_button.clicked.connect(self._handle_add)
        layout.addWidget(self._add_button)

        self._update_title()
        if video.thumbnail_url is not None:
            images.load(video.thumbnail_url, self._set_thumbnail)

    def _update_title(self) -> None:
        width = max(1, self._title.width())
        self._title.setText(self._elided_title(width))

    def _elided_title(self, width: int) -> str:
        metrics = QFontMetrics(self._title.font())
        words = self._full_title.split()
        if not words:
            return ""
        if metrics.horizontalAdvance(words[0]) > width:
            return metrics.elidedText(self._full_title, Qt.TextElideMode.ElideRight, width)

        first_line = words[0]
        first_word_count = 1
        while first_word_count < len(words):
            candidate = f"{first_line} {words[first_word_count]}"
            if metrics.horizontalAdvance(candidate) > width:
                break
            first_line = candidate
            first_word_count += 1

        if first_word_count == len(words):
            return metrics.elidedText(first_line, Qt.TextElideMode.ElideRight, width)
        second_line = " ".join(words[first_word_count:])
        return (
            f"{first_line}\n{metrics.elidedText(second_line, Qt.TextElideMode.ElideRight, width)}"
        )

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Recalcula el elidizado cuando cambia el ancho disponible."""
        super().resizeEvent(event)
        if hasattr(self, "_title"):
            self._update_title()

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
