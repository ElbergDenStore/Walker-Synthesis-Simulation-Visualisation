"""The search for the best elevation at one orbit height: every kind of constellation, and then the best that
uses all satellites. It tells its `Progress` what is proven, and goes on from what an earlier search knew.
"""

import logging
import math
import time
from dataclasses import replace
from typing import Any

from walkersim.config.smallest_search import BestElevationConfig
from walkersim.synthesis.best_elevation.progress import Progress
from walkersim.synthesis.best_elevation.search import (
    HIGHEST_deg,
    RatedDesign,
    best_elevations,
    lower_bound_at,
)
from walkersim.synthesis.best_elevation.search_result import HeightResult, HORIZON_deg, not_searched_yet
from walkersim.synthesis.parallel import MapInOrder
from walkersim.synthesis.smallest.command import family_of
from walkersim.synthesis.smallest.result_files import zone_of

logger = logging.getLogger(__name__)

STAGES = (6, 25, math.inf)
"""The kinds are searched in turns, each time up to so many planes. So a search that is stopped knows
something of all of them. The result does not depend on it."""
FIRST_LOWERING_deg = 1.0
"""The best design with exactly so many satellites is mostly little worse than the best with at most so many.
So it is looked for from so much below that upwards, and if there is none, from twice as far below, and so on.
From the horizon upwards, hundreds of layouts would each be improved for seconds."""


def nothing_known(config: BestElevationConfig, height_km: float, made_with: dict[str, Any]) -> HeightResult:
    """Return the result of an orbit height before its search begins."""
    at_horizon = config.at_elevation(HORIZON_deg)
    zone, height_m = zone_of(at_horizon), height_km * 1e3
    kinds = tuple(
        not_searched_yet(kind, lower_bound_at(zone, height_m, family_of(at_horizon, kind)))
        for kind in config.kinds
    )
    return HeightResult(
        orbit_height_km=height_km,
        kinds=kinds,
        uses_all=None,
        none_that_uses_all_reaches_deg=HIGHEST_deg,
        uses_all_time_s=0.0,
        made_with=made_with,
        is_finished=False,
    )


def search_height(
    config: BestElevationConfig, known: HeightResult, map_in_order: MapInOrder, progress: Progress
) -> None:
    """Find the best designs of all kinds at one orbit height, and the best that uses all satellites, beyond
    what is `known`."""
    progress.write(known)
    for num_planes in STAGES:
        for kind in config.kinds:
            _search_kind(config, kind, num_planes, map_in_order, progress)
    height = _with_all_satellites(config, progress.height, map_in_order)
    progress.write(replace(height, is_finished=True))


def _search_kind(
    config: BestElevationConfig, kind: str, up_to_planes: float, map_in_order: MapInOrder, progress: Progress
) -> None:
    """Go on with the search of one kind, from where it is, up to a number of planes."""
    at_horizon, height_km = config.at_elevation(HORIZON_deg), progress.height.orbit_height_km
    family = family_of(at_horizon, kind)
    most_planes = min(family.num_planes_range[1], config.num_sats)
    last = min(up_to_planes, most_planes)
    (known,) = [one.answer for one in progress.height.kinds if one.kind == kind]
    # If all planes are settled and only the word is missing that the kind is finished, it is said below.
    if known.is_finished or (known.planes_settled >= last and last < most_planes):
        return
    logger.info("Walker %s, %g km, up to %d planes", kind.capitalize(), height_km, last)
    follow = progress.follower_of(kind)
    answer = best_elevations(
        zone_of(at_horizon),
        height_km * 1e3,
        replace(family, num_planes_range=(1, last)),
        config.num_sats,
        map_in_order,
        known=known,
        follow=follow,
    )
    follow(answer if last == most_planes else replace(answer, planes_settled=last))


def _with_all_satellites(
    config: BestElevationConfig, height: HeightResult, map_in_order: MapInOrder
) -> HeightResult:
    """Return a result with the best design that uses all satellites, given the best with at most so many."""
    if height.best is None:  # what none with at most so many does, none with exactly so many does
        return replace(height, none_that_uses_all_reaches_deg=height.none_reaches_deg())
    if height.best.design.num_sats == config.num_sats:
        return replace(height, uses_all=height.best, none_that_uses_all_reaches_deg=height.none_reaches_deg())

    logger.info("With exactly %d satellites, %g km", config.num_sats, height.orbit_height_km)
    begin_s, lowering_deg, begin_deg = time.perf_counter(), FIRST_LOWERING_deg, math.inf
    uses_all = None
    while uses_all is None and begin_deg > HORIZON_deg:
        begin_deg = max(round(height.best.min_elevation_deg - lowering_deg, 2), HORIZON_deg)
        uses_all, none_reaches_deg = _best_with_exactly(
            config, height.orbit_height_km, begin_deg, map_in_order
        )
        lowering_deg *= 2
    return replace(
        height,
        uses_all=uses_all,
        none_that_uses_all_reaches_deg=none_reaches_deg,
        uses_all_time_s=time.perf_counter() - begin_s,
    )


def _best_with_exactly(
    config: BestElevationConfig, height_km: float, begin_deg: float, map_in_order: MapInOrder
) -> tuple[RatedDesign | None, float]:
    """Return the best design of all kinds with exactly the number of satellites asked for, and an elevation
    that none of them reaches. Without a design from `begin_deg` upwards, None."""
    zone, best = zone_of(config.at_elevation(begin_deg)), None
    for kind in config.kinds:
        family = family_of(config.at_elevation(HORIZON_deg), kind)
        found = best_elevations(zone, height_km * 1e3, family, config.num_sats, map_in_order, uses_all=True)
        best = found.best or best
        # The next kind matters only if it does better.
        zone = replace(zone, min_elevation_deg=found.none_reaches_deg())
    return best, zone.min_elevation_deg
