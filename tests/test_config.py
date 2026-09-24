"""Pruebas de configuración y preferencias de PyDesktop."""

import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from pydesktop.config import Prefs, Topic, load_prefs, save_prefs


def test_load_prefs_creates_defaults(tmp_prefs_path: Path) -> None:
    """Crea el archivo con los valores por defecto si no existe."""
    prefs = load_prefs(tmp_prefs_path)

    assert tmp_prefs_path.exists()
    assert prefs == Prefs()


def test_save_and_load_prefs_round_trip(tmp_prefs_path: Path) -> None:
    """Conserva las preferencias editadas al guardarlas y cargarlas."""
    prefs = Prefs()
    prefs.ui.screen_index = 1
    prefs.ui.ui_scale = 1.25
    prefs.music.volume = 42
    prefs.news.topics[0].enabled = False
    prefs.aoe2.watch_profile_ids.append(42)

    save_prefs(prefs, tmp_prefs_path)

    assert load_prefs(tmp_prefs_path) == prefs


def test_load_prefs_backs_up_corrupt_json(
    tmp_prefs_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Renueva el archivo corrupto y devuelve los valores por defecto."""
    tmp_prefs_path.write_text("{no es JSON", encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        prefs = load_prefs(tmp_prefs_path)

    backup_path = tmp_prefs_path.with_name(f"{tmp_prefs_path.name}.bak")
    assert backup_path.read_text(encoding="utf-8") == "{no es JSON"
    assert prefs == Prefs()
    assert "Preferencias corruptas" in caplog.text


def test_load_prefs_backs_up_validation_error(
    tmp_prefs_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Renueva las preferencias que no superen la validación."""
    invalid_prefs = Prefs().model_dump_json(indent=2).replace('"#3DDC97"', '"verde"', 1)
    tmp_prefs_path.write_text(invalid_prefs, encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        prefs = load_prefs(tmp_prefs_path)

    backup_path = tmp_prefs_path.with_name(f"{tmp_prefs_path.name}.bak")
    assert backup_path.read_text(encoding="utf-8") == invalid_prefs
    assert prefs == Prefs()
    assert "Preferencias corruptas" in caplog.text


def test_invalid_topic_color_raises_validation_error() -> None:
    """Rechaza colores que no tengan el formato hexadecimal completo."""
    with pytest.raises(ValidationError):
        Topic(
            id="ia",
            name="IA",
            query="inteligencia artificial",
            lang="es",
            color="no-es-un-color",
            enabled=True,
        )
