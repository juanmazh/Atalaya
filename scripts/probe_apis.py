"""Captura respuestas reales de las APIs usadas por PyDesktop."""

import asyncio
import json
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlencode

import httpx
from websockets.asyncio.client import connect

from pydesktop.config import Settings

ROOT_DIR = Path(__file__).resolve().parents[1]
PROBE_DIR = ROOT_DIR / "probe_output"
FIXTURE_DIR = ROOT_DIR / "tests" / "fixtures"
USER_AGENT = "PyDesktop/0.1 (personal desktop dashboard)"
HTTP_HEADERS = {"User-Agent": USER_AGENT}
GOOGLE_NEWS_URL = (
    "https://news.google.com/rss/search?q=%22Real%20Ja%C3%A9n%22%20when:7d&hl=es&gl=ES&ceid=ES:es"
)
YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
LEADERBOARD_URL = "https://data.aoe2companion.com/api/leaderboards/rm_1v1"
SOCKET_URL = "wss://socket.aoe2companion.com/listen"
REQUESTED_PER_PAGE = 100
GOOGLE_NEWS_SAMPLE_ITEMS = 5
YOUTUBE_MAX_RESULTS = 5
SOCKET_LISTEN_SECONDS = 30
SOCKET_SAMPLE_MESSAGES = 6
HTTP_TIMEOUT_SECONDS = 30.0


def _prepare_directories() -> None:
    PROBE_DIR.mkdir(parents=True, exist_ok=True)
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)


def _write_json(path: Path, payload: object) -> None:
    content = json.dumps(payload, ensure_ascii=False, indent=2)
    path.write_text(f"{content}\n", encoding="utf-8")


def _write_lines(path: Path, lines: list[str]) -> None:
    content = "".join(f"{line}\n" for line in lines)
    path.write_text(content, encoding="utf-8")


def _item_keys(item: object) -> list[str]:
    if isinstance(item, dict):
        return sorted(item)
    if isinstance(item, ElementTree.Element):
        return [child.tag for child in item]
    return []


def _probe_google_news(client: httpx.Client) -> tuple[int, int, list[str]]:
    response = client.get(GOOGLE_NEWS_URL)
    response.raise_for_status()
    (PROBE_DIR / "google_news.xml").write_text(response.text, encoding="utf-8")

    root = ElementTree.fromstring(response.text)
    channel = root.find("channel")
    if channel is None:
        raise RuntimeError("Google News no devolvió un canal RSS")
    items = channel.findall("item")
    for item in items[GOOGLE_NEWS_SAMPLE_ITEMS:]:
        channel.remove(item)
    ElementTree.ElementTree(root).write(
        FIXTURE_DIR / "google_news_sample.xml",
        encoding="utf-8",
        xml_declaration=True,
    )
    first_item_keys = _item_keys(items[0]) if items else []
    return response.status_code, len(items), first_item_keys


def _youtube_items(payload: object) -> list[object]:
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise RuntimeError("YouTube no devolvió una lista items")
    return cast(list[object], payload["items"])


def _probe_youtube(
    client: httpx.Client,
    api_key: str | None,
) -> tuple[int, int, list[str], list[str]] | None:
    if not api_key:
        print("YouTube: omitido; no hay PYDESKTOP_YOUTUBE_API_KEY en .env")
        return None

    params = {
        "part": "snippet",
        "type": "video",
        "videoEmbeddable": "true",
        "videoCategoryId": 10,
        "maxResults": YOUTUBE_MAX_RESULTS,
        "q": "lofi hip hop",
        "key": api_key,
    }
    response = client.get(YOUTUBE_SEARCH_URL, params=params)
    if not response.is_success:
        raise RuntimeError(f"YouTube devolvió HTTP {response.status_code}")
    payload = response.json()
    items = _youtube_items(payload)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2).replace(api_key, "")
    (FIXTURE_DIR / "youtube_search_sample.json").write_text(f"{serialized}\n", encoding="utf-8")
    first_item_keys = _item_keys(items[0]) if items else []
    return response.status_code, len(items), first_item_keys, _youtube_video_ids(items)


