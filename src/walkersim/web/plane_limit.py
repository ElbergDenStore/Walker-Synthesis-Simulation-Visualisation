"""The largest number of orbital planes of a search: when this website sets one, and how it is raised.

A search without a limit goes through every number of planes, so the layouts to settle grow with the square of
the number of satellites (search_cost.py). Most searches take seconds all the same. For the largest that is
too long. The website never starts one that it could not finish: it allows as many planes as it has the time
for, says so before, beside the answer too, and offers more where it takes more. A visitor can also set a
limit of their own, because every plane needs launches of its own.
"""

from dataclasses import replace

from walkersim.config import SmallestSearchConfig
from walkersim.web.search_cost import expected_seconds
from walkersim.web.settings import ServerSettings

LIMITS_OF_SITE = (25, 12, 6)
"""The first of these with which a search can finish is set. docs/server.md has the measurements."""
WIDER = (None, 100, 60, 40, 25)
"""One click goes from any limit to the first of these that is larger and that the server takes. None is no
limit."""


def with_affordable_planes(
    config: SmallestSearchConfig, settings: ServerSettings
) -> SmallestSearchConfig | None:
    """Return a search as it is, or with a limit of planes if it has none and would take too long. None if
    this server cannot take it."""
    if _is_affordable(config, settings):
        return config
    if config.max_num_planes is not None:
        return None
    limited = (replace(config, max_num_planes=limit) for limit in LIMITS_OF_SITE)
    return next((one for one in limited if _is_affordable(one, settings)), None)


def with_more_planes(config: SmallestSearchConfig, settings: ServerSettings) -> SmallestSearchConfig | None:
    """Return the same search with the largest limit, or none, that this server takes. None if it takes no
    larger one."""
    if config.max_num_planes is None:
        return None
    larger = (limit for limit in WIDER if limit is None or limit > config.max_num_planes)
    wider = (replace(config, max_num_planes=limit) for limit in larger)
    return next((one for one in wider if _is_affordable(one, settings)), None)


def _is_affordable(config: SmallestSearchConfig, settings: ServerSettings) -> bool:
    return expected_seconds(config) <= 60 * settings.max_expected_minutes
