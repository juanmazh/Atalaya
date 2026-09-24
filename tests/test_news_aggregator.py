"""Pruebas del agregador multitema de noticias."""

from datetime import UTC, datetime, timedelta

from pydesktop.config import Topic
from pydesktop.services.news.aggregator import NewsAggregator
from pydesktop.services.news.google_news import NewsError
from pydesktop.services.news.models import NewsItem


class _FakeProvider:
    def __init__(self, results: dict[str, list[NewsItem] | Exception]) -> None:
        self.results = results
        self.requested_topics: list[str] = []

    def fetch(self, topic: Topic, max_age_days: int) -> list[NewsItem]:
        self.requested_topics.append(topic.id)
        result = self.results[topic.id]
        if isinstance(result, Exception):
            raise result
        return result


def _topic(topic_id: str, *, enabled: bool = True) -> Topic:
    return Topic(
        id=topic_id,
        name=topic_id,
        query=topic_id,
        lang="es",
        color="#7C9CFF",
        enabled=enabled,
    )


def _item(
    item_id: str,
    title: str,
    topic_id: str,
    published: datetime,
) -> NewsItem:
    url = f"https://example.com/{item_id}"
    return NewsItem(
        id=item_id,
        title=title,
        source="Fuente",
        url=url,
        published=published,
        topic_id=topic_id,
    )


def test_aggregator_deduplicates_orders_limits_and_isolates_errors() -> None:
    """Combina temas, deduplica, ordena, recorta y registra errores."""
    now = datetime(2026, 9, 24, tzinfo=UTC)
    first_topic = _topic("first")
    disabled_topic = _topic("disabled", enabled=False)
    duplicate_topic = _topic("duplicate")
    failing_topic = _topic("failing")
    old = _item("old", "Noticia antigua", "first", now - timedelta(days=3))
    tree = _item("tree", "Árbol", "first", now - timedelta(days=1))
    duplicate = _item("duplicate", "arbol", "duplicate", now - timedelta(days=2))
    newest = _item("newest", "Noticia nueva", "duplicate", now)
    provider = _FakeProvider(
        {
            "first": [old, tree],
            "duplicate": [duplicate, newest],
            "failing": NewsError("fallo del tema"),
        }
    )

    batch = NewsAggregator(provider, max_items=2, max_workers=2).fetch_all(
        [first_topic, disabled_topic, duplicate_topic, failing_topic], 7
    )

    assert [item.title for item in batch.items] == ["Noticia nueva", "Árbol"]
    assert batch.items[1].id == "tree"
    assert batch.errors == {"failing": "fallo del tema"}
    assert "disabled" not in provider.requested_topics
    assert batch.fetched_at.tzinfo is not None


def test_aggregator_returns_empty_batch_when_all_topics_disabled() -> None:
    """No llama al proveedor si no hay temas habilitados."""
    provider = _FakeProvider({})
    batch = NewsAggregator(provider).fetch_all([_topic("disabled", enabled=False)], 7)

    assert batch.items == []
    assert batch.errors == {}
    assert provider.requested_topics == []