def _youtube_video_ids(items: list[object]) -> list[str]:
    """Saca los videoId de una captura de search.list para consultar videos.list."""
    video_ids = []
    for item in items:
        if not isinstance(item, dict):
            continue
        video_data = item.get("id")
        if isinstance(video_data, dict) and isinstance(video_data.get("videoId"), str):
            video_ids.append(video_data["videoId"])
    return video_ids


def _probe_youtube_videos(
    client: httpx.Client,
    api_key: str,
    video_ids: list[str],
) -> tuple[int, int, list[str]] | None:
    if not video_ids:
        print("YouTube videos: omitido; la búsqueda no devolvió ids")
        return None

    response = client.get(
        YOUTUBE_VIDEOS_URL,
        params={"part": "snippet", "id": ",".join(video_ids), "key": api_key},
    )
    if not response.is_success:
        raise RuntimeError(f"YouTube videos devolvió HTTP {response.status_code}")
    payload = response.json()
    items = _youtube_items(payload)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2).replace(api_key, "")
    (FIXTURE_DIR / "youtube_videos_sample.json").write_text(f"{serialized}\n", encoding="utf-8")
    first_item_keys = _item_keys(items[0]) if items else []
    return response.status_code, len(items), first_item_keys


def _leaderboard_players(payload: object) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("players"), list):
        raise RuntimeError("AoE2 leaderboard no devolvió una lista players")
    players = payload["players"]
    if not all(isinstance(player, dict) for player in players):
        raise RuntimeError("AoE2 leaderboard contiene jugadores que no son objetos")
    return cast(list[dict[str, Any]], players)


def _probe_leaderboard(
    client: httpx.Client,
) -> tuple[int, dict[str, Any], list[dict[str, Any]]]:
    params = {"page": 1, "per_page": REQUESTED_PER_PAGE}
    response = client.get(LEADERBOARD_URL, params=params)
    response.raise_for_status()
    payload = cast(dict[str, Any], response.json())
    players = _leaderboard_players(payload)
    _write_json(PROBE_DIR / "aoe2_leaderboard.json", payload)
    sample = dict(payload)
    sample["players"] = players[:10]
    _write_json(FIXTURE_DIR / "aoe2_leaderboard_sample.json", sample)
    return response.status_code, payload, players


def _profile_ids(players: list[dict[str, Any]]) -> list[int]:
    profile_ids: list[int] = []
    for player in players:
        profile_id = player.get("profileId")
        if not isinstance(profile_id, int):
            raise RuntimeError("AoE2 leaderboard contiene un profileId inválido")
        profile_ids.append(profile_id)
    return profile_ids


def _socket_probe_url(profile_ids: list[int]) -> str:
    query = urlencode(
        {
            "handler": "ongoing-matches",
            "language": "es",
            "profile_ids": ",".join(str(profile_id) for profile_id in profile_ids),
        }
    )
    return f"{SOCKET_URL}?{query}"


async def _receive_socket_messages(profile_ids: list[int]) -> list[str]:
    messages: list[str] = []
    try:
        async with asyncio.timeout(SOCKET_LISTEN_SECONDS):
            async with connect(
                _socket_probe_url(profile_ids),
                additional_headers=HTTP_HEADERS,
            ) as socket:
                async for message in socket:
                    text = message.decode("utf-8") if isinstance(message, bytes) else message
                    messages.append(text)
    except TimeoutError:
        return messages
    return messages


def _probe_socket(profile_ids: list[int]) -> list[str]:
    messages = asyncio.run(_receive_socket_messages(profile_ids))
    _write_lines(PROBE_DIR / "aoe2_ongoing.jsonl", messages)
    _write_lines(
        FIXTURE_DIR / "aoe2_ongoing_sample.jsonl",
        messages[:SOCKET_SAMPLE_MESSAGES],
    )
    return messages


