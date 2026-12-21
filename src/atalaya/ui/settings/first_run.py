"""Asistente de primer arranque."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QScreen
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget, QWizard, QWizardPage

from ...config import Prefs
from ...core.secrets import SecretStore
from ..theme.tokens import SPACE_XS
from .pages import GeneralPage, MusicPage, ScreenPage, SettingsPage

if TYPE_CHECKING:
    import httpx

WIZARD_WIDTH = 90 * SPACE_XS
WIZARD_HEIGHT = 70 * SPACE_XS
BUTTON_TEXTS = {
    QWizard.WizardButton.NextButton: "Siguiente",
    QWizard.WizardButton.BackButton: "Atrás",
    QWizard.WizardButton.FinishButton: "Empezar",
    QWizard.WizardButton.CancelButton: "Saltar",
}


class _PageWrapper(QWizardPage):
    """Envuelve una página de Ajustes en un paso del asistente."""

    def __init__(self, page: SettingsPage, subtitle: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle(page.title)
        self.setSubTitle(subtitle)
        self.settings_page = page
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(page)

    def validatePage(self) -> bool:
        """No deja avanzar con un formulario inválido."""
        return self.settings_page.validation_error() is None


class FirstRunWizard(QWizard):
    """Módulos, pantalla (si hay varias) y clave de YouTube (si hay Música)."""

    def __init__(
        self,
        prefs: Prefs,
        *,
        http: httpx.Client,
        secret_store: SecretStore | None,
        env_key: str | None,
        screens: Callable[[], list[QScreen]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Bienvenido a Atalaya")
        self.setWizardStyle(QWizard.WizardStyle.ClassicStyle)
        self.resize(WIZARD_WIDTH, WIZARD_HEIGHT)
        self._prefs = prefs.model_copy(deep=True)
        self._general = GeneralPage(None, show_autostart=False)
        self._screen = ScreenPage(screens)
        self._music = MusicPage(secret_store, http, env_key)
        for page in (self._general, self._screen, self._music):
            page.load(self._prefs)

        self._general_id = self.addPage(
            _PageWrapper(self._general, "¿Qué quieres ver en tu pantalla?")
        )
        self._has_many_screens = len(screens()) > 1
        if self._has_many_screens:
            self.addPage(_PageWrapper(self._screen, "¿En qué pantalla se abre Atalaya?"))
        self._music_id = self.addPage(
            _PageWrapper(self._music, "Opcional: pon tu clave para buscar canciones.")
        )
        for which, text in BUTTON_TEXTS.items():
            self.setButtonText(which, text)
            button = self.button(which)
            if isinstance(button, QPushButton):
                button.setCursor(Qt.CursorShape.PointingHandCursor)

    def nextId(self) -> int:
        """Salta el paso de la clave si Música está apagada."""
        following = super().nextId()
        if following == self._music_id and not self._general.module_check("music").isChecked():
            return -1
        return following

    def result_prefs(self) -> Prefs:
        """Aplica los pasos a la copia y la devuelve con el asistente marcado."""
        self._general.apply(self._prefs)
        if self._has_many_screens:
            self._screen.apply(self._prefs)
        self._music.apply(self._prefs)
        self._prefs.ui.first_run_done = True
        return self._prefs

    def commit_secrets(self) -> None:
        """Guarda la clave si el usuario llegó a escribirla."""
        if self._music.key_input.text().strip():
            self._music.commit()
