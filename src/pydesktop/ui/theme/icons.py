"""Carga de iconos SVG para las tarjetas de PyDesktop."""

from importlib.resources import files

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def load_icon(name: str, color: str, size: int = 20, device_pixel_ratio: float = 1.0) -> QPixmap:
    """Carga un icono SVG coloreado y lo escala para pantallas HiDPI."""
    resource = files("pydesktop.ui.theme").joinpath("icons", f"{name}.svg")
    if not resource.is_file():
        raise FileNotFoundError(f"No existe el icono SVG: {resource}")

    svg = resource.read_text(encoding="utf-8").replace("currentColor", color)
    pixel_size = round(size * device_pixel_ratio)
    pixmap = QPixmap(pixel_size, pixel_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(device_pixel_ratio)
    return pixmap


def icon_for(name: str, color: str, size: int = 20, device_pixel_ratio: float = 1.0) -> QIcon:
    """Carga un icono SVG coloreado como QIcon."""
    return QIcon(load_icon(name, color, size, device_pixel_ratio))
