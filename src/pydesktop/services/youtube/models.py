"""Modelos pydantic del servicio de YouTube."""

import html

from pydantic import BaseModel, ConfigDict, field_validator


class VideoResult(BaseModel):
    """Resultado normalizado de un vídeo de YouTube."""

    model_config = ConfigDict(frozen=True)

    video_id: str
    title: str
    channel: str
    thumbnail_url: str | None

    @field_validator("title")
    @classmethod
    def _unescape_title(cls, value: str) -> str:
        return html.unescape(value)

    @property
    def watch_url(self) -> str:
        """Devuelve la URL pública del vídeo."""
        return f"https://www.youtube.com/watch?v={self.video_id}"
