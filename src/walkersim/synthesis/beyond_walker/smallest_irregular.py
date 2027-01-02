"""The smallest irregular design that the search finds for one region on one track, beside everything it is
compared with."""

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.beyond_walker.irregular_search import (
    FOR_A_PLACE,
    USUAL_EFFORT,
    CopiesDesign,
    IrregularSearch,
    search_on_track,
)
from walkersim.synthesis.regional.band_minimum import BandMinimum, BandSearch
from walkersim.synthesis.regional.share_bound import ShareBound

MORE_SEEDS = ((-0.1, 6), (-0.3, 2))
"""A number of satellites whose best try has no deeper gap than the first number, in degrees, is tried again
with so many other seeds."""
HOPELESS_deg = -0.6
MOST_HOPELESS = 3
"""The search ends after so many numbers of satellites in a row whose best tries all had gaps deeper than
`HOPELESS_deg`."""

MOST_MISSES = 10
"""It also ends after so many in a row without a design."""


@dataclass(frozen=True)
class SmallestIrregular:
    """What was found for one question."""

    design: CopiesDesign | None
    """None if nothing was found below the size that the search began under."""
    gaps_deg: dict[int, float]
    """For each number of satellites that was tried and not found: the margin of the best try."""
    band: BandMinimum
    """The smallest Walker constellation for the whole band, at the height of the design, or where nothing was
    found, of the inclination with the smallest lower bound."""
    lower_bound: float
    """No constellation with one inclination on this track has fewer at that height or below."""


def smallest_for_region(
    track: RepeatingTrack, region: Region, fewer_than: int, flies_west: bool, report: Callable[[str], None]
) -> SmallestIrregular:
    """Search a region on a track, with inclinations up to 90 degrees or with those above."""
    inclinations_deg = np.arange(91.0, 180.0) if flies_west else np.arange(1.0, 91.0)
    bound = ShareBound(track, region)
    effort = FOR_A_PLACE if region.latitude_range_deg[0] == region.latitude_range_deg[1] else USUAL_EFFORT
    search = search_on_track(track, region, inclinations_deg.tolist(), effort)
    side = (90, 180) if flies_west else (0, 90)
    design, gaps_deg = _downwards(search, fewer_than, math.ceil(bound.between(*side)), report)
    best_deg = design.way.inclination_deg if design else bound.best_inclination_deg(*side)
    height_m = design.orbit_height_m if design else track.orbit_height_m(best_deg)
    return SmallestIrregular(design, gaps_deg, BandSearch(region).at(height_m), bound.up_to_height(height_m))


def _downwards(
    search: IrregularSearch, fewer_than: int, lowest: int, report: Callable[[str], None]
) -> tuple[CopiesDesign | None, dict[int, float]]:
    """Try one number of satellites after the other and return the smallest design found."""
    smallest, gaps_deg, num_hopeless, num_misses = None, {}, 0, 0
    for num_sats in range(fewer_than - 1, lowest - 1, -1):
        design, gap_deg = search.with_sats(num_sats)
        for seed in range(1, max(more for _, more in MORE_SEEDS) + 1):
            more_seeds = max((more for close_deg, more in MORE_SEEDS if gap_deg > close_deg), default=0)
            if design is not None or seed > more_seeds:
                break
            design, other_gap_deg = search.with_sats(num_sats, seed)
            gap_deg = max(gap_deg, other_gap_deg)
        if design is not None:
            smallest, num_hopeless, num_misses = design, 0, 0
            report(f"{num_sats} cover: {design.way}, margin {design.margin_deg:.4f}")
            continue
        report(f"{num_sats}: gap of {-gap_deg:.3f}")
        gaps_deg[num_sats] = gap_deg
        num_hopeless = num_hopeless + 1 if gap_deg < HOPELESS_deg else 0
        num_misses += 1
        if num_hopeless == MOST_HOPELESS or num_misses == MOST_MISSES:
            break
    return smallest, gaps_deg
