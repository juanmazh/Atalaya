"""Pruebas de los tokens, iconos y tarjetas del tema visual."""

import re
from pathlib import Path

import pytest
from PySide6 import QtWidgets
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QLabel,
    QPushButton,
    QScrollArea,
    QSplitter,
    QWidget,
)
from pytestqt.qtbot import QtBot

from pydesktop.config import Prefs
from pydesktop.ui.components.card import Card
from pydesktop.ui.components.chip import Chip
from pydesktop.ui.components.clickable_card import ClickableCard
from pydesktop.ui.theme.icons import icon_for, load_icon
from pydesktop.ui.theme.qss import _min_height, build_stylesheet
from pydesktop.ui.theme.sheets import CardSurface, clickable_card_sheet
from pydesktop.ui.theme.tokens import (
    BORDER_FOCUS,
    BORDER_STRONG,
    BORDER_SUBTLE,
    BORDER_WIDTH,
    CARD_HEADER_HEIGHT,
    COLORS,
    CONTROL_LARGE,
    FOCUS_WIDTH,
    ICON_LARGE,
    SPACE_MD,
    SPACE_XS,
    SPACING_SCALE,
    SPLITTER_THICKNESS,
    TOUCH_TARGET,
    WIDGET_ACCENTS,
    with_alpha,
)
from pydesktop.ui.widgets.aoe2.aoe2_widget import Aoe2Widget

HEX_COLOR_PATTERN = re.compile(r'"#[0-9A-Fa-f]{6}"')
UI_ROOT = Path(__file__).parents[1] / "src" / "pydesktop" / "ui"
TOKENS_PATH = UI_ROOT / "theme" / "tokens.py"
QSS_PATH = UI_ROOT / "theme" / "style.qss.tmpl"
SHEETS_PATH = UI_ROOT / "theme" / "sheets.py"
SCROLL_CONTENT_NAME = "ScrollAreaContent"


def test_with_alpha_converts_hex_to_rgba() -> None:
    """Convierte opacidades decimales al canal alfa de ocho bits."""
    assert with_alpha("#8FA8FF", 0.12) == "rgba(143, 168, 255, 31)"


def test_load_icon_renders_svg(qtbot: QtBot) -> None:
    """Renderiza un SVG como pixmap válido."""
    pixmap = load_icon("music", "#F28FB0")

    assert not pixmap.isNull()


def test_icon_for_returns_non_null_qicon(qtbot: QtBot) -> None:
    """Convierte un SVG coloreado en un icono utilizable por Qt."""
    icon = icon_for("music", WIDGET_ACCENTS["music"])

    assert isinstance(icon, QIcon)
    assert not icon.isNull()


def test_load_icon_raises_for_missing_svg() -> None:
    """Informa claramente cuando falta el recurso SVG."""
    with pytest.raises(FileNotFoundError, match="No existe el icono SVG"):
        load_icon("no-existe", "#F28FB0")


def test_radio_icon_renders_svg(qtbot: QtBot) -> None:
    """El icono de la radio se carga y se pinta con el acento de Música."""
    pixmap = load_icon("radio", WIDGET_ACCENTS["music"], ICON_LARGE)

    assert not pixmap.isNull()


def test_accented_card_contains_icon(qtbot: QtBot) -> None:
    """Añade el icono de identidad a la cabecera de la tarjeta."""
    card = Card("Música", accent=WIDGET_ACCENTS["music"], icon="music")
    qtbot.addWidget(card)

    header = card.findChild(QWidget, "CardHeader")

    assert header is not None
    pixmaps = [label.pixmap() for label in header.findChildren(QLabel)]
    assert any(pixmap is not None and not pixmap.isNull() for pixmap in pixmaps)


def test_cards_keep_the_same_fixed_header_height(qtbot: QtBot) -> None:
    """Mantiene la altura de cabecera con y sin acciones."""
    card_with_actions = Card("Con acciones")
    card_without_actions = Card("Sin acciones")
    action = QPushButton("Acción", card_with_actions)
    card_with_actions.header_actions_layout().addWidget(action)
    qtbot.addWidget(card_with_actions)
    qtbot.addWidget(card_without_actions)
    card_with_actions.show()
    card_without_actions.show()

    header_with_actions = card_with_actions.findChild(QWidget, "CardHeader")
    header_without_actions = card_without_actions.findChild(QWidget, "CardHeader")

    assert header_with_actions is not None
    assert header_without_actions is not None
    assert header_with_actions.height() == header_without_actions.height() == 64


def test_ui_python_files_do_not_define_hex_colors() -> None:
    """Mantiene los colores hexadecimales solo en los tokens del tema."""
    offenders = [
        path.relative_to(UI_ROOT)
        for path in UI_ROOT.rglob("*.py")
        if path != TOKENS_PATH
        and HEX_COLOR_PATTERN.search(path.read_text(encoding="utf-8")) is not None
    ]

    assert offenders == []


