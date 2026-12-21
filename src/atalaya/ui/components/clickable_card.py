"""Superficie pulsable común a las tarjetas que abren un enlace."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QWidget

from ..theme.sheets import CardSurface, clickable_card_sheet
from ..theme.tokens import SPACE_SM

CARD_PADDING = SPACE_SM


class ClickableCard(QFrame):
    """Tarjeta con fondo, borde y los cuatro estados de interacción.

    Existe para que las noticias, la destacada, las partidas y los resultados de
    música no puedan divergir: cada una controla su contenido y su acción, pero
    el aspecto y los estados salen de aquí.
    """

    def __init__(
        self,
        object_name: str,
        surface: CardSurface | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName(object_name)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(clickable_card_sheet(object_name, surface or CardSurface()))

    def apply_surface(self, surface: CardSurface) -> None:
        """Repinta la tarjeta con otra superficie, por ejemplo al ser vigilada."""
        self.setStyleSheet(clickable_card_sheet(self.objectName(), surface))

    def activate(self) -> None:
        """Abre el destino de la tarjeta. Las subclases lo sobrescriben."""

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Activa la tarjeta con el botón principal del ratón."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.activate()
            event.accept()
            return
        super().mouseReleaseEvent(event)


def passthrough(widget: QWidget) -> None:
    """Hace que un widget interior deje pasar el ratón a la tarjeta."""
    widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
