"""Búsqueda de vídeos de música en YouTube."""

from collections import OrderedDict

import httpx

from .api import clean_api_key, parse_items, request_json, thumbnail_url
from .models import VideoResult

SEARCH_RESOURCE = "search"


def _parse_item(item: object) -> VideoResult | None:
    """Convierte un elemento de ``search.list`` en un ``VideoResult``.

    El identificador viene en ``item.id.videoId`` aquí, mientras que en
    ``videos.list`` viene en ``item.id``; por eso el parseo no es el compartido.
    """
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
        thumbnail_url=thumbnail_url(snippet),
    )


def _parse_response(payload: object) -> list[VideoResult]:
    results: list[VideoResult] = []
    for item in parse_items(payload):
        result = _parse_item(item)
        if result is not None:
            results.append(result)
    return results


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
        self._api_key = clean_api_key(api_key)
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
        }
        if self._music_only:
            params["videoCategoryId"] = 10

        payload = request_json(self._http, SEARCH_RESOURCE, params, self._api_key)
        return _parse_response(payload)
