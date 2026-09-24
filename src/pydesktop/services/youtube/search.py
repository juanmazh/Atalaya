"""Búsqueda de vídeos de música en YouTube."""

from collections import OrderedDict
from collections.abc import Mapping
from typing import Any

import httpx

from .models import VideoResult

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"


class YouTubeError(Exception):
    """Error legible del servicio de YouTube."""


class MissingApiKeyError(YouTubeError):
    """Falta la API key necesaria para buscar vídeos."""


class QuotaExceededError(YouTubeError):
    """La cuota de la API de YouTube se ha agotado."""


def _thumbnail_url(snippet: Mapping[str, Any]) -> str | None:
    thumbnails = snippet.get("thumbnails")
    if not isinstance(thumbnails, dict):
        return None
    for size in ("medium", "default"):
        thumbnail = thumbnails.get(size)
        if not isinstance(thumbnail, dict):
            continue
        url = thumbnail.get("url")
        if isinstance(url, str):
            return url
    return None


def _parse_item(item: object) -> VideoResult | None:
    if not isinstance(item, dict):
        return None
    video_data = item.get("id")
    snippet = item.get("snippet")
    if not isinstance(video_data, dict) or not isinstance(snippet, dict):
        return None

    video_id = video_data.get("videoId")
    title = snippet.get("title")
    channel = snippet.get("channelTitle")
    if not all(isinstance(value, str) for value in (video_id, title, channel)):
        return None

    return VideoResult(
        video_id=video_id,
        title=title,
        channel=channel,
        thumbnail_url=_thumbnail_url(snippet),
    )


def _parse_response(payload: object) -> list[VideoResult]:
    if not isinstance(payload, dict):
        raise YouTubeError("YouTube devolvió una respuesta inválida")
    items = payload.get("items")
    if items is None:
        return []
    if not isinstance(items, list):
        raise YouTubeError("YouTube devolvió una lista de vídeos inválida")

    results: list[VideoResult] = []
    for item in items:
        result = _parse_item(item)
        if result is not None:
            results.append(result)
    return results


def _quota_exceeded(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    error = payload.get("error")
    if not isinstance(error, dict):
        return False
    errors = error.get("errors")
    if isinstance(errors, list) and any(
        isinstance(detail, dict) and detail.get("reason") == "quotaExceeded" for detail in errors
    ):
        return True
    return error.get("reason") == "quotaExceeded"


class YouTubeSearchClient:
    """Busca vídeos de YouTube con caché LRU y errores tipados."""

    def __init__(
        self,
        http: httpx.Client,
        api_key: str | None,
        *,
        max_results: int = 15,
        music_only: bool = True,
        cache_size: int = 20,
    ) -> None:
        self._http = http
        self._api_key = api_key.strip() if api_key else None
        self._max_results = max_results
        self._music_only = music_only
        self._cache_size = cache_size
        self._cache: OrderedDict[str, tuple[VideoResult, ...]] = OrderedDict()

    def search(self, query: str) -> list[VideoResult]:
        """Busca vídeos y devuelve resultados normalizados."""
        cleaned_query = query.strip()
        normalized_query = cleaned_query.casefold()
        if not normalized_query:
            return []

        cached = self._cache.get(normalized_query)
        if cached is not None:
            self._cache.move_to_end(normalized_query)
            return list(cached)
        if not self._api_key:
            raise MissingApiKeyError("Añade PYDESKTOP_YOUTUBE_API_KEY a tu .env")

        results = tuple(self._request(cleaned_query))
        if self._cache_size > 0:
            self._cache[normalized_query] = results
            self._cache.move_to_end(normalized_query)
            while len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        return list(results)

    def _request(self, query: str) -> list[VideoResult]:
        params: dict[str, str | int] = {
            "part": "snippet",
            "type": "video",
            "videoEmbeddable": "true",
            "maxResults": self._max_results,
            "q": query,
            "key": self._api_key or "",
        }
        if self._music_only:
            params["videoCategoryId"] = 10

        try:
            response = self._http.get(SEARCH_URL, params=params)
        except httpx.RequestError as error:
            raise YouTubeError("No se pudo contactar con YouTube") from error

        payload: object = None
        if response.status_code == 403:
            try:
                payload = response.json()
            except ValueError:
                payload = None
            if _quota_exceeded(payload):
                raise QuotaExceededError("La cuota de la API de YouTube se ha agotado")
        if not response.is_success:
            raise YouTubeError(f"YouTube devolvió un error HTTP {response.status_code}")
        try:
            payload = response.json()
        except ValueError as error:
            raise YouTubeError("YouTube devolvió una respuesta inválida") from error
        return _parse_response(payload)
