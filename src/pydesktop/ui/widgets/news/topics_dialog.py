"""Diálogo para gestionar los temas de noticias."""

import unicodedata
from typing import Literal, cast

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ....config import Topic
from ...theme.sheets import color_button_sheet
from ...theme.tokens import (
    COLORS,
    CONTROL_SMALL,
    SPACE_2XS,
    SPACE_MD,
    SPACE_XS,
    TOPIC_PALETTE,
)

LIST_WIDTH = 15 * SPACE_MD
COLOR_BUTTON_NAME = "TopicColorButton"
COLOR_BUTTON_SIZE = CONTROL_SMALL
DIALOG_WIDTH = 95 * SPACE_XS
DIALOG_HEIGHT = 30 * SPACE_MD
HELP_TEXT = 'Sintaxis: "frase exacta" · OR · -excluir'
FALLBACK_SLUG = "tema"
SLUG_SEPARATOR = "-"


def _slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.casefold())
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    slug = "".join(
        character if character.isalnum() else SLUG_SEPARATOR for character in ascii_value
    )
    return "-".join(part for part in slug.split(SLUG_SEPARATOR) if part) or FALLBACK_SLUG


def _unique_slug(name: str, existing_ids: set[str]) -> str:
    base = _slugify(name)
    slug = base
    suffix = 2
    while slug in existing_ids:
        slug = f"{base}{SLUG_SEPARATOR}{suffix}"
        suffix += 1
    return slug


