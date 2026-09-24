"""Barra superior de PyDesktop."""

from datetime import datetime

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

MARGINS = 16
TIMER_INTERVAL_MS = 60_000
SECONDS_PER_MINUTE = 60
WEEKDAYS = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")
MONTHS = (
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sep",
    "oct",
    "nov",
    "dic",
)


class TopBar(QWidget):
    """Muestra el nombre de la aplicación, la hora y la fecha."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(MARGINS, MARGINS, MARGINS, MARGINS)

        title = QLabel("PyDesktop", self)
        title.setProperty("role", "heading")
        layout.addWidget(title)
        layout.addStretch()

        self._time_label = QLabel(self)
        self._time_label.setProperty("role", "display")
        layout.addWidget(self._time_label)

        self._date_label = QLabel(self)
        self._date_label.setProperty("role", "muted")
        layout.addWidget(self._date_label)

        self._timer = QTimer(self)
        self._timer.setInterval(TIMER_INTERVAL_MS)
        self._timer.timeout.connect(self._update_clock)
        self._update_clock()
        self._timer.start(self._milliseconds_to_next_minute())

    def _milliseconds_to_next_minute(self) -> int:
        now = datetime.now()
        remaining = (SECONDS_PER_MINUTE - now.second) * 1000
        return max(1, remaining - now.microsecond // 1000)

    def _update_clock(self) -> None:
        now = datetime.now()
        self._time_label.setText(now.strftime("%H:%M"))
        self._date_label.setText(f"{WEEKDAYS[now.weekday()]} {now.day} {MONTHS[now.month - 1]}")
