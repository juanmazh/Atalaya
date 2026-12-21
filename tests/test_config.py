"""Pruebas de configuración y preferencias de Atalaya."""

import json
import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from atalaya.config import Prefs, Topic, load_prefs, save_prefs
from atalaya.services.aoe2.client import SPAIN_COUNTRY


def test_load_prefs_creates_defaults(tmp_prefs_path: Path) -> None:
    """Crea el archivo con los valores por defecto si no existe."""
    prefs = load_prefs(tmp_prefs_path)

    expected = Prefs()
    expected.ui.first_run_done = False
    assert tmp_prefs_path.exists()
    assert prefs == expected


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


def test_aoe2_country_filter_defaults_to_global(tmp_prefs_path: Path) -> None:
    """Un archivo sin la clave arranca en el ámbito mundial."""
    assert load_prefs(tmp_prefs_path).aoe2.country_filter is None


def test_aoe2_country_filter_round_trip(tmp_prefs_path: Path) -> None:
    """El ámbito elegido se conserva al guardar y al volver a cargar."""
    prefs = load_prefs(tmp_prefs_path)
    prefs.aoe2.country_filter = SPAIN_COUNTRY
    save_prefs(prefs, tmp_prefs_path)

    assert load_prefs(tmp_prefs_path).aoe2.country_filter == SPAIN_COUNTRY

    prefs.aoe2.country_filter = None
    save_prefs(prefs, tmp_prefs_path)

    assert load_prefs(tmp_prefs_path).aoe2.country_filter is None


def test_aoe2_country_filter_keeps_other_prefs_when_unknown(
    tmp_prefs_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Un valor desconocido no invalida el resto de las preferencias.

    Con un ``Literal`` el archivo entero no validaría, ``load_prefs`` lo renombraría
    a ``.bak`` y se perderían el resto de ajustes.
    """
    prefs = load_prefs(tmp_prefs_path)
    prefs.aoe2.country_filter = "fr"
    prefs.ui.ui_scale = 1.15
    save_prefs(prefs, tmp_prefs_path)

    with caplog.at_level(logging.WARNING):
        loaded = load_prefs(tmp_prefs_path)

    assert loaded.aoe2.country_filter == "fr"
    assert loaded.ui.ui_scale == 1.15
    assert "Preferencias corruptas" not in caplog.text


def test_music_autoplay_radio_defaults_to_enabled(tmp_prefs_path: Path) -> None:
    """La radio automática viene activada para un archivo recién creado."""
    assert load_prefs(tmp_prefs_path).music.autoplay_radio is True


def test_music_autoplay_radio_round_trip(tmp_prefs_path: Path) -> None:
    """El interruptor se conserva al guardar y al volver a cargar."""
    prefs = load_prefs(tmp_prefs_path)
    prefs.music.autoplay_radio = False
    save_prefs(prefs, tmp_prefs_path)

    assert load_prefs(tmp_prefs_path).music.autoplay_radio is False

    prefs.music.autoplay_radio = True
    save_prefs(prefs, tmp_prefs_path)

    assert load_prefs(tmp_prefs_path).music.autoplay_radio is True


def test_music_autoplay_radio_defaults_when_the_key_is_absent(
    tmp_prefs_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Un prefs.json anterior a esta opción arranca con la radio activada.

    El valor por defecto de pydantic cubre el archivo entero: con un campo
    opcional o con un tipo raro, ``load_prefs`` lo renombraría a ``.bak`` y se
    perderían el volumen y los temas de noticias.
    """
    raw = json.loads(load_prefs(tmp_prefs_path).model_dump_json(indent=2))
    del raw["music"]["autoplay_radio"]
    tmp_prefs_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    assert "autoplay_radio" not in tmp_prefs_path.read_text(encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        loaded = load_prefs(tmp_prefs_path)

    assert loaded.music.autoplay_radio is True
    assert loaded.music.volume == 60
    assert loaded.news.topics
    assert "Preferencias corruptas" not in caplog.text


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


def test_existing_prefs_without_first_run_flag_skip_the_wizard(tmp_prefs_path: Path) -> None:
    """Un prefs.json anterior al asistente no vuelve a mostrarlo."""
    raw = json.loads(Prefs().model_dump_json())
    del raw["ui"]["first_run_done"]
    del raw["modules"]
    tmp_prefs_path.write_text(json.dumps(raw), encoding="utf-8")

    prefs = load_prefs(tmp_prefs_path)

    assert prefs.ui.first_run_done is True
    assert prefs.modules.enabled() == ("music", "news", "aoe2")


def test_new_prefs_start_the_wizard(tmp_prefs_path: Path) -> None:
    """Un archivo nuevo se guarda con el asistente pendiente."""
    load_prefs(tmp_prefs_path)

    assert load_prefs(tmp_prefs_path).ui.first_run_done is False


def test_default_prefs_are_neutral() -> None:
    """Los valores por defecto no llevan gustos personales."""
    prefs = Prefs()

    assert prefs.aoe2.watch_profile_ids == []
    assert "real-jaen" not in {topic.id for topic in prefs.news.topics}


def test_modules_enabled_keep_column_order() -> None:
    """Los módulos activos salen en el orden de las columnas."""
    prefs = Prefs()
    prefs.modules.news = False

    assert prefs.modules.enabled() == ("music", "aoe2")
