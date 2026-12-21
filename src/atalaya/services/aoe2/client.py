"""Cliente HTTP de aoe2companion."""

import math

import httpx
from pydantic import TypeAdapter, ValidationError

from .models import LeaderboardPlayer

DATA_API = "https://data.aoe2companion.com/api"
PER_PAGE = 100
SPAIN_COUNTRY = "es"

_PLAYERS_ADAPTER = TypeAdapter(list[LeaderboardPlayer])


class Aoe2Error(Exception):
    """Error legible del servicio de aoe2companion."""


def _parse_players(payload: object) -> list[LeaderboardPlayer]:
    if not isinstance(payload, dict):
        raise Aoe2Error("AoE2 Companion devolvió una respuesta inválida")
    raw_players = payload.get("players")
    if raw_players is None:
        return []
    if not isinstance(raw_players, list):
        raise Aoe2Error("AoE2 Companion devolvió una lista de jugadores inválida")
    try:
        return _PLAYERS_ADAPTER.validate_python(raw_players)
    except ValidationError as error:
        raise Aoe2Error("AoE2 Companion devolvió jugadores inválidos") from error


class Aoe2CompanionClient:
    """Consulta clasificaciones de aoe2companion mediante un cliente compartido."""

    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    def fetch_top_players(
        self,
        leaderboard_id: str = "rm_1v1",
        top_n: int = 250,
        country: str | None = None,
    ) -> list[LeaderboardPlayer]:
        """Descarga, ordena y recorta los mejores jugadores de una clasificación.

        ``country`` acota el ranking a un país. En el ámbito mundial no se envía, para
        que la petición sea exactamente la de siempre.
        """
        if top_n <= 0:
            return []

        players: list[LeaderboardPlayer] = []
        page_count = math.ceil(top_n / PER_PAGE)
        for page in range(1, page_count + 1):
            players.extend(self._fetch_page(leaderboard_id, page, country))
        return sorted(players, key=lambda player: player.rank)[:top_n]

    def _fetch_page(
        self,
        leaderboard_id: str,
        page: int,
        country: str | None,
    ) -> list[LeaderboardPlayer]:
        url = f"{DATA_API}/leaderboards/{leaderboard_id}"
        params: dict[str, int | str] = {"page": page, "per_page": PER_PAGE}
        if country is not None:
            params["country"] = country
        try:
            response = self._http.get(url, params=params)
        except httpx.RequestError as error:
            raise Aoe2Error("No se pudo contactar con AoE2 Companion") from error
        if not response.is_success:
            raise Aoe2Error(f"AoE2 Companion devolvió un error HTTP {response.status_code}")
        try:
            payload = response.json()
        except ValueError as error:
            raise Aoe2Error("AoE2 Companion devolvió una respuesta inválida") from error
        return _parse_players(payload)
