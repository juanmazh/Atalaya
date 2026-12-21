"""Etiqueta que recorta texto al pintarlo sin cambiar su geometría."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFontMetrics, QPainter, QPaintEvent, QPalette
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from ..theme.tokens import SPACE_XS

MINIMUM_WIDTH = 5 * SPACE_XS
MINIMUM_LINES = 1


class ElidedLabel(QLabel):
    """Recorta al pintar para evitar el bucle resize → setText → resize."""

    def __init__(
        self,
        text: str = "",
        max_lines: int = 1,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__("", parent)
        self._full_text = ""
        self._max_lines = max(MINIMUM_LINES, max_lines)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.set_full_text(text)

    def set_full_text(self, text: str) -> None:
        """Actualiza el texto completo y solicita solo un repintado."""
        self._full_text = text
        self.setToolTip(text)
        self.update()

    def full_text(self) -> str:
        """Devuelve el texto completo sin el recorte de la última línea."""
        return self._full_text

    def text(self) -> str:
        """Devuelve el texto completo conservando la API de QLabel."""
        return self._full_text

    def sizeHint(self) -> QSize:
        """Devuelve una altura estable basada solo en el número de líneas."""
        return self._stable_size()

    def minimumSizeHint(self) -> QSize:
        """Devuelve el mismo tamaño mínimo estable que sizeHint."""
        return self._stable_size()

    def _stable_size(self) -> QSize:
        margins = self.contentsMargins()
        height = self.fontMetrics().lineSpacing() * self._max_lines
        height += margins.top() + margins.bottom()
        return QSize(MINIMUM_WIDTH, height)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Dibuja y recorta el texto sin modificar las propiedades Qt."""
        painter = QPainter(self)
        font = self.font()
        painter.setFont(font)
        color = self.palette().color(QPalette.ColorRole.WindowText)
        painter.setPen(color)

        rect = self.contentsRect()
        width = max(1, rect.width())
        metrics = QFontMetrics(font)
        lines = self._line_layout(width, metrics)
        baseline = rect.top() + metrics.ascent()
        for line in lines:
            painter.drawText(rect.left(), baseline, line)
            baseline += metrics.lineSpacing()
        painter.end()

    def _line_layout(self, width: int, metrics: QFontMetrics) -> list[str]:
        words = self._full_text.split()
        if not words:
            return []

        lines: list[str] = []
        current_words: list[str] = []
        current_width = 0
        space_width = metrics.horizontalAdvance(" ")
        for word in words:
            word_width = metrics.horizontalAdvance(word)
            separator_width = space_width if current_words else 0
            if current_words and current_width + separator_width + word_width > width:
                if len(lines) + 1 == self._max_lines:
                    lines.append(" ".join([*current_words, word]))
                    return self._elide_lines(lines, width, metrics, True)
                lines.append(" ".join(current_words))
                current_words = [word]
                current_width = word_width
            else:
                current_words.append(word)
                current_width += separator_width + word_width

        if current_words:
            lines.append(" ".join(current_words))
        return self._elide_lines(lines, width, metrics, False)

    @staticmethod
    def _elide_lines(
        lines: list[str],
        width: int,
        metrics: QFontMetrics,
        elide_last: bool,
    ) -> list[str]:
        elided = [
            metrics.elidedText(line, Qt.TextElideMode.ElideRight, width)
            if metrics.horizontalAdvance(line) > width
            else line
            for line in lines
        ]
        if elide_last and elided:
            elided[-1] = metrics.elidedText(elided[-1], Qt.TextElideMode.ElideRight, width)
        return elided
