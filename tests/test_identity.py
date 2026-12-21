"""Pruebas del icono y la identidad de la aplicación."""

import struct
import tomllib
from importlib.resources import files
from pathlib import Path

from PySide6.QtSvg import QSvgRenderer

from atalaya.core import identity

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_ICO_SIZES = {16, 24, 32, 48, 64, 128, 256}


def _ico_sizes(data: bytes) -> set[int]:
    _, kind, count = struct.unpack_from("<HHH", data)
    assert kind == 1
    sizes = set()
    for index in range(count):
        width = data[6 + 16 * index]
        sizes.add(width or 256)
    return sizes


def test_ico_has_every_size_windows_asks_for() -> None:
    data = files("atalaya.assets").joinpath("atalaya.ico").read_bytes()
    assert _ico_sizes(data) >= REQUIRED_ICO_SIZES


def test_svg_icon_is_valid(qapp) -> None:
    svg = files("atalaya.assets").joinpath("atalaya.svg")
    assert QSvgRenderer(str(svg)).isValid()


def test_icon_path_points_to_an_existing_file() -> None:
    assert identity.icon_path().is_file()


def test_version_matches_pyproject() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert identity.app_version() == pyproject["project"]["version"]


def test_windows_app_id_is_a_no_op_elsewhere(monkeypatch) -> None:
    monkeypatch.setattr(identity.sys, "platform", "linux")
    identity.set_windows_app_id()
