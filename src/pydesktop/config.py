"""Configuración y preferencias persistentes de PyDesktop."""

import json
import logging
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from .core.paths import config_dir

LOGGER = logging.getLogger(__name__)
PREFS_FILENAME = "prefs.json"


class UiPrefs(BaseModel):
    """Preferencias generales de interfaz."""

    screen_index: int | None = None
    ui_scale: float = 1.0


class MusicPrefs(BaseModel):
    """Preferencias del reproductor de música."""

    music_category_only: bool = True
    max_results: int = 15
    volume: int = 60
    autoplay_radio: bool = True


class Topic(BaseModel):
    """Tema de noticias."""

    id: str
    name: str
    query: str
    lang: Literal["es", "en"]
    color: Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")]
    enabled: bool


def _default_topics() -> list[Topic]:
    return [
        Topic(
            id="real-jaen",
            name="Real Jaén",
            query='"Real Jaén"',
            lang="es",
            color="#3DDC97",
            enabled=True,
        ),
        Topic(
            id="ia",
            name="IA",
            query='"inteligencia artificial" OR "IA generativa"',
            lang="es",
            color="#7C9CFF",
            enabled=True,
        ),
        Topic(
            id="informatica",
            name="Informática",
            query="informática OR programación OR ciberseguridad",
            lang="es",
            color="#4FD1E8",
            enabled=True,
        ),
        Topic(
            id="aoe",
            name="Age of Empires",
            query='"Age of Empires" OR AoE2',
            lang="en",
            color="#F5B84C",
            enabled=True,
        ),
    ]


class NewsPrefs(BaseModel):
    """Preferencias del agregador de noticias."""

    refresh_minutes: int = 10
    max_items: int = 60
    max_age_days: int = 7
    featured_rotation_seconds: int = 12
    topics: list[Topic] = Field(default_factory=_default_topics)


def _default_watch_profile_ids() -> list[int]:
    return [3810018, 25193605]


class Aoe2Prefs(BaseModel):
    """Preferencias del widget de Age of Empires 2.

    ``country_filter`` es el ámbito de la clasificación vigilada: ``None`` para la
    mundial y un código ISO en minúsculas para la de un país. Es un ``str`` y no un
    ``Literal`` a propósito: un valor desconocido escrito a mano en ``prefs.json``
    debe arrancar en Global, no invalidar el archivo entero.
    """

    leaderboard_id: str = "rm_1v1"
    top_n: int = 250
    language: str = "es"
    leaderboard_refresh_minutes: int = 15
    country_filter: str | None = None
    watch_profile_ids: list[int] = Field(default_factory=_default_watch_profile_ids)


class Prefs(BaseModel):
    """Conjunto completo de preferencias de PyDesktop."""

    ui: UiPrefs = Field(default_factory=UiPrefs)
    music: MusicPrefs = Field(default_factory=MusicPrefs)
    news: NewsPrefs = Field(default_factory=NewsPrefs)
    aoe2: Aoe2Prefs = Field(default_factory=Aoe2Prefs)


class Settings(BaseSettings):
    """Ajustes cargados desde el entorno y el archivo .env."""

    model_config = SettingsConfigDict(
        env_prefix="PYDESKTOP_",
        env_file=".env",
        env_file_encoding="utf-8",
    )

    youtube_api_key: str | None = None


def _resolve_prefs_path(path: Path | None) -> Path:
    return path if path is not None else config_dir() / PREFS_FILENAME


def load_prefs(path: Path | None = None) -> Prefs:
    """Carga las preferencias y recupera valores ausentes o corruptos."""
    prefs_path = _resolve_prefs_path(path)
    if not prefs_path.exists():
        prefs = Prefs()
        save_prefs(prefs, prefs_path)
        return prefs

    try:
        raw_prefs = json.loads(prefs_path.read_text(encoding="utf-8"))
        return Prefs.model_validate(raw_prefs)
    except (json.JSONDecodeError, ValidationError):
        backup_path = prefs_path.with_name(f"{prefs_path.name}.bak")
        prefs_path.replace(backup_path)
        LOGGER.warning("Preferencias corruptas; se guardó una copia en %s", backup_path)
        return Prefs()


def save_prefs(prefs: Prefs, path: Path | None = None) -> None:
    """Guarda las preferencias mediante un reemplazo atómico."""
    prefs_path = _resolve_prefs_path(path)
    prefs_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = prefs_path.with_name(f"{prefs_path.name}.tmp")
    temporary_path.write_text(f"{prefs.model_dump_json(indent=2)}\n", encoding="utf-8")
    temporary_path.replace(prefs_path)
