"""Resolución y formato del puesto de un jugador de AoE2 según su ámbito.

El widget muestra el puesto nacional cuando vigila la clasificación de un país y el
mundial en caso contrario. La precedencia es siempre la misma: primero el dato del
evento en vivo, que es el más fresco, y después el del top descargado.

El puesto nacional solo cuenta si el jugador es del país vigilado: el evento en
vivo trae el puesto de cada jugador dentro de *su* país, así que sin esa
comprobación el rival de una partida aparecía como "ES #97" siendo de otro país.
"""

from collections.abc import Mapping

from ....services.aoe2.client import SPAIN_COUNTRY

NATIONAL_RANK_PREFIX = SPAIN_COUNTRY.upper()
EMPTY_RANK = "—"


def active_scope(country_filter: str | None) -> str | None:
    """Normaliza la preferencia guardada: un valor desconocido es el ámbito mundial.

    Es el único punto donde se decide eso, para que el selector, la descarga y el
    prefijo del puesto no puedan discrepar entre sí.
    """
    return country_filter if country_filter == SPAIN_COUNTRY else None


def belongs_to_scope(country: str | None, scope_country: str | None) -> bool:
    """Indica si un jugador es del país que se está vigilando."""
    return scope_country is not None and country == scope_country


def format_rank(rank: int | None, *, national: bool = False) -> str:
    """Formatea un puesto con el prefijo del ámbito o con un guion si se desconoce."""
    if rank is None:
        return EMPTY_RANK
    if national:
        return f"{NATIONAL_RANK_PREFIX} #{rank}"
    return f"#{rank}"


def world_rank(
    live_rank: int | None,
    rank_by_profile: Mapping[int, int],
    profile_id: int,
) -> int | None:
    """Resuelve el puesto mundial de un jugador de una partida."""
    if live_rank is not None:
        return live_rank
    return rank_by_profile.get(profile_id)


def national_rank(
    live_rank_country: int | None,
    rank_country_by_profile: Mapping[int, int],
    profile_id: int,
) -> int | None:
    """Resuelve el puesto nacional de un jugador de una partida."""
    if live_rank_country is not None:
        return live_rank_country
    return rank_country_by_profile.get(profile_id)
