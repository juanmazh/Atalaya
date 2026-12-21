"""Pruebas del cliente de metadatos de vídeos de YouTube."""

import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from pydesktop.services.youtube.api import MissingApiKeyError, QuotaExceededError, YouTubeError
from pydesktop.services.youtube.models import VideoResult
from pydesktop.services.youtube.videos import YouTubeVideosClient, chunk_video_ids

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "youtube_videos_sample.json"
API_KEY = "test-key"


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


def test_parse_real_videos_fixture() -> None:
    """Parsea la captura real y normaliza las entidades HTML del título."""
    payload = copy.deepcopy(_fixture_payload())
    payload["items"] = payload["items"][:2]
    payload["items"][0]["snippet"]["title"] = "Caf&#233; &amp; m&#250;sica"

    with _mock_client(payload) as http:
        videos = YouTubeVideosClient(http, API_KEY).videos(["n61ULEU7CO0", "rFZHOHl-L8A"])

    assert videos["n61ULEU7CO0"] == VideoResult(
        video_id="n61ULEU7CO0",
        title="Café & música",
        channel="Lofi Girl",
        thumbnail_url="https://i.ytimg.com/vi/n61ULEU7CO0/mqdefault.jpg",
    )
    assert set(videos) == {"n61ULEU7CO0", "rFZHOHl-L8A"}


def test_videos_requests_snippet_with_the_given_ids() -> None:
    """Pide ``part=snippet`` con los identificadores de un solo lote."""
    calls: list[httpx.Request] = []
    with _mock_client({"items": []}, calls=calls) as http:
        YouTubeVideosClient(http, API_KEY).videos(["uno", "dos"])

    request = calls[0]
    assert request.url.params["part"] == "snippet"
    assert request.url.params["id"] == "uno,dos"
    assert request.url.params["key"] == API_KEY
    assert "videoCategoryId" not in request.url.params


def test_ids_are_chunked_in_batches_of_fifty() -> None:
    """Los lotes van de 50 en 50 y en el orden en que llegan los ids."""
    video_ids = [f"id{index}" for index in range(120)]

    assert [len(batch) for batch in chunk_video_ids(video_ids)] == [50, 50, 20]
    assert chunk_video_ids(video_ids)[0][:2] == ("id0", "id1")
    assert chunk_video_ids(video_ids)[-1][0] == "id100"
    assert [len(batch) for batch in chunk_video_ids([f"id{i}" for i in range(37)])] == [37]
    assert chunk_video_ids([]) == []


def test_videos_splits_long_lists_into_several_requests() -> None:
    """Cien veinte ids salen en tres peticiones, sin repetir ni perder ninguno."""
    calls: list[httpx.Request] = []
    with _mock_client({"items": []}, calls=calls) as http:
        result = YouTubeVideosClient(http, API_KEY).videos([f"id{index}" for index in range(120)])

    assert [len(call.url.params["id"].split(",")) for call in calls] == [50, 50, 20]
    assert calls[0].url.params["id"].split(",")[:2] == ["id0", "id1"]
    assert result == {}


def test_empty_id_list_makes_no_request() -> None:
    """Sin identificadores no se llama a la API, ni con key ni sin ella."""
    calls: list[httpx.Request] = []
    with _mock_client({"items": []}, calls=calls) as http:
        assert YouTubeVideosClient(http, None).videos([]) == {}

    assert calls == []


def test_missing_videos_keeps_the_ones_youtube_returned() -> None:
    """Un vídeo que YouTube no devuelve solo se queda sin metadatos."""
    payload = copy.deepcopy(_fixture_payload())
    payload["items"] = payload["items"][:1]
    calls: list[httpx.Request] = []

    with _mock_client(payload, calls=calls) as http:
        videos = YouTubeVideosClient(http, API_KEY).videos(["n61ULEU7CO0", "noExiste"])

    assert list(videos) == ["n61ULEU7CO0"]
    assert calls[0].url.params["id"] == "n61ULEU7CO0,noExiste"


def test_empty_response_returns_empty_mapping() -> None:
    """Devuelve un diccionario vacío cuando no hay elementos."""
    with _mock_client({"items": []}) as http:
        assert YouTubeVideosClient(http, API_KEY).videos(["n61ULEU7CO0"]) == {}


def test_missing_api_key_raises_before_request() -> None:
    """Lanza MissingApiKeyError sin hacer ninguna petición."""
    calls: list[httpx.Request] = []
    with _mock_client({"items": []}, calls=calls) as http, pytest.raises(MissingApiKeyError):
        YouTubeVideosClient(http, None).videos(["n61ULEU7CO0"])

    assert calls == []


def test_quota_exceeded_response_raises_quota_error() -> None:
    """Distingue el cuerpo de cuota agotado de un HTTP genérico."""
    payload = {"error": {"errors": [{"reason": "quotaExceeded"}]}}
    with _mock_client(payload, status_code=403) as http, pytest.raises(QuotaExceededError):
        YouTubeVideosClient(http, API_KEY).videos(["n61ULEU7CO0"])


def test_other_http_error_raises_youtube_error() -> None:
    """Convierte otros códigos HTTP en YouTubeError."""
    with _mock_client({"error": {}}, status_code=500) as http, pytest.raises(YouTubeError):
        YouTubeVideosClient(http, API_KEY).videos(["n61ULEU7CO0"])
