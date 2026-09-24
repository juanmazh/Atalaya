"""Construcción del tema visual de PyDesktop."""

from importlib.resources import files
from string import Template

from .tokens import COLORS, FONT_FAMILY, FONT_SIZES, RADIUS, SPACING


def _scaled_font_size(name: str, ui_scale: float) -> int:
    return round(FONT_SIZES[name] * ui_scale)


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
