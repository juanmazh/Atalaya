"""Proveedor de noticias RSS de Google News."""

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

import feedparser
import httpx

from ...config import Topic
from .models import NewsItem

BASE_URL = "https://news.google.com/rss/search"
LOCALES = {
    "es": {"hl": "es", "gl": "ES", "ceid": "ES:es"},
    "en": {"hl": "en-US", "gl": "US", "ceid": "US:en"},
}


class NewsError(Exception):
    """Error legible del proveedor de noticias."""


def build_search_url(topic: Topic, max_age_days: int) -> str:
    """Construye la URL RSS de un tema y su ventana de edad."""
    query = f"{topic.query} when:{max_age_days}d"
    params = {"q": query, **LOCALES[topic.lang]}
    return f"{BASE_URL}?{urlencode(params)}"


def _source_title(entry: Mapping[str, Any]) -> str | None:
    source = entry.get("source")
    if not isinstance(source, Mapping):
        return None
    title = source.get("title")
    return title if isinstance(title, str) and title else None


def _published_at(entry: Mapping[str, Any]) -> datetime | None:
    published = entry.get("published_parsed")
    if not published or len(published) < 6:
        return None
    try:
        return datetime(*published[:6], tzinfo=UTC)
    except (TypeError, ValueError):
        return None


def parse_feed(xml: str, topic_id: str) -> list[NewsItem]:
    """Convierte un feed RSS en noticias normalizadas."""
    parsed = feedparser.parse(xml)
    items: list[NewsItem] = []
    for entry in parsed.entries:
        link = entry.get("link")
        title = entry.get("title")
        if not isinstance(link, str) or not link or not isinstance(title, str):
            continue
        published = _published_at(entry)
        if published is None:
            continue

        source = _source_title(entry)
        if source is not None:
            suffix = f" - {source}"
            if title.endswith(suffix):
                title = title[: -len(suffix)]

        items.append(
            NewsItem(
                id=hashlib.sha1(link.encode("utf-8")).hexdigest(),
                title=title,
                source=source,
                url=link,
                published=published,
                topic_id=topic_id,
            )
        )
    return items


class GoogleNewsProvider:
    """Descarga feeds RSS de Google News mediante un cliente HTTP compartido."""

    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    def fetch(self, topic: Topic, max_age_days: int) -> list[NewsItem]:
        """Descarga y parsea las noticias de un tema."""
        url = build_search_url(topic, max_age_days)
        try:
            response = self._http.get(url)
        except httpx.RequestError as error:
            raise NewsError("No se pudo contactar con Google News") from error
        if not response.is_success:
            raise NewsError(f"Google News devolvió un error HTTP {response.status_code}")
        return parse_feed(response.text, topic.id)
