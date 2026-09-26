"""Pruebas del formato y la resolución del puesto de AoE2."""

from pydesktop.services.aoe2.client import SPAIN_COUNTRY
from pydesktop.ui.widgets.aoe2.ranks import (
    EMPTY_RANK,
    active_scope,
    belongs_to_scope,
    format_rank,
    national_rank,
    world_rank,
)

RANK_BY_PROFILE = {7: 118}
RANK_COUNTRY_BY_PROFILE = {7: 3}


def test_format_rank_in_global_scope() -> None:
    """En el ámbito mundial el puesto se muestra sin prefijo."""
    assert format_rank(3) == "#3"
    assert format_rank(3, national=False) == "#3"


def test_format_rank_in_national_scope() -> None:
    """En el ámbito de un país el puesto se muestra con el código en mayúsculas."""
    assert format_rank(3, national=True) == "ES #3"


def test_format_rank_without_rank_shows_a_dash() -> None:
    """Un puesto desconocido se representa con un guion en los dos ámbitos."""
    assert format_rank(None) == EMPTY_RANK
    assert format_rank(None, national=True) == EMPTY_RANK


def test_world_rank_prefers_the_live_event() -> None:
    """El puesto del evento en vivo manda sobre el del top descargado."""
    assert world_rank(5, RANK_BY_PROFILE, 7) == 5


def test_world_rank_falls_back_to_the_downloaded_top() -> None:
    """Sin puesto en el evento se usa el del top descargado."""
    assert world_rank(None, RANK_BY_PROFILE, 7) == 118
    assert world_rank(None, RANK_BY_PROFILE, 99) is None


def test_national_rank_prefers_the_live_event() -> None:
    """El puesto nacional del evento en vivo manda sobre el del top descargado."""
    assert national_rank(2, RANK_COUNTRY_BY_PROFILE, 7) == 2


def test_national_rank_falls_back_to_the_downloaded_top() -> None:
    """Sin puesto nacional en el evento se usa el del top descargado."""
    assert national_rank(None, RANK_COUNTRY_BY_PROFILE, 7) == 3
    assert national_rank(None, RANK_COUNTRY_BY_PROFILE, 99) is None


def test_only_spain_is_a_national_scope() -> None:
    """Cualquier otro valor guardado en las preferencias se trata como Global."""
    assert active_scope(None) is None
    assert active_scope(SPAIN_COUNTRY) == SPAIN_COUNTRY
    assert active_scope("fr") is None


def test_belongs_to_scope_only_accepts_players_of_the_watched_country() -> None:
    """Un jugador de otro país no pertenece al ámbito, ni aunque su país se ignore.

    El evento en vivo trae el puesto de cada jugador dentro de su propio país: sin
    esta comprobación el rival de una partida se pintaba como "ES #97" con un número
    del ranking de otro país.
    """
    assert belongs_to_scope("es", SPAIN_COUNTRY) is True
    assert belongs_to_scope("cn", SPAIN_COUNTRY) is False
    assert belongs_to_scope(None, SPAIN_COUNTRY) is False
    assert belongs_to_scope("es", None) is False
