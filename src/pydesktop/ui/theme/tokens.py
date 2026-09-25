"""Tokens visuales únicos de PyDesktop."""

MAX_ALPHA = 255

COLORS = {
    "bg": "#141826",
    "surface": "#1C2233",
    "surface_alt": "#262E44",
    "border": "#343E5A",
    "text": "#E8ECF6",
    "text_muted": "#A3ACC6",
    "accent": "#8FA8FF",
    "success": "#7FD8A6",
    "warning": "#F5C26B",
    "danger": "#FF8A8A",
}
WIDGET_ACCENTS = {"music": "#F28FB0", "news": "#8FA8FF", "aoe2": "#F5C26B"}
TOPIC_PALETTE = ["#7C9CFF", "#3DDC97", "#F5B84C", "#FF6B9A", "#4FD1E8", "#B28DFF"]
FONT_FAMILY = '"Segoe UI Variable Display", "Segoe UI", "Inter", sans-serif'
FONT_SIZES = {"caption": 13, "body": 15, "title": 18, "heading": 22, "display": 34}
RADIUS = 14
SPACING = 8


def with_alpha(hex_color: str, alpha: float) -> str:
    """Convierte un color hexadecimal en una cadena rgba de Qt."""
    raw_color = hex_color.removeprefix("#")
    red = int(raw_color[0:2], 16)
    green = int(raw_color[2:4], 16)
    blue = int(raw_color[4:6], 16)
    clamped_alpha = min(1.0, max(0.0, alpha))
    alpha_value = round(clamped_alpha * MAX_ALPHA)
    return f"rgba({red}, {green}, {blue}, {alpha_value})"