class TopicsDialog(QDialog):
    """Permite añadir, editar y eliminar temas de noticias."""

    def __init__(self, topics: list[Topic], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._topics = [topic.model_copy(deep=True) for topic in topics]
        self._selected_index = -1
        self._selected_color = TOPIC_PALETTE[0]
        self.setWindowTitle("Editar temas")
        self.resize(DIALOG_WIDTH, DIALOG_HEIGHT)
        self._build_ui()
        initial_row = 0 if self._topics else -1
        self._refresh_list(initial_row)

    def _build_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        content_layout = QHBoxLayout()
        root_layout.addLayout(content_layout, 1)

        self._list = QListWidget(self)
        self._list.setFixedWidth(LIST_WIDTH)
        self._list.currentRowChanged.connect(self._load_selected)
        content_layout.addWidget(self._list)

        actions_widget = QWidget(self)
        actions = QHBoxLayout(actions_widget)
        actions.setContentsMargins(0, 0, 0, 0)
        self._add_button = QPushButton("Añadir", actions_widget)
        self._add_button.setProperty("variant", "ghost")
        self._delete_button = QPushButton("Eliminar", self)
        self._delete_button.setProperty("variant", "ghost")
        self._add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_button.clicked.connect(self._start_add)
        self._delete_button.clicked.connect(self._delete_selected)
        actions.addWidget(self._add_button)
        actions.addWidget(self._delete_button)
        content_layout.addWidget(actions_widget, 0, Qt.AlignmentFlag.AlignTop)

        form = QFormLayout()
        self._name_input = QLineEdit(self)
        self._query_input = QLineEdit(self)
        self._language_combo = QComboBox(self)
        self._language_combo.addItem("Español", "es")
        self._language_combo.addItem("Inglés", "en")
        self._active_check = QCheckBox("Activo", self)
        self._active_check.setCursor(Qt.CursorShape.PointingHandCursor)
        form.addRow("Nombre", self._name_input)
        form.addRow("Consulta", self._query_input)
        form.addRow("Idioma", self._language_combo)
        form.addRow("Color", self._build_color_chooser())
        form.addRow("", self._active_check)
        help_label = QLabel(HELP_TEXT, self)
        help_label.setProperty("role", "muted")
        help_label.setWordWrap(True)
        form.addRow("Ayuda", help_label)
        content_layout.addLayout(form, 1)

        self._button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        save_button = self._button_box.button(QDialogButtonBox.StandardButton.Save)
        cancel_button = self._button_box.button(QDialogButtonBox.StandardButton.Cancel)
        if save_button is not None:
            save_button.setText("Guardar")
        if cancel_button is not None:
            cancel_button.setText("Cancelar")
        self._button_box.accepted.connect(self._save_and_close)
        self._button_box.rejected.connect(self.reject)
        for button in self._dialog_buttons():
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        root_layout.addWidget(self._button_box)

    def _dialog_buttons(self) -> list[QPushButton]:
        """Los botones que aporta el ``QDialogButtonBox``, si existen."""
        return [
            button
            for button in (
                self._button_box.button(QDialogButtonBox.StandardButton.Save),
                self._button_box.button(QDialogButtonBox.StandardButton.Cancel),
            )
            if button is not None
        ]

    def _build_color_chooser(self) -> QWidget:
        chooser = QWidget(self)
        layout = QHBoxLayout(chooser)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_2XS)
        self._color_group = QButtonGroup(chooser)
        self._color_group.setExclusive(True)
        for index, color in enumerate(TOPIC_PALETTE):
            button = QPushButton("●", chooser)
            button.setObjectName(COLOR_BUTTON_NAME)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            button.setFixedSize(COLOR_BUTTON_SIZE, COLOR_BUTTON_SIZE)
            button.setCheckable(True)
            button.setAccessibleName(f"Color {index + 1}")
            button.setToolTip(color)
            button.setStyleSheet(
                color_button_sheet(
                    COLOR_BUTTON_NAME, color, COLOR_BUTTON_SIZE, label_color=COLORS["bg"]
                )
            )
            self._color_group.addButton(button, index)
            layout.addWidget(button)
        self._color_group.idClicked.connect(self._select_color)
        self._color_group.button(0).setChecked(True)
        return chooser

    def topics(self) -> list[Topic]:
        """Devuelve una copia de los temas guardados."""
        return [topic.model_copy(deep=True) for topic in self._topics]

    def _refresh_list(self, selected_index: int) -> None:
        self._list.blockSignals(True)
        self._list.clear()
        for topic in self._topics:
            status = "activo" if topic.enabled else "inactivo"
            item = QListWidgetItem(f"●  {topic.name} ({status})")
            item.setForeground(QColor(topic.color))
            self._list.addItem(item)
        self._list.blockSignals(False)
        if self._topics:
            self._list.setCurrentRow(max(0, min(selected_index, len(self._topics) - 1)))
        else:
            self._selected_index = -1
            self._clear_form()

    def _load_selected(self, index: int) -> None:
        self._selected_index = index
        if index < 0 or index >= len(self._topics):
            return
        topic = self._topics[index]
        self._name_input.setText(topic.name)
        self._query_input.setText(topic.query)
        language_index = self._language_combo.findData(topic.lang)
        self._language_combo.setCurrentIndex(max(0, language_index))
        self._active_check.setChecked(topic.enabled)
        color_index = TOPIC_PALETTE.index(topic.color) if topic.color in TOPIC_PALETTE else 0
        self._select_color(color_index)

    def _start_add(self) -> None:
        self._list.clearSelection()
        self._selected_index = -1
        self._name_input.clear()
        self._query_input.clear()
        self._language_combo.setCurrentIndex(0)
        self._active_check.setChecked(True)
        self._select_color(0)
        self._name_input.setFocus()

    def _delete_selected(self) -> None:
        if self._selected_index < 0 or self._selected_index >= len(self._topics):
            return
        del self._topics[self._selected_index]
        next_row = min(self._selected_index, len(self._topics) - 1)
        self._refresh_list(next_row)

    def _select_color(self, color_index: int) -> None:
        if not 0 <= color_index < len(TOPIC_PALETTE):
            return
        self._selected_color = TOPIC_PALETTE[color_index]
        button = self._color_group.button(color_index)
        if button is not None:
            button.setChecked(True)

    def _clear_form(self) -> None:
        self._name_input.clear()
        self._query_input.clear()
        self._language_combo.setCurrentIndex(0)
        self._active_check.setChecked(True)
        self._select_color(0)

    def _save_and_close(self) -> None:
        name = self._name_input.text().strip()
        query = self._query_input.text().strip()
        if not name or not query:
            QMessageBox.warning(
                self,
                "Tema incompleto",
                "El nombre y la consulta son obligatorios.",
            )
            return

        language_data = self._language_combo.currentData()
        if language_data not in ("es", "en"):
            return
        language = cast(Literal["es", "en"], language_data)
        existing_ids = {
            topic.id for index, topic in enumerate(self._topics) if index != self._selected_index
        }
        topic = Topic(
            id=_unique_slug(name, existing_ids),
            name=name,
            query=query,
            lang=language,
            color=self._selected_color,
            enabled=self._active_check.isChecked(),
        )
        if self._selected_index >= 0:
            self._topics[self._selected_index] = topic
        else:
            self._topics.append(topic)
        self.accept()