def _parsed_socket_messages(messages: list[str]) -> list[object]:
    parsed_messages: list[object] = []
    for message in messages:
        try:
            parsed_messages.append(json.loads(message))
        except json.JSONDecodeError:
            continue
    return parsed_messages


def _first_message_type(messages: list[object]) -> object:
    for message in messages:
        candidate = message[0] if isinstance(message, list) and message else message
        if isinstance(candidate, dict):
            return candidate.get("type")
    return None


def _find_key(value: object, target_keys: set[str]) -> str | None:
    if isinstance(value, dict):
        for key, nested_value in value.items():
            if key in target_keys:
                return key
            found = _find_key(nested_value, target_keys)
            if found is not None:
                return found
    elif isinstance(value, list):
        for nested_value in value:
            found = _find_key(nested_value, target_keys)
            if found is not None:
                return found
    return None


def _find_player_keys(value: object) -> list[str]:
    if isinstance(value, dict):
        players = value.get("players")
        if isinstance(players, list) and players:
            return _item_keys(players[0])
        for nested_value in value.values():
            player_keys = _find_player_keys(nested_value)
            if player_keys:
                return player_keys
    elif isinstance(value, list):
        for nested_value in value:
            player_keys = _find_player_keys(nested_value)
            if player_keys:
                return player_keys
    return []


def _print_summary(
    google_info: tuple[int, int, list[str]],
    youtube_info: tuple[int, int, list[str], list[str]] | None,
    videos_info: tuple[int, int, list[str]] | None,
    leaderboard_status: int,
    leaderboard: dict[str, Any],
    players: list[dict[str, Any]],
    messages: list[str],
) -> None:
    parsed_messages = _parsed_socket_messages(messages)
    match_id_key = _find_key(parsed_messages, {"matchId", "match_id"})
    per_page = leaderboard.get("perPage")
    server_limited = isinstance(per_page, int) and per_page < REQUESTED_PER_PAGE

    print("\n=== RESUMEN ===")
    print(
        f"Google News: HTTP={google_info[0]}, elementos={google_info[1]}, "
        f"claves_primer_item={google_info[2]}"
    )
    if youtube_info is None:
        print("YouTube: omitido, sin API key")
    else:
        print(
            f"YouTube: HTTP={youtube_info[0]}, elementos={youtube_info[1]}, "
            f"claves_primer_item={youtube_info[2]}"
        )
    if videos_info is None:
        print("YouTube videos: omitido, sin ids de la búsqueda")
    else:
        print(
            f"YouTube videos: HTTP={videos_info[0]}, elementos={videos_info[1]}, "
            f"claves_primer_item={videos_info[2]}"
        )
    print(
        f"AoE2 leaderboard: HTTP={leaderboard_status}, elementos={len(players)}, "
        f"claves_primer_jugador={_item_keys(players[0]) if players else []}, "
        f"per_page_real={per_page}, limitado_por_servidor={server_limited}"
    )
    print(
        f"AoE2 WebSocket: mensajes={len(messages)}, "
        f"tipo_primer_mensaje={_first_message_type(parsed_messages)}, "
        f"clave_match_id={match_id_key or 'ninguna'}, "
        f"claves_primer_jugador={_find_player_keys(parsed_messages)}"
    )


def main() -> int:
    """Ejecuta todos los sondeos y crea las capturas locales."""
    _prepare_directories()
    settings = Settings()
    api_key = settings.youtube_api_key
    with httpx.Client(
        headers=HTTP_HEADERS,
        follow_redirects=True,
        timeout=HTTP_TIMEOUT_SECONDS,
    ) as client:
        google_info = _probe_google_news(client)
        youtube_info = _probe_youtube(client, api_key)
        videos_info = (
            _probe_youtube_videos(client, api_key, youtube_info[3])
            if youtube_info is not None and api_key
            else None
        )
        leaderboard_status, leaderboard, players = _probe_leaderboard(client)

    messages = _probe_socket(_profile_ids(players))
    _print_summary(
        google_info,
        youtube_info,
        videos_info,
        leaderboard_status,
        leaderboard,
        players,
        messages,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
