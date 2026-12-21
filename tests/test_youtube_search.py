"""Pruebas del cliente de búsqueda de YouTube."""

import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from pydesktop.services.youtube.api import (
    MissingApiKeyError,
    QuotaExceededError,
    YouTubeError,
)
from pydesktop.services.youtube.models import VideoResult
from pydesktop.services.youtube.search import YouTubeSearchClient

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "youtube_search_sample.json"


def _fixture_payload() -> dict[str, Any]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def _mock_client(
    payload: object,
    *,
    status_code: int = 200,
    calls: list[httpx.Request] | None = None,
) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        return httpx.Response(status_code, json=payload)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_parse_real_youtube_fixture() -> None:
    """Parsea el fixture real y normaliza entidades HTML del título."""
    payload = copy.deepcopy(_fixture_payload())
    payload["items"] = payload["items"][:2]
    payload["items"][0]["snippet"]["title"] = "Caf&#233; &amp; m&#250;sica"

    with _mock_client(payload) as http:
        results = YouTubeSearchClient(http, "test-key", max_results=2).search("lofi")

    assert len(results) == 2
    assert results[0] == VideoResult(
        video_id="n61ULEU7CO0",
        title="Café & música",
        channel="Lofi Girl",
        thumbnail_url="https://i.ytimg.com/vi/n61ULEU7CO0/mqdefault.jpg",
    )
    assert results[0].watch_url == "https://www.youtube.com/watch?v=n61ULEU7CO0"


def test_search_builds_expected_request_parameters() -> None:
    """Envía los parámetros de búsqueda acordados y respeta music_only."""
    calls: list[httpx.Request] = []
    with _mock_client({"items": []}, calls=calls) as http:
        client = YouTubeSearchClient(
            http,
            "test-key",
            max_results=7,
            music_only=False,
        )
        client.search("  Jazz  ")

    request = calls[0]
    assert request.url.params["part"] == "snippet"
    assert request.url.params["type"] == "video"
    assert request.url.params["videoEmbeddable"] == "true"
    assert request.url.params["maxResults"] == "7"
    assert request.url.params["q"] == "Jazz"
    assert request.url.params["key"] == "test-key"
    assert "videoCategoryId" not in request.url.params


def test_search_uses_lru_cache_for_normalized_queries() -> None:
    """Evita una segunda petición para consultas equivalentes."""
    calls: list[httpx.Request] = []
    with _mock_client(_fixture_payload(), calls=calls) as http:
        client = YouTubeSearchClient(http, "test-key")
        first = client.search("  LoFi Hip Hop ")
        second = client.search("lofi hip hop")

    assert len(calls) == 1
    assert first == second


def test_empty_response_returns_empty_list() -> None:
    """Devuelve una lista vacía cuando YouTube no encuentra vídeos."""
    with _mock_client({"items": []}) as http:
        results = YouTubeSearchClient(http, "test-key").search("lofi")

    assert results == []


def test_empty_query_does_not_require_api_key_or_request() -> None:
    """No llama a la API ni exige key para una consulta vacía."""
    calls: list[httpx.Request] = []
    with _mock_client({"items": []}, calls=calls) as http:
        results = YouTubeSearchClient(http, None).search("   ")

    assert results == []
    assert calls == []


def test_missing_api_key_raises_before_request() -> None:
    """Lanza MissingApiKeyError sin hacer ninguna petición."""
    calls: list[httpx.Request] = []
    with _mock_client({"items": []}, calls=calls) as http, pytest.raises(MissingApiKeyError):
        YouTubeSearchClient(http, None).search("lofi")

    assert calls == []


def test_quota_exceeded_response_raises_quota_error() -> None:
    """Distingue el cuerpo de cuota agotado de un HTTP genérico."""
    payload = {"error": {"errors": [{"reason": "quotaExceeded"}]}}
    with _mock_client(payload, status_code=403) as http, pytest.raises(QuotaExceededError):
        YouTubeSearchClient(http, "test-key").search("lofi")


def test_other_http_error_raises_youtube_error() -> None:
    """Convierte otros códigos HTTP en YouTubeError."""
    with _mock_client({"error": {}}, status_code=500) as http, pytest.raises(YouTubeError):
        YouTubeSearchClient(http, "test-key").search("lofi")
