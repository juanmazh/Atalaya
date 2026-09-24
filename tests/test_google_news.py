"""Pruebas del proveedor RSS de Google News."""

import hashlib
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from pydesktop.config import Topic
from pydesktop.services.news.google_news import (
    GoogleNewsProvider,
    NewsError,
    build_search_url,
    parse_feed,
)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "google_news_sample.xml"


def _topic(lang: str = "es") -> Topic:
    return Topic(
        id="real-jaen",
        name="Real Jaén",
        query='"Real Jaén"',
        lang=lang,
        color="#3DDC97",
        enabled=True,
    )


def test_parse_real_google_news_fixture() -> None:
    """Parsea el fixture real, limpia la fuente y conserva fecha e id."""
    items = parse_feed(FIXTURE_PATH.read_text(encoding="utf-8"), "real-jaen")

    assert len(items) == 5
    assert items[0].title == "Noche de locura y épica para el Real Jaén en La Victoria (2-1)"
    assert items[0].source == "Hora Jaén"
    assert items[0].published.tzinfo is not None
    assert items[0].published.utcoffset().total_seconds() == 0
    assert items[0].id == hashlib.sha1(items[0].url.encode("utf-8")).hexdigest()


def test_build_search_url_uses_locale_and_encodes_query() -> None:
    """Construye las URLs para español e inglés con la edad máxima."""
    for lang, expected in (
        ("es", {"hl": "es", "gl": "ES", "ceid": "ES:es"}),
        ("en", {"hl": "en-US", "gl": "US", "ceid": "US:en"}),
    ):
        url = build_search_url(_topic(lang), 7)
        query = parse_qs(urlparse(url).query)

        assert query["q"] == ['"Real Jaén" when:7d']
        for key, value in expected.items():
            assert query[key] == [value]


def test_google_news_provider_fetches_fixture_without_network() -> None:
    """Usa el cliente inyectado y devuelve el fixture real parseado."""
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, text=FIXTURE_PATH.read_text(encoding="utf-8"))

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        items = GoogleNewsProvider(http).fetch(_topic(), 7)

    assert len(items) == 5
    assert len(calls) == 1
    assert calls[0].url.params["q"] == '"Real Jaén" when:7d'


def test_empty_feed_returns_empty_list() -> None:
    """Un feed sin items produce una lista vacía."""
    assert parse_feed("<rss><channel></channel></rss>", "empty") == []


def test_google_news_http_error_raises_news_error() -> None:
    """Convierte un error HTTP en NewsError."""
    with (
        httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(503))) as http,
        pytest.raises(NewsError),
    ):
        GoogleNewsProvider(http).fetch(_topic(), 7)