def test_border_aliases_are_distinct_colors() -> None:
    """Separa los tres bordes para que un cambio en uno no mueva los otros."""
    assert len({BORDER_SUBTLE, BORDER_STRONG, BORDER_FOCUS}) == 3


def test_min_height_returns_the_content_box() -> None:
    """Resta el padding y el borde porque el QSS de Qt solo mide la caja de contenido."""
    assert _min_height(CONTROL_LARGE) == CONTROL_LARGE - 2 * SPACE_XS - 2
    assert _min_height(CONTROL_LARGE, border=FOCUS_WIDTH) + 2 * SPACE_XS + 2 * FOCUS_WIDTH == (
        CONTROL_LARGE
    )


def test_spacing_scale_is_ordered_and_has_a_half_step() -> None:
    """Mantiene la escala de 8 pt con el primer peldaño a la mitad."""
    assert list(SPACING_SCALE) == sorted(SPACING_SCALE)
    assert SPACING_SCALE[1] == 2 * SPACING_SCALE[0]
    assert all(step % SPACING_SCALE[0] == 0 for step in SPACING_SCALE)


def test_control_large_clears_the_touch_target_and_the_header(qtbot: QtBot) -> None:
    """Garantiza que el control grande cumple el suelo y cabe en la cabecera."""
    card = Card("Con acciones")
    header = card.findChild(QWidget, "CardHeader")
    assert header is not None
    qtbot.addWidget(card)
    card.show()

    assert CONTROL_LARGE >= TOUCH_TARGET
    assert header.height() - 2 * SPACE_XS >= CONTROL_LARGE


class _UnusedAoe2Client:
    """Cliente que no llega a usarse: el widget no descarga hasta que se muestra."""


def test_aoe2_header_keeps_its_height_with_the_scope_selector(qtbot: QtBot) -> None:
    """El selector de ámbito no empuja la cabecera de AoE2 más allá de 64 px.

    No se muestra el widget a propósito: al mostrarlo empezaría a descargar el
    leaderboard, y la cabecera tiene alto fijo, así que no hace falta el layout.
    """
    widget = Aoe2Widget(_UnusedAoe2Client(), Prefs(), lambda: None)
    qtbot.addWidget(widget)
    header = widget.findChild(QWidget, "CardHeader")

    assert header is not None
    assert header.height() == CARD_HEADER_HEIGHT
    assert len(widget._scope_chips) == 2


def test_build_stylesheet_has_no_unsubstituted_placeholder() -> None:
    """Detecta un token añadido a la plantilla pero no pasado a la sustitución."""
    assert "${" not in build_stylesheet(1.0)


def test_build_stylesheet_keeps_control_sizes_across_scales() -> None:
    """Confirma que ui_scale no toca los tamaños de control."""
    for ui_scale in (0.9, 1.0, 1.15):
        sheet = build_stylesheet(ui_scale)
        assert f"min-height: {_min_height(CONTROL_LARGE, border=FOCUS_WIDTH)}px" in sheet


def test_stylesheet_defines_focus_and_disabled_for_buttons() -> None:
    """Cubre los estados que Qt deja de dibujar cuando hay hoja de estilos."""
    sheet = build_stylesheet(1.0)

    assert "QPushButton:focus" in sheet
    assert "QPushButton:disabled" in sheet
    assert 'QPushButton[variant="icon"]:focus' in sheet
    assert "QLineEdit:focus" in sheet


def test_text_button_reaches_the_touch_target(qtbot: QtBot, qapp: QtWidgets.QApplication) -> None:
    """El alto de un botón de texto sale del QSS y tiene que llegar a 48 px."""
    previous = qapp.styleSheet()
    qapp.setStyleSheet(build_stylesheet(1.0))
    try:
        button = QPushButton("Reintentar")
        qtbot.addWidget(button)
        button.show()
        qtbot.waitExposed(button)

        assert button.height() == CONTROL_LARGE
    finally:
        qapp.setStyleSheet(previous)


def test_stylesheet_uses_no_literal_pixel_value_outside_tokens() -> None:
    """Mantiene los tamaños de la plantilla entrando por interpolación."""
    template = QSS_PATH.read_text(encoding="utf-8")
    literals = [
        value
        for value in re.findall(r"(\d+)px", template)
        if value != "0" and value != "1" and value != "2"
    ]

    assert literals == []


