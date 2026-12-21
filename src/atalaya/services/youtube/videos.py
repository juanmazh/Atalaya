"""Metadatos de vídeos de YouTube a partir de sus identificadores."""

from collections.abc import Sequence

import httpx

from .api import clean_api_key, parse_items, request_json, video_from_item
from .models import VideoResult

VIDEOS_RESOURCE = "videos"
# La API acepta como mucho 50 identificadores por petición y cobra una unidad por
# llamada, así que trocear es lo que mantiene el coste en una unidad por cada 50.
BATCH_SIZE = 50


def chunk_video_ids(video_ids: Sequence[str], size: int = BATCH_SIZE) -> list[tuple[str, ...]]:
    """Trocea los identificadores en lotes del tamaño indicado, en orden."""
    return [tuple(video_ids[start : start + size]) for start in range(0, len(video_ids), size)]


class YouTubeVideosClient:
    """Resuelve identificadores de YouTube a vídeos con sus metadatos."""

    def __init__(self, http: httpx.Client, api_key: str | None) -> None:
        self._http = http
        self._api_key = clean_api_key(api_key)

    def videos(self, video_ids: Sequence[str]) -> dict[str, VideoResult]:
        """Devuelve los vídeos pedidos indexados por identificador.

        Los identificadores que YouTube no devuelve no aparecen en el resultado, y
        eso no es un error: son vídeos borrados o privados. Los lotes se piden en
        el orden en que llegan los identificadores, así que el primero es el que
        se está reproduciendo.
        """
        if not video_ids:
            return {}

        found: dict[str, VideoResult] = {}
        for batch in chunk_video_ids(video_ids):
            found.update(self._request(batch))
        return found

    def _request(self, batch: tuple[str, ...]) -> dict[str, VideoResult]:
        payload = request_json(
            self._http,
            VIDEOS_RESOURCE,
            {"part": "snippet", "id": ",".join(batch)},
            self._api_key,
        )
        videos: dict[str, VideoResult] = {}
        for item in parse_items(payload):
            video = video_from_item(item)
            if video is not None:
                videos[video.video_id] = video
        return videos
