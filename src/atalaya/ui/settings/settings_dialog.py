"""Ventana de Ajustes con barra lateral de secciones."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QScreen
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...config import Prefs
from ...core.secrets import SecretStore
from ..theme.tokens import SPACE_LG, SPACE_MD, SPACE_XS
from .pages import Aoe2Page, GeneralPage, MusicPage, NewsPage, ScreenPage, SettingsPage

if TYPE_CHECKING:
    import httpx

    from ...core.autostart import RunRegistry

SIDEBAR_WIDTH = 25 * SPACE_XS
DIALOG_WIDTH = 100 * SPACE_XS
DIALOG_HEIGHT = 75 * SPACE_XS
DIALOG_SPACING = SPACE_LG
CONTENT_SPACING = SPACE_MD
REBUILD_NOTICE = "Al guardar, las tarjetas se vuelven a cargar y la música empieza de cero."


class SettingsDialog(QDialog):
    """Edita una copia de las preferencias; ``edited_prefs`` la devuelve al aceptar."""

    def __init__(
        self,
        prefs: Prefs,
        *,
        http: httpx.Client,
        secret_store: SecretStore | None,
        env_key: str | None,
        screens: Callable[[], list[QScreen]],
        registry: RunRegistry | None = None,
        section: str = "general",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Ajustes de Atalaya")
        self.resize(DIALOG_WIDTH, DIALOG_HEIGHT)
        self._prefs = prefs.model_copy(deep=True)

        self._pages: list[SettingsPage] = [
            GeneralPage(registry, self),
            ScreenPage(screens, self),
            MusicPage(secret_store, http, env_key, self),
            NewsPage(self),
            Aoe2Page(self),
        ]
        for page in self._pages:
            page.load(self._prefs)
        self._build_ui()
        self.show_section(section)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(CONTENT_SPACING)
        body = QHBoxLayout()
        body.setSpacing(DIALOG_SPACING)

        self._sidebar = QListWidget(self)
        self._sidebar.setFixedWidth(SIDEBAR_WIDTH)
        self._sidebar.setCursor(Qt.CursorShape.PointingHandCursor)
        self._stack = QStackedWidget(self)
        for page in self._pages:
            self._sidebar.addItem(page.title)
            self._stack.addWidget(page)
        self._sidebar.currentRowChanged.connect(self._stack.setCurrentIndex)
        body.addWidget(self._sidebar)
        body.addWidget(self._stack, 1)
        root.addLayout(body, 1)

        self._error_label = QLabel("", self)
        self._error_label.setProperty("role", "muted")
        self._error_label.setWordWrap(True)
        notice = QLabel(REBUILD_NOTICE, self)
        notice.setProperty("role", "muted")
        notice.setWordWrap(True)
        root.addWidget(self._error_label)
        root.addWidget(notice)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        for standard, text in (
            (QDialogButtonBox.StandardButton.Save, "Guardar"),
            (QDialogButtonBox.StandardButton.Cancel, "Cancelar"),
        ):
            button = buttons.button(standard)
            if isinstance(button, QPushButton):
                button.setText(text)
                button.setCursor(Qt.CursorShape.PointingHandCursor)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def page(self, section: str) -> SettingsPage:
        """Devuelve la página de una sección."""
        return next(page for page in self._pages if page.section == section)

    def current_section(self) -> str:
        """Sección visible ahora."""
        return self._pages[self._stack.currentIndex()].section

    def show_section(self, section: str) -> None:
        """Selecciona una sección por nombre; una desconocida abre General."""
        sections = [page.section for page in self._pages]
        row = sections.index(section) if section in sections else 0
        self._sidebar.setCurrentRow(row)
        self._stack.setCurrentIndex(row)

    def save(self) -> None:
        """Valida, escribe la copia de trabajo y guarda lo que va fuera de prefs.json."""
        for index, page in enumerate(self._pages):
            error = page.validation_error()
            if error is not None:
                self.show_section(page.section)
                self._sidebar.setCurrentRow(index)
                self._error_label.setText(error)
                return
        for page in self._pages:
            page.apply(self._prefs)
        try:
            for page in self._pages:
                page.commit()
        except Exception as error:  # el llavero o el registro pueden fallar por política
            self._error_label.setText(f"No se pudo guardar: {error}")
            return
        self.accept()

    @property
    def edited_prefs(self) -> Prefs:
        """La copia de trabajo, con lo que el usuario dejó al guardar."""
        return self._prefs


def copy_prefs_into(target: Prefs, source: Prefs) -> None:
    """Copia las secciones de ``source`` sobre ``target`` sin cambiar el objeto.

    Los widgets guardan una referencia al ``Prefs`` vivo y ``persist_prefs`` lo
    serializa, así que hay que mutarlo en lugar de sustituirlo.
    """
    for field in type(target).model_fields:
        setattr(target, field, getattr(source, field).model_copy(deep=True))
