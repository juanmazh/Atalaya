"""Tarjeta destacada con rotación de noticias."""

from datetime import UTC, datetime

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QDesktopServices, QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ....config import Topic
from ....services.news.models import NewsItem
from ...components.chip import Chip
from ...components.elided_label import ElidedLabel
from ...theme.tokens import COLORS, RADIUS
from .news_card import format_relative_time

MAX_ITEMS = 5
FADE_DURATION_MS = 250
SECONDS_TO_MS = 1000
FADE_OUT = 1
FADE_IN = 2
IDLE = 0
CARD_MARGINS = 16
CARD_SPACING = 8


class FeaturedCard(QFrame):
    """Muestra una noticia destacada y rota entre las más recientes."""

    def __init__(
        self,
        rotation_seconds: int = 12,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._items: list[NewsItem] = []
        self._topics: dict[str, Topic] = {}
        self._current_index = 0
        self._rotation_seconds = rotation_seconds
        self._paused = False
        self._fade_phase = IDLE
        self.setObjectName("FeaturedNewsCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(180)
        self.setStyleSheet(
            f"QFrame#FeaturedNewsCard {{ background-color: {COLORS['surface_alt']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: {RADIUS}px; }}"
            f"QFrame#FeaturedNewsCard:hover {{ border-color: {COLORS['accent']}; }}"
        )
        self._build_ui()

        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._animation = QPropertyAnimation(self._effect, b"opacity", self)
        self._animation.setDuration(FADE_DURATION_MS)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._animation.finished.connect(self._finish_fade)

        self._rotation_timer = QTimer(self)
        self._rotation_timer.setInterval(max(1, rotation_seconds) * SECONDS_TO_MS)
        self._rotation_timer.timeout.connect(self._rotate)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(CARD_MARGINS, CARD_MARGINS, CARD_MARGINS, CARD_MARGINS)
        layout.setSpacing(CARD_SPACING)

        self._topic_chip = Chip("", parent=self)
        self._topic_chip.setCheckable(False)
        layout.addWidget(self._topic_chip, 0, Qt.AlignmentFlag.AlignLeft)

        self._title = ElidedLabel(max_lines=3, parent=self)
        self._title.setProperty("role", "heading")
        layout.addWidget(self._title, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        self._metadata = QLabel(self)
        self._metadata.setProperty("role", "muted")
        footer.addWidget(self._metadata)
        footer.addStretch()
        self._indicator = QLabel(self)
        self._indicator.setProperty("role", "muted")
        footer.addWidget(self._indicator)
        layout.addLayout(footer)

        for widget in (self._topic_chip, self._title, self._metadata, self._indicator):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_items(
        self,
        items: list[NewsItem],
        topics: dict[str, Topic],
        now: datetime | None = None,
    ) -> None:
        """Sustituye las noticias disponibles y muestra la más reciente."""
        self._animation.stop()
        self._fade_phase = IDLE
        self._effect.setOpacity(1.0)
        self._items = list(items[:MAX_ITEMS])
        self._topics = topics
        self._current_index = 0
        self.setVisible(bool(self._items))
        if self._items:
            self._render_current(now or datetime.now(UTC))
            self._restart_timer()
        else:
            self._rotation_timer.stop()

    def set_rotation_seconds(self, seconds: int) -> None:
        """Actualiza el intervalo de rotación."""
        self._rotation_seconds = seconds
        self._rotation_timer.setInterval(max(1, seconds) * SECONDS_TO_MS)
        self._restart_timer()

    def _restart_timer(self) -> None:
        if len(self._items) > 1 and self._rotation_seconds > 0 and not self._paused:
            self._rotation_timer.start()
        else:
            self._rotation_timer.stop()

    def _render_current(self, now: datetime) -> None:
        item = self._items[self._current_index]
        topic = self._topics.get(item.topic_id)
        topic_name = topic.name if topic is not None else item.topic_id
        topic_color = topic.color if topic is not None else COLORS["accent"]
        self._topic_chip.setText(topic_name)
        self._topic_chip.setStyleSheet(
            f"QPushButton#Chip {{ background-color: {COLORS['surface']}; "
            f"border: 1px solid {topic_color}; color: {COLORS['text']}; padding: 6px 10px; }}"
        )
        self._title.set_full_text(item.title)
        self._metadata.setText(
            f"{item.source or 'Fuente desconocida'} · {format_relative_time(item.published, now)}"
        )
        dots = ["●" if index == self._current_index else "○" for index in range(len(self._items))]
        self._indicator.setText(" ".join(dots))
        self.setToolTip(item.title)

    def _rotate(self) -> None:
        if self._paused or len(self._items) < 2:
            return
        self._fade_phase = FADE_OUT
        self._animation.stop()
        self._animation.setStartValue(1.0)
        self._animation.setEndValue(0.0)
        self._animation.start()

    def _finish_fade(self) -> None:
        if self._fade_phase == FADE_OUT:
            self._current_index = (self._current_index + 1) % len(self._items)
            self._render_current(datetime.now(UTC))
            self._fade_phase = FADE_IN
            self._animation.stop()
            self._animation.setStartValue(0.0)
            self._animation.setEndValue(1.0)
            self._animation.start()
        elif self._fade_phase == FADE_IN:
            self._effect.setOpacity(1.0)
            self._fade_phase = IDLE

    def enterEvent(self, event: QEvent) -> None:
        """Pausa la rotación mientras el cursor está encima."""
        self._paused = True
        self._rotation_timer.stop()
        self._animation.stop()
        self._effect.setOpacity(1.0)
        self._fade_phase = IDLE
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        """Reanuda la rotación al salir el cursor."""
        self._paused = False
        self._restart_timer()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Abre la noticia destacada con el botón principal."""
        if event.button() == Qt.MouseButton.LeftButton and self._items:
            QDesktopServices.openUrl(self._items[self._current_index].url)
            event.accept()
            return
        super().mouseReleaseEvent(event)
