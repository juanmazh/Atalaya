"""Modelos del servicio de noticias."""

from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NewsItem(BaseModel):
    """Noticia normalizada de Google News."""

    model_config = ConfigDict(frozen=True)

    id: str
    title: str
    source: str | None
    url: str
    published: datetime
    topic_id: str


@dataclass(frozen=True, slots=True)
class NewsBatch:
    """Resultado de una consulta multitema."""

    items: list[NewsItem]
    errors: dict[str, str]
    fetched_at: datetime