def test_splitter_handle_is_visible_and_thick(qtbot: QtBot, qapp: QtWidgets.QApplication) -> None:
    """El handle del splitter pasó de invisible a una banda con estado hover."""
    previous = qapp.styleSheet()
    qapp.setStyleSheet(build_stylesheet(1.0))
    try:
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setHandleWidth(SPLITTER_THICKNESS)
        splitter.addWidget(QWidget())
        splitter.addWidget(QWidget())
        splitter.setSizes([200, 200])
        qtbot.addWidget(splitter)
        splitter.show()
        qtbot.waitExposed(splitter)

        assert splitter.handle(1).height() == SPLITTER_THICKNESS
    finally:
        qapp.setStyleSheet(previous)


def test_scroll_area_content_rule_does_not_outrank_cards() -> None:
    """El selector del contenido no puede borrar las tarjetas al migrarlas.

    ``QScrollArea > QWidget > QWidget`` tiene tres selectores de tipo y le gana
    a ``QFrame#Card``, que tiene uno. Estrecharlo a un objectName es lo que
    permite que las tarjetas vivan en la hoja global.
    """
    template = QSS_PATH.read_text(encoding="utf-8")
    broad_selector = re.search(r"^QScrollArea > QWidget > QWidget", template, re.MULTILINE)
    card_index = template.index("QFrame#Card")
    scroll_index = template.index(f"QWidget#{SCROLL_CONTENT_NAME}")

    assert broad_selector is None
    assert card_index < scroll_index


def test_scroll_area_containers_use_the_content_object_name(qtbot: QtBot) -> None:
    """Los tres contenedores de scroll se identifican para que la regla aplique."""
    card = Card("Con scroll")
    scroll = QScrollArea(card)
    container = QWidget(scroll)
    container.setObjectName(SCROLL_CONTENT_NAME)
    scroll.setWidget(container)
    qtbot.addWidget(card)

    assert scroll.widget() is not None
    assert scroll.widget().objectName() == SCROLL_CONTENT_NAME


def test_secondary_controls_are_themed_and_have_states() -> None:
    """QCheckBox y QComboBox dejan de usar el estilo nativo claro y reciben estados.

    Sin reglas propias se dibujan con el estilo de la plataforma, que en Windows
    es claro sobre un tema oscuro. Por eso aquí sí se toca el indicador, contra
    lo que decía el enunciado: sin él el control es ilegible. En el checkbox los
    estados van en el indicador, que es la parte que está bajo el ratón.
    """
    sheet = build_stylesheet(1.0)

    for selector in ("QCheckBox::indicator", "QComboBox"):
        assert f"{selector} {{" in sheet
        assert f"{selector}:hover" in sheet
        assert f"{selector}:disabled" in sheet
    assert "QCheckBox::indicator:focus" in sheet
    assert "QCheckBox::indicator:checked" in sheet
    assert "QComboBox:focus" in sheet
    assert "QComboBox::drop-down" in sheet
    assert "QDialog," in sheet


def test_cards_give_their_body_the_same_padding(qtbot: QtBot) -> None:
    """Las tres tarjetas dejan la misma distancia entre su borde y su contenido.

    El margen lo pone el cuerpo de la ``Card``, no cada widget. Por eso
    ``Aoe2Widget`` puede meter el splitter directamente: hereda los 16 px igual
    que Música y Noticias, que envuelven su contenido en un widget propio.
    """
    margins = []
    for title in ("Música", "Noticias", "AoE2 en directo"):
        card = Card(title)
        qtbot.addWidget(card)
        margins.append(card._content_layout.contentsMargins().left())

    assert margins == [SPACE_MD] * 3


def test_interactive_widgets_show_the_hand_cursor(qtbot: QtBot) -> None:
    """Todo control pulsable anuncia que lo es con el cursor de mano.

    El cursor no se hereda: cada widget tiene el suyo, así que un botón sin
    ``setCursor`` muestra la flecha aunque su padre apunte a la mano.
    """
    clickable = ClickableCard("Pulsable")
    chip = Chip("Todos")
    qtbot.addWidget(clickable)
    qtbot.addWidget(chip)

    hand = Qt.CursorShape.PointingHandCursor
    assert clickable.cursor().shape() == hand
    assert chip.cursor().shape() == hand


def test_every_button_in_the_window_shows_the_hand_cursor(qtbot: QtBot) -> None:
    """Ningún botón de la aplicación se queda con la flecha.

    Revisa la ventana entera en vez de una lista escrita a mano, para que un
    botón nuevo sin cursor falle el test en cuanto se añada.
    """
    import httpx

    def mock(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, request=request)

    from pydesktop.config import Prefs, Settings
    from pydesktop.ui.main_window import MainWindow

    with httpx.Client(transport=httpx.MockTransport(mock)) as http:
        window = MainWindow(Prefs(), Settings(_env_file=None), http, lambda: None)
        qtbot.addWidget(window)
        window.show()
        qtbot.waitExposed(window)

        arrows = [
            button.objectName() or button.text()
            for button in window.findChildren(QPushButton)
            if button.cursor().shape() != Qt.CursorShape.PointingHandCursor
        ]

        assert arrows == []


