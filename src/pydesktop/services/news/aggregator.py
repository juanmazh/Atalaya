"""Agregador multitema de noticias."""

import logging
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from ...config import Topic
from .google_news import GoogleNewsProvider
from .models import NewsBatch, NewsItem

LOGGER = logging.getLogger(__name__)


def _normalize_title(title: str) -> str:
    decomposed = unicodedata.normalize("NFKD", title).casefold()
    without_accents = "".join(
        character for character in decomposed if not unicodedata.combining(character)
    )
    cleaned = "".join(
        character if character.isalnum() or character.isspace() else " "
        for character in without_accents
    )
    return " ".join(cleaned.split())


class NewsAggregator:
    """Descarga varios temas en paralelo y los normaliza en un lote."""

    def __init__(
        self,
        provider: GoogleNewsProvider,
        *,
        max_items: int = 60,
        max_workers: int = 4,
    ) -> None:
        self._provider = provider
        self._max_items = max_items
        self._max_workers = max_workers

    def fetch_all(self, topics: list[Topic], max_age_days: int) -> NewsBatch:
        """Descarga los temas habilitados y deduplica sus resultados."""
        enabled_topics = [topic for topic in topics if topic.enabled]
        results_by_topic: dict[str, list[NewsItem]] = {}
        errors: dict[str, str] = {}

        with ThreadPoolExecutor(max_workers=self._max_workers) as executor:
            futures = {
                executor.submit(self._provider.fetch, topic, max_age_days): topic
                for topic in enabled_topics
            }
            for future, topic in futures.items():
                try:
                    results_by_topic[topic.id] = future.result()
                except Exception as error:
                    errors[topic.id] = str(error)
                    LOGGER.warning("No se pudo descargar el tema %s: %s", topic.id, error)

        items: list[NewsItem] = []
        seen_titles: set[str] = set()
        for topic in enabled_topics:
            for item in results_by_topic.get(topic.id, []):
                normalized_title = _normalize_title(item.title)
                if normalized_title in seen_titles:
                    continue
                seen_titles.add(normalized_title)
                items.append(item)

        items.sort(key=lambda item: item.published, reverse=True)
        return NewsBatch(
            items=items[: self._max_items],
            errors=errors,
            fetched_at=datetime.now(UTC),
        )
