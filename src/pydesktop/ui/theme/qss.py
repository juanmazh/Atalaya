"""Construcción del tema visual de PyDesktop."""

from importlib.resources import files
from string import Template

from .tokens import COLORS, FONT_FAMILY, FONT_SIZES, RADIUS, SPACING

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


def build_stylesheet(ui_scale: float = 1.0) -> str:
    """Genera la hoja de estilos global a partir de los tokens."""
    template = files("pydesktop.ui.theme").joinpath("style.qss.tmpl").read_text(encoding="utf-8")
    return Template(template).substitute(
        bg=COLORS["bg"],
        surface=COLORS["surface"],
        surface_alt=COLORS["surface_alt"],
        border=COLORS["border"],
        text=COLORS["text"],
        text_muted=COLORS["text_muted"],
        accent=COLORS["accent"],
        success=COLORS["success"],
        warning=COLORS["warning"],
        danger=COLORS["danger"],
        font_family=FONT_FAMILY,
        font_size_caption=_scaled_font_size("caption", ui_scale),
        font_size_body=_scaled_font_size("body", ui_scale),
        font_size_title=_scaled_font_size("title", ui_scale),
        font_size_heading=_scaled_font_size("heading", ui_scale),
        font_size_display=_scaled_font_size("display", ui_scale),
        radius=RADIUS,
        spacing=SPACING,
    )
