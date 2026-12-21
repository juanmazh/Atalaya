"""Constructores de hojas de estilo para los widgets con color por instancia.

Qt no interpola una dynamic property dentro de un valor de color: la property
solo elige entre reglas ya escritas. Por eso un componente que necesita el color
de un tema, de un jugador, o su estado de "vigilado" no puede vivir en la hoja
global y tiene que recibir su cadena de aquí.

Regla del proyecto: ninguna clase escribe QSS en un f-string. Todo pasa por este
módulo, y todo valor sale de ``tokens.py``. Es la única excepción permitida a la
regla de no escribir estados a mano.
"""

from dataclasses import dataclass

from .tokens import (
    BORDER_FOCUS,
    BORDER_STRONG,
    BORDER_SUBTLE,
    BORDER_WIDTH,
    COLORS,
    RADIUS,
    SURFACE_PRESSED,
    with_alpha,
)

HOVER_BACKGROUND = COLORS["surface_alt"]
PRESSED_BACKGROUND = SURFACE_PRESSED
FILL_ALPHA = 0.2


@dataclass(frozen=True)
class CardSurface:
    """Colores y grosor con los que se pinta una superficie pulsable."""

    background: str = COLORS["surface"]
    border: str = BORDER_SUBTLE
    border_hover: str = BORDER_STRONG
    border_pressed: str = BORDER_FOCUS
    radius: int = RADIUS
    border_width: int = BORDER_WIDTH


def clickable_card_sheet(object_name: str, surface: CardSurface) -> str:
    """Devuelve la hoja de una superficie pulsable con sus cuatro estados.

    Los selectores llevan ``#objectName`` a propósito. Un selector por tipo
    ("QFrame:hover") también alcanza a los hijos y, en una tarjeta con etiquetas,
    las pintaría; el id los deja fuera. El ancho de borde se mantiene en todos
    los estados porque, si variara, el modelo de caja de Qt reduciría la caja de
    contenido y el control daría un salto de 1 px al pulsarse.
    """
    selector = f"QWidget#{object_name}"
    return (
        f"{selector} {{"
        f" background-color: {surface.background};"
        f" border: {surface.border_width}px solid {surface.border};"
        f" border-radius: {surface.radius}px;"
        f" }}"
        f"{selector}:hover {{"
        f" background-color: {HOVER_BACKGROUND};"
        f" border-color: {surface.border_hover};"
        f" }}"
        f"{selector}:focus {{"
        f" border-color: {surface.border_pressed};"
        f" }}"
        f"{selector}:pressed {{"
        f" background-color: {PRESSED_BACKGROUND};"
        f" border-color: {surface.border_pressed};"
        f" }}"
    )


def watchable_card_sheet(
    object_name: str,
    surface: CardSurface,
    *,
    watched: bool,
    watch_color: str,
) -> str:
    """Como ``clickable_card_sheet`` pero marca las partidas vigiladas.

    Las partidas vigiladas se distinguen con un borde de acento de un pixel más
    grueso. Que el ancho cambie entre vigilada y normal es intencionado: el
    estado tiene que leerse de un vistazo a un metro, y la caja varía un pixel
    solo al construirse la tarjeta, nunca después.
    """
    return clickable_card_sheet(
        object_name,
        CardSurface(
            background=surface.background,
            border=BORDER_FOCUS if watched else surface.border,
            border_hover=watch_color if watched else surface.border_hover,
            border_pressed=surface.border_pressed,
            radius=surface.radius,
            border_width=surface.border_width + 1 if watched else surface.border_width,
        ),
    )


def fill_sheet(object_name: str, color: str, *, alpha: float | None = None) -> str:
    """Devuelve la hoja de un relleno del color indicado, opaco o translúcido."""
    value = color if alpha is None else with_alpha(color, alpha)
    return f"QWidget#{object_name} {{ background-color: {value}; }}"


def dot_sheet(object_name: str, color: str, size: int) -> str:
    """Devuelve la hoja de un punto redondo del color indicado."""
    return f"QWidget#{object_name} {{ background-color: {color}; border-radius: {size // 2}px; }}"


def color_button_sheet(object_name: str, color: str, size: int, *, label_color: str) -> str:
    """Devuelve la hoja de un botón circular que muestra un color de la paleta.

    El botón pintado necesita su propio objectName: un ``QPushButton`` a secas
    lo alcanzaría también la hoja global y le pisaría el fondo.
    """
    selector = f"QPushButton#{object_name}"
    return (
        f"{selector} {{"
        f" background-color: {color};"
        f" border: {BORDER_WIDTH}px solid {BORDER_SUBTLE};"
        f" border-radius: {size // 2}px;"
        f" color: {label_color};"
        f" }}"
        f"{selector}:hover {{ border-color: {BORDER_STRONG}; }}"
        f"{selector}:pressed {{ border-color: {BORDER_STRONG}; }}"
        f"{selector}:focus {{ border-color: {BORDER_FOCUS}; }}"
        f"{selector}:checked {{ border: {BORDER_WIDTH + 1}px solid {BORDER_FOCUS}; }}"
    )


def chip_sheet(accent: str) -> str:
    """Devuelve la hoja de un chip con el color del tema al que pertenece.

    El chip mantiene el ``padding`` de la hoja global y solo cambia el borde, de
    modo que un chip con color no se ve más alto ni más bajo que uno sin él.
    """
    return (
        f"QPushButton#Chip {{ border-color: {accent}; }}"
        f"QPushButton#Chip:hover {{ border-color: {accent}; }}"
        f"QPushButton#Chip:checked {{ border: {BORDER_WIDTH + 1}px solid {accent}; }}"
    )


def card_header_sheet(object_name: str, accent: str, *, tint_alpha: float) -> str:
    """Devuelve la hoja de la franja de cabecera con el color de identidad.

    Solo se redondean las dos esquinas superiores: las inferiores las redondea
    la tarjeta, y si la cabecera las redondeara también, el radio se vería
    duplicado en la unión.
    """
    radius = RADIUS - BORDER_WIDTH
    return (
        f"QWidget#{object_name} {{"
        f" background-color: {with_alpha(accent, tint_alpha)};"
        f" border-top-left-radius: {radius}px;"
        f" border-top-right-radius: {radius}px;"
        f" }}"
    )
