"""Construcción del tema visual de PyDesktop."""

from importlib.resources import files
from string import Template

from .tokens import (
    BORDER_FOCUS,
    BORDER_STRONG,
    BORDER_SUBTLE,
    BORDER_WIDTH,
    COLORS,
    CONTROL_LARGE,
    CONTROL_TINT,
    FOCUS_WIDTH,
    FONT_FAMILY,
    FONT_SIZES,
    RADIUS,
    RADIUS_SMALL,
    SCROLLBAR_HANDLE_MIN_HEIGHT,
    SCROLLBAR_MARGIN,
    SCROLLBAR_WIDTH,
    SLIDER_GROOVE_HEIGHT,
    SLIDER_HANDLE_SIZE,
    SPACE_2XS,
    SPACE_MD,
    SPACE_SM,
    SPACE_XL,
    SPACE_XS,
    SPLITTER_THICKNESS,
    SURFACE_PRESSED,
    TAB_UNDERLINE_WIDTH,
)

LOGICAL_DPI = 96
POINTS_PER_INCH = 72
MIN_FONT_SIZE_PX = 1


def _scaled_font_size(name: str, ui_scale: float) -> str:
    """Devuelve el token de tipografía en puntos, que es como los mide Qt.

    Los tokens están en píxeles porque así se lee el tema, pero una fuente
    expresada en píxeles solo tiene ``pixelSize`` y su ``pointSize`` vale -1.
    Convertir a puntos mantiene el tamaño visual y da una fuente válida.
    """
    pixels = max(MIN_FONT_SIZE_PX, round(FONT_SIZES[name] * ui_scale))
    return f"{round(pixels * POINTS_PER_INCH / LOGICAL_DPI, 2)}pt"


def _min_height(control: int, *, padding: int = SPACE_XS, border: int = BORDER_WIDTH) -> int:
    """Convierte un alto de token en la caja de contenido que espera el QSS.

    El modelo de caja de Qt es ``content + padding + border``, así que el
    ``min-height`` de la hoja no es el alto final. Escribir el token tal cual en
    la plantilla daría botones más altos de lo previsto, y el número que sale
    aquí no se explica solo, de ahí el helper.
    """
    return control - 2 * padding - 2 * border


def _centered_offset(outer: int, inner: int) -> int:
    """Devuelve el margen negativo que centra ``inner`` sobre ``outer``."""
    return -((outer - inner) // 2)


def build_stylesheet(ui_scale: float = 1.0) -> str:
    """Genera la hoja de estilos global a partir de los tokens."""
    template = files("pydesktop.ui.theme").joinpath("style.qss.tmpl").read_text(encoding="utf-8")
    return Template(template).substitute(
        bg=COLORS["bg"],
        surface=COLORS["surface"],
        surface_alt=COLORS["surface_alt"],
        border=BORDER_SUBTLE,
        text=COLORS["text"],
        text_muted=COLORS["text_muted"],
        accent=COLORS["accent"],
        success=COLORS["success"],
        warning=COLORS["warning"],
        danger=COLORS["danger"],
        border_subtle=BORDER_SUBTLE,
        border_strong=BORDER_STRONG,
        border_focus=BORDER_FOCUS,
        surface_pressed=SURFACE_PRESSED,
        control_tint=CONTROL_TINT,
        font_family=FONT_FAMILY,
        font_size_caption=_scaled_font_size("caption", ui_scale),
        font_size_body=_scaled_font_size("body", ui_scale),
        font_size_title=_scaled_font_size("title", ui_scale),
        font_size_heading=_scaled_font_size("heading", ui_scale),
        font_size_display=_scaled_font_size("display", ui_scale),
        radius=RADIUS,
        radius_small=RADIUS_SMALL,
        border_width=BORDER_WIDTH,
        focus_width=FOCUS_WIDTH,
        spacing=SPACE_XS,
        spacing_2xs=SPACE_2XS,
        spacing_sm=SPACE_SM,
        spacing_md=SPACE_MD,
        spacing_xl=SPACE_XL,
        control_min_height=_min_height(CONTROL_LARGE, border=FOCUS_WIDTH),
        splitter_thickness=SPLITTER_THICKNESS,
        scrollbar_width=SCROLLBAR_WIDTH,
        scrollbar_margin=SCROLLBAR_MARGIN,
        scrollbar_min_height=SCROLLBAR_HANDLE_MIN_HEIGHT,
        slider_groove_height=SLIDER_GROOVE_HEIGHT,
        slider_groove_radius=SLIDER_GROOVE_HEIGHT // 2,
        slider_handle_size=SLIDER_HANDLE_SIZE,
        slider_handle_radius=SLIDER_HANDLE_SIZE // 2,
        slider_handle_margin=_centered_offset(SLIDER_HANDLE_SIZE, SLIDER_GROOVE_HEIGHT),
        tab_underline_width=TAB_UNDERLINE_WIDTH,
    )
