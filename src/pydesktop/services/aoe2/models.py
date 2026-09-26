"""Modelos pydantic del servicio de Age of Empires II."""

from datetime import datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class LeaderboardPlayer(BaseModel):
    """Jugador de una clasificación de Age of Empires II."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="ignore",
        frozen=True,
    )

    profile_id: int
    name: str
    rank: int
    rating: int
    country: str | None = None
    rank_country: int | None = None
    streak: int | None = None
    wins: int | None = None
    losses: int | None = None
    last_match_time: datetime | None = None


class LivePlayer(BaseModel):
    """Jugador presente en una partida en directo."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="ignore",
        frozen=True,
    )

    profile_id: int
    name: str | None = None
    rating: int | None = None
    civ_name: str | None = None
    color_hex: str | None = None
    team: int | None = None
    slot: int | None = None
    country: str | None = None
    verified: bool = False
    rank: int | None = None
    rank_country: int | None = None


class LiveMatch(BaseModel):
    """Partida en directo recibida mediante el WebSocket."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="ignore",
        frozen=True,
    )

    match_id: int
    started: datetime | None = None
    map_name: str | None = None
    leaderboard_name: str | None = None
    game_mode_name: str | None = None
    average_rating: float | None = None
    server: str | None = None
    players: list[LivePlayer] = Field(default_factory=list)

    def teams(self) -> dict[int | None, list[LivePlayer]]:
        """Agrupa los jugadores por equipo y ordena cada equipo por posición."""
        teams: dict[int | None, list[LivePlayer]] = {}
        for player in self.players:
            teams.setdefault(player.team, []).append(player)
        for team_players in teams.values():
            team_players.sort(key=lambda player: (player.slot is None, player.slot or 0))
        return teams

    def elapsed(self, now: datetime) -> timedelta | None:
        """Calcula el tiempo transcurrido desde el inicio de la partida."""
        if self.started is None:
            return None
        return now - self.started
