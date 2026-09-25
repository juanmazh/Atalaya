"""Almacén de partidas en directo de aoe2companion."""

import json
import logging
from typing import Any

from pydantic import ValidationError

from .models import LiveMatch

LOGGER = logging.getLogger(__name__)


class LiveMatchStore:
    """Mantiene el estado de las partidas recibidas por WebSocket."""

    def __init__(self) -> None:
        self._matches: dict[int, LiveMatch] = {}

    def apply_message(self, raw: str) -> bool:
        """Aplica un mensaje del socket e indica si cambió el estado."""
        try:
            payload: Any = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            LOGGER.warning("Mensaje JSON inválido del WebSocket de AoE2")
            return False

        if isinstance(payload, dict) and payload.get("type") == "pong":
            return False
        if not isinstance(payload, list):
            LOGGER.warning("Formato desconocido en un mensaje del WebSocket de AoE2")
            return False

        changed = False
        for event in payload:
            changed = self._apply_event(event) or changed
        return changed

    def matches(self) -> list[LiveMatch]:
        """Devuelve una copia de las partidas almacenadas."""
        return list(self._matches.values())

    def playing_profile_ids(self) -> set[int]:
        """Devuelve los identificadores de los jugadores actualmente en juego."""
        return {player.profile_id for match in self._matches.values() for player in match.players}

    def clear(self) -> None:
        """Elimina todas las partidas almacenadas."""
        self._matches.clear()

    def _apply_event(self, event: object) -> bool:
        if not isinstance(event, dict):
            LOGGER.warning("Evento desconocido del WebSocket de AoE2")
            return False

        event_type = event.get("type")
        data = event.get("data")
        if not isinstance(data, dict):
            LOGGER.warning("El evento %s del WebSocket de AoE2 no contiene datos", event_type)
            return False

        if event_type == "matchAdded":
            return self._add_or_replace(data)
        if event_type == "matchUpdated":
            return self._merge(data)
        if event_type == "matchRemoved":
            return self._remove(data)
        LOGGER.warning("Evento desconocido del WebSocket de AoE2: %s", event_type)
        return False

    def _add_or_replace(self, data: dict[str, Any]) -> bool:
        try:
            match = LiveMatch.model_validate(data)
        except (ValidationError, TypeError):
            LOGGER.warning("Partida inválida recibida del WebSocket de AoE2")
            return False
        if self._matches.get(match.match_id) == match:
            return False
        self._matches[match.match_id] = match
        return True

    def _merge(self, data: dict[str, Any]) -> bool:
        match_id = self._extract_match_id(data)
        current = self._matches.get(match_id) if match_id is not None else None
        payload = {**current.model_dump(), **data} if current is not None else data
        try:
            updated = LiveMatch.model_validate(payload)
        except (ValidationError, TypeError):
            LOGGER.warning("Actualización inválida recibida del WebSocket de AoE2")
            return False
        if self._matches.get(updated.match_id) == updated:
            return False
        self._matches[updated.match_id] = updated
        return True

    def _remove(self, data: dict[str, Any]) -> bool:
        match_id = self._extract_match_id(data)
        if match_id is None or match_id not in self._matches:
            return False
        del self._matches[match_id]
        return True

    def _extract_match_id(self, data: dict[str, Any]) -> int | None:
        match_id = data.get("matchId", data.get("match_id"))
        if isinstance(match_id, int) and not isinstance(match_id, bool):
            return match_id
        return None
