"""Construcción de URLs públicas y del WebSocket de aoe2companion."""

from collections.abc import Iterable
from urllib.parse import urlencode

SOCKET_URL = "wss://socket.aoe2companion.com/listen"


def build_ongoing_socket_url(profile_ids: Iterable[int], language: str = "es") -> str:
    """Construye la URL de escucha de partidas de los perfiles indicados."""
    ids = ",".join(str(profile_id) for profile_id in sorted(set(profile_ids)))
    params = {
        "handler": "ongoing-matches",
        "language": language,
        "profile_ids": ids,
    }
    return f"{SOCKET_URL}?{urlencode(params, safe=',')}"


def player_url(profile_id: int) -> str:
    """Construye la URL pública del perfil de un jugador."""
    return f"https://www.aoe2companion.com/players/{profile_id}"


def match_url(profile_id: int, match_id: int) -> str:
    """Construye la URL pública de una partida de un jugador."""
    return f"https://www.aoe2companion.com/players/{profile_id}/matches/{match_id}"
