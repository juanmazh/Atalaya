"""Genera atalaya.ico (16-256 px), un PNG de 512 px y la cabecera del instalador.

Uso: uv run python scripts/build_icon.py

El .ico guarda cada tamaño como PNG, formato que Windows admite desde Vista. Se
dibuja con QtSvg para no añadir dependencias; el resultado se versiona en el repo.
"""

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ASSETS = Path(__file__).resolve().parents[1] / "src" / "atalaya" / "assets"
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
PNG_SIZE = 512
# Cabecera del instalador de Inno Setup, a cada escala de pantalla (100 %-250 %).
WIZARD_SIZES = (55, 69, 83, 110, 138)
PACKAGING = ASSETS.parents[2] / "packaging"


def render(renderer: QSvgRenderer, size: int, background=Qt.GlobalColor.transparent) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(background)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    return image


def render_png(renderer: QSvgRenderer, size: int) -> bytes:
    image = render(renderer, size)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data.data())


def build_ico(images: list[tuple[int, bytes]]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries = b""
    payload = b""
    for size, png in images:
        dimension = 0 if size >= 256 else size  # 0 significa 256 en el formato ICO
        entries += struct.pack(
            "<BBBBHHII", dimension, dimension, 0, 0, 1, 32, len(png), offset + len(payload)
        )
        payload += png
    return header + entries + payload


def main() -> int:
    QGuiApplication(sys.argv)
    renderer = QSvgRenderer(str(ASSETS / "atalaya.svg"))
    if not renderer.isValid():
        raise SystemExit("atalaya.svg no es un SVG válido")
    images = [(size, render_png(renderer, size)) for size in ICO_SIZES]
    (ASSETS / "atalaya.ico").write_bytes(build_ico(images))
    (ASSETS / "atalaya.png").write_bytes(render_png(renderer, PNG_SIZE))
    wizard_dir = PACKAGING / "wizard"
    wizard_dir.mkdir(exist_ok=True)
    for size in WIZARD_SIZES:
        image = render(renderer, size, Qt.GlobalColor.white)
        opaque = image.convertToFormat(QImage.Format.Format_RGB888)
        opaque.save(str(wizard_dir / f"small-{size}.bmp"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
