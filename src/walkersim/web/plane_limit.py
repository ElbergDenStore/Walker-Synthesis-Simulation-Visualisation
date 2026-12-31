"""The largest number of orbital planes of a search: when this website sets one, and how it is raised.

A search without a limit goes through every number of planes, so the layouts to settle grow with the square
of the number of satellites (search_cost.py). Most searches take seconds all the same. One that would not
finish in the time of a job gets a limit from this website, which says so before, and beside the answer too. A
visitor can also set a limit of their own, because every plane needs launches of its own.
"""

from dataclasses import replace

from walkersim.config import SmallestSearchConfig
from walkersim.web.search_cost import expected_seconds
from walkersim.web.settings import ServerSettings

LIMIT_OF_SITE = 25
"""Enough for every choice of the first page: with 12, nothing covers the whole Earth from 550 km if
satellites count from 30 degrees upwards. More take off few satellites (docs/server.md)."""
WIDER = (None, 100, 60, 40, 25)
"""One click goes from any limit to the first of these that is larger and with which a search will finish.
None is no limit."""


def with_limit_if_needed(config: SmallestSearchConfig, settings: ServerSettings) -> SmallestSearchConfig:
    """Return a search as it is, or with a limit of planes if it has none and would not finish without."""
    if config.max_num_planes is not None or will_finish(config, settings):
        return config
    return replace(config, max_num_planes=LIMIT_OF_SITE)


def with_more_planes(config: SmallestSearchConfig, settings: ServerSettings) -> SmallestSearchConfig | None:
    """Return the same search with the largest limit, or none, with which it will finish. None if that is no
    larger one."""
    if config.max_num_planes is None:
        return None
    larger = (limit for limit in WIDER if limit is None or limit > config.max_num_planes)
    wider = (replace(config, max_num_planes=limit) for limit in larger)
    return next((one for one in wider if will_finish(one, settings)), None)


def will_finish(config: SmallestSearchConfig, settings: ServerSettings) -> bool:
    """Return whether a search is expected to finish in the time that a job has for it."""
    return expected_seconds(config) <= 60 * settings.minutes_to_finish
