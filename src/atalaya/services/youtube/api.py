"""Base compartida de los clientes de la YouTube Data API."""

from collections.abc import Mapping
from typing import Any

import httpx

from .models import VideoResult

API_BASE = "https://www.googleapis.com/youtube/v3"
QUOTA_ERROR_REASON = "quotaExceeded"
THUMBNAIL_SIZES = ("medium", "default")


MISSING_KEY_TEXT = "Añade tu clave de YouTube en Ajustes para buscar"


class YouTubeError(Exception):
    """Error legible del servicio de YouTube."""


class MissingApiKeyError(YouTubeError):
    """Falta la API key necesaria para consultar la API."""


class QuotaExceededError(YouTubeError):
    """La cuota de la API de YouTube se ha agotado."""


def clean_api_key(api_key: str | None) -> str | None:
    """Normaliza la clave y devuelve ``None`` si no hay ninguna."""
    cleaned = api_key.strip() if api_key else None
    return cleaned or None


def request_json(
    http: httpx.Client,
    resource: str,
    params: Mapping[str, str | int],
    api_key: str | None,
) -> object:
    """Pide un recurso de la API y devuelve su cuerpo ya convertido.

    Traduce los tres fallos que se repiten en todos los clientes: la `key`
    ausente, el 403 de cuota agotada y cualquier otra respuesta que no sea un
    JSON válido. Se centraliza aquí para que los dos clientes compartan las
    mismas excepciones y el mismo texto.
    """
    key = clean_api_key(api_key)
    if key is None:
        raise MissingApiKeyError(MISSING_KEY_TEXT)

    try:
        response = http.get(f"{API_BASE}/{resource}", params={**params, "key": key})
    except httpx.RequestError as error:
        raise YouTubeError("No se pudo contactar con YouTube") from error

    payload: object = None
    if response.status_code == 403:
        payload = _safe_json(response)
        if _quota_exceeded(payload):
            raise QuotaExceededError("La cuota de la API de YouTube se ha agotado")
    if not response.is_success:
        raise YouTubeError(f"YouTube devolvió un error HTTP {response.status_code}")
    return _safe_json(response)


def parse_items(payload: object) -> list[object]:
    """Devuelve la lista de elementos de una respuesta, o falla si no lo es."""
    if not isinstance(payload, dict):
        raise YouTubeError("YouTube devolvió una respuesta inválida")
    items = payload.get("items")
    if items is None:
        return []
    if not isinstance(items, list):
        raise YouTubeError("YouTube devolvió una lista de vídeos inválida")
    return items


def video_from_item(item: object) -> VideoResult | None:
    """Convierte un elemento de ``videos.list`` en un ``VideoResult``.

    Devuelve ``None`` si el elemento no trae los campos mínimos, para que un
    vídeo que no se pueda leer no impide mostrar el resto del lote.
    """
    if not isinstance(item, dict):
        return None

    video_id = item.get("id")
    snippet = item.get("snippet")
    if not isinstance(video_id, str) or not isinstance(snippet, dict):
        return None

    title = snippet.get("title")
    channel = snippet.get("channelTitle")
    if not all(isinstance(value, str) for value in (title, channel)):
        return None

    return VideoResult(
        video_id=video_id,
        title=title,
        channel=channel,
        thumbnail_url=thumbnail_url(snippet),
    )


def thumbnail_url(snippet: Mapping[str, Any]) -> str | None:
    """Extrae la miniatura del snippet, con ``default`` como alternativa."""
    thumbnails = snippet.get("thumbnails")
    if not isinstance(thumbnails, dict):
        return None
    for size in THUMBNAIL_SIZES:
        thumbnail = thumbnails.get(size)
        if not isinstance(thumbnail, dict):
            continue
        url = thumbnail.get("url")
        if isinstance(url, str):
            return url
    return None


def _safe_json(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError:
        return None


def _quota_exceeded(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    error = payload.get("error")
    if not isinstance(error, dict):
        return False
    errors = error.get("errors")
    if isinstance(errors, list) and any(
        isinstance(detail, dict) and detail.get("reason") == QUOTA_ERROR_REASON for detail in errors
    ):
        return True
    return error.get("reason") == QUOTA_ERROR_REASON
