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

# El radio es una escala propia y no sigue la de espaciado: 14 no es múltiplo de
# 8 y forzarlo a 16 cambiaría la silueta de todas las tarjetas sin ganar nada.
RADIUS = 14
RADIUS_SMALL = 6

# Escala de espaciado de 8 pt. El primer peldaño es medio a propósito: la barra
# de acento y el margen vertical de las filas compactas piden media unidad.
SPACE_2XS = 4
SPACE_XS = 8
SPACE_SM = 12
SPACE_MD = 16
SPACE_LG = 24
SPACE_XL = 32
SPACING_SCALE = (SPACE_2XS, SPACE_XS, SPACE_SM, SPACE_MD, SPACE_LG, SPACE_XL)

# 48 cumple el suelo táctil de 44 y es el mayor tamaño de la escala que cabe en
# una cabecera de 64 px con SPACE_XS de margen vertical a cada lado. TOUCH_TARGET
# no se usa para dar tamaño, solo para que los tests tengan un suelo declarado.
TOUCH_TARGET = 44
CONTROL_SMALL = 32
CONTROL_MEDIUM = 40
CONTROL_LARGE = 48

# Iconos y puntos van en escala de 4 y no de 8: un icono de 24 px junto a un
# padding de 8 queda suelto, y un punto redondo no se alinea con una retícula de 8.
ICON_SMALL = 16
ICON_MEDIUM = 20
ICON_LARGE = 24
DOT_SMALL = 8
DOT_MEDIUM = 12
DOT_LARGE = 16

BORDER_WIDTH = 1
FOCUS_WIDTH = 2
ACCENT_BAR_WIDTH = 4
SPLITTER_THICKNESS = SPACE_XS
CARD_HEADER_HEIGHT = 8 * SPACE_XS
CONTROL_TINT_ALPHA = 0.12

# Piezas de la hoja global que también son tamaño y no deben quedar sueltas.
SCROLLBAR_WIDTH = SPACE_SM
SCROLLBAR_MARGIN = SPACE_2XS
SCROLLBAR_HANDLE_MIN_HEIGHT = SPACE_LG
SLIDER_GROOVE_HEIGHT = SPACE_2XS
SLIDER_HANDLE_SIZE = SPACE_MD
TAB_UNDERLINE_WIDTH = FOCUS_WIDTH


def with_alpha(hex_color: str, alpha: float) -> str:
    """Convierte un color hexadecimal en una cadena rgba de Qt."""
    raw_color = hex_color.removeprefix("#")
    red = int(raw_color[0:2], 16)
    green = int(raw_color[2:4], 16)
    blue = int(raw_color[4:6], 16)
    clamped_alpha = min(1.0, max(0.0, alpha))
    alpha_value = round(clamped_alpha * MAX_ALPHA)
    return f"rgba({red}, {green}, {blue}, {alpha_value})"


# Estos alias apuntan a colores que ya existen, pero se nombran aparte para que
# se vea qué papel juega cada uno. Si dos coincidieran hoy y mañana dejaran de
# coincidir, el cambio sería intencionado y no un accidente.
BORDER_SUBTLE = COLORS["border"]
BORDER_STRONG = COLORS["text_muted"]
BORDER_FOCUS = COLORS["accent"]
SURFACE_PRESSED = COLORS["surface"]
CONTROL_TINT = with_alpha(COLORS["accent"], CONTROL_TINT_ALPHA)
