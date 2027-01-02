"""The largest number of orbital planes of a search: when this website sets one, and how it is raised.

A search without a limit goes through every number of planes, so the layouts to settle grow with the square
of the number of satellites (search_cost.py). Most searches take seconds all the same. One that would not
finish in the time of a job gets a limit from this website, which says so before, and beside the answer too. A
visitor can also set a limit of their own, because every plane needs launches of its own.
"""

from dataclasses import replace

from walkersim.config import BestElevationConfig
from walkersim.config.smallest_search import LARGEST_NUM_SATS, ZoneSearchConfig
from walkersim.web.search_cost import expected_seconds
from walkersim.web.settings import ServerSettings

LIMIT_OF_SITE = 25
"""Enough for every choice of the first page: with 12, nothing covers the whole Earth from 550 km if
satellites count from 30 degrees upwards. More take off few satellites (docs/server.md)."""
WIDER = (None, 100, 60, 40, 25)
"""One click goes from any limit to the first of these that is larger and with which a search will finish.
None is no limit."""


def with_limit_if_needed(config: ZoneSearchConfig, settings: ServerSettings) -> ZoneSearchConfig:
    """Return a search as it is, or with a limit of planes if it has none and would not finish without.

    One for Walker Stars only gets none, because a limit does not make it quicker (`search_cost.py`)."""
    if config.max_num_planes is not None or "delta" not in config.kinds or will_finish(config, settings):
        return config
    return replace(config, max_num_planes=LIMIT_OF_SITE)


def with_more_planes(config: ZoneSearchConfig, settings: ServerSettings) -> ZoneSearchConfig | None:
    """Return the same search with the largest limit, or none, with which it will finish. None if that is no
    larger one."""
    if config.max_num_planes is None:
        return None
    larger = (limit for limit in WIDER if limit is None or limit > config.max_num_planes)
    wider = (replace(config, max_num_planes=limit) for limit in larger)
    return next((one for one in wider if will_finish(one, settings)), None)


def will_finish(config: ZoneSearchConfig, settings: ServerSettings) -> bool:
    """Return whether a search is expected to finish in the time that a job has for it."""
    return expected_seconds(config) <= 60 * settings.minutes_to_finish


def most_satellites(config: BestElevationConfig, settings: ServerSettings) -> int:
    """Return the largest number of satellites, rounded down to tens, of which this website can find out how
    good they are from one orbit height: with the visitor's limit of planes, or its own. If it has no time for
    10 either, 1, which takes none.

    What a search with more has found when its time is over is no answer: it has come to a few planes only,
    and says less of 500 satellites than a finished one says of 250.
    """
    planes = config.max_num_planes or LIMIT_OF_SITE
    one_height = replace(
        config, orbit_heights_km=(config.orbit_height_values_km()[0],), max_num_planes=planes
    )
    most, too_many = 0, LARGEST_NUM_SATS // 10 + 1
    while too_many - most > 1:
        middle = (most + too_many) // 2
        if will_finish(replace(one_height, num_sats=10 * middle), settings):
            most = middle
        else:
            too_many = middle
    return max(10 * most, 1)