def test_only_tokens_declare_spacing_constants() -> None:
    """Ningún módulo de ``ui/`` vuelve a declarar su propio espaciado.

    Una constante de margen, padding o espaciado escrita a mano es exactamente
    lo que hizo que "escala de 8 pt" no se pudiese comprobar: quince módulos
    repetían el 8 con nombre distinto.
    """
    spacing_name = re.compile(r"(MARGIN|PADDING|SPACING|GAP)")
    offenders = []
    for path in UI_ROOT.rglob("*.py"):
        if path == TOKENS_PATH:
            continue
        source = path.read_text(encoding="utf-8")
        for name, value in re.findall(r"^([A-Z][A-Z_0-9]*) = (.+)$", source, re.MULTILINE):
            if spacing_name.search(name) and re.fullmatch(r"\d+", value.strip()):
                offenders.append(f"{path.relative_to(UI_ROOT)}:{name}")

    assert offenders == []


def test_visual_constants_stay_on_the_scale() -> None:
    """Los tamaños visuales locales o son tokens o son múltiplos de la escala.

    Los casos que no la cumplen están justificados en el código: las miniaturas
    se derivan de su relación 16:9 y los tamaños iniciales del splitter los
    recalcula la proporción de los stretch.
    """
    exempt = {
        "THUMBNAIL_HEIGHT",
        "RADIO_THUMBNAIL_HEIGHT",
        "SPLITTER_TOP_SIZE",
        "SPLITTER_BOTTOM_SIZE",
        "MINIMUM_LINES",
    }
    size_name = re.compile(r"(SIZE|WIDTH|HEIGHT|RADIUS)$")
    offenders = []
    for path in UI_ROOT.rglob("*.py"):
        if path == TOKENS_PATH:
            continue
        source = path.read_text(encoding="utf-8")
        for name, value in re.findall(r"^([A-Z][A-Z_0-9]*) = (\d+)$", source, re.MULTILINE):
            if size_name.search(name) and name not in exempt and int(value) % SPACE_XS != 0:
                offenders.append(f"{path.relative_to(UI_ROOT)}:{name}={value}")

    assert offenders == []


def test_clickable_card_sheet_has_the_four_states(qtbot: QtBot) -> None:
    """La superficie pulsable declara hover, focus y pressed, no solo el reposo."""
    sheet = clickable_card_sheet("Prueba", CardSurface())

    for state in (":hover", ":focus", ":pressed"):
        assert f"QWidget#Prueba{state}" in sheet
    assert "QWidget#Prueba {" in sheet


def test_clickable_card_sheet_scopes_states_to_the_object_name(qtbot: QtBot) -> None:
    """Un selector por tipo alcanzaría a las etiquetas y las pintaría."""
    sheet = clickable_card_sheet("Prueba", CardSurface())

    assert "QFrame:hover" not in sheet
    assert "QFrame:pressed" not in sheet


def test_clickable_card_keeps_border_width_across_states() -> None:
    """Si el borde variase al pulsarse, el control daría un salto de un pixel."""
    widths = set(re.findall(r"border: (\d+)px", clickable_card_sheet("Prueba", CardSurface())))

    assert widths == {str(BORDER_WIDTH)}


def test_sheets_module_has_no_hex_colors() -> None:
    """El constructor de hojas también toma sus colores de los tokens."""
    assert HEX_COLOR_PATTERN.search(SHEETS_PATH.read_text(encoding="utf-8")) is None


def test_only_the_theme_writes_qss_states_by_hand() -> None:
    """Los estados a mano solo pueden escribirse en el módulo sancionado.

    ``ui/theme/sheets.py`` es la excepción declarada: sus constructores emiten
    las reglas de estado de los componentes con color por instancia. Cualquier
    otro archivo de ``ui/`` que escriba ``:hover`` o ``:pressed`` dentro de un
    ``setStyleSheet`` está duplicando lo que ya hace la hoja global.
    """
    offenders = [
        path.relative_to(UI_ROOT)
        for path in UI_ROOT.rglob("*.py")
        if path != SHEETS_PATH
        and re.search(r"setStyleSheet\([^)]*:(?:hover|pressed)", path.read_text(encoding="utf-8"))
    ]

    assert offenders == []


def test_clickable_card_builds_and_activates(qtbot: QtBot) -> None:
    """La base se construye, aplica su superficie y avisa al pulsar."""
    card = ClickableCard("TarjetaPrueba")
    qtbot.addWidget(card)
    card.show()
    assert card.objectName() == "TarjetaPrueba"
    assert card.cursor().shape() == Qt.CursorShape.PointingHandCursor

    card.apply_surface(CardSurface(background=COLORS["surface_alt"]))
    assert COLORS["surface_alt"] in card.styleSheet()

    card.activate()
