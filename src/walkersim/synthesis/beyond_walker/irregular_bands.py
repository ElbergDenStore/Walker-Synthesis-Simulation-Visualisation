"""Does an irregular constellation serve a whole band of latitudes with fewer satellites than the smallest
Walker constellation?

Asked at one height, the answer depends on luck: the smallest Walker constellation falls by several
satellites at some heights, and just above such a height there is nothing to gain. So the question is turned
around. For each number of satellites N there is a lowest height from which a Walker constellation of N or
fewer serves the band. If N satellites that are not a Walker constellation serve it from below that height,
then there they are fewer than any Walker constellation.

The Walker heights are bisected with the proven band minimum (`band_minimum.py`). The irregular heights are
those at which a design was found and proven; that it does not go lower is not proven.
"""

from collections.abc import Callable
from typing import NamedTuple

import numpy as np

from walkersim.exact_coverage.region_check import Region
from walkersim.synthesis.beyond_walker.irregular_search import CopiesDesign, search_for_band
from walkersim.synthesis.regional.band_minimum import BandMinimum, BandSearch

FINEST_m = 1e3
FIRST_STEP_m, LARGEST_STEP_m = 5e3, 40e3
"""The first height looked at is a first step below the Walker height. Less would not be worth a design."""
NUM_SEEDS = 3


class WalkerStep(NamedTuple):
    """Where the smallest Walker constellation for a band changes."""

    from_height_m: float
    """From here on it is the one below, to within `FINEST_m`."""
    at: BandMinimum
    below_height_m: float
    """Here, at most `FINEST_m` lower, more satellites are needed."""
    below: BandMinimum


class FromLower(NamedTuple):
    """An irregular design, where every Walker constellation for the band has more satellites."""

    design: CopiesDesign
    walker: BandMinimum
    """The smallest at the height of the design."""


def walker_steps(region: Region, lowest_m: float, highest_m: float) -> list[WalkerStep]:
    """Return the heights between two others at which the band's minimum changes, the highest first."""

    def between(low_m: float, low: BandMinimum, high_m: float, high: BandMinimum) -> list[WalkerStep]:
        if low.num_sats == high.num_sats:
            return []
        if high_m - low_m <= FINEST_m:
            return [WalkerStep(high_m, high, low_m, low)]
        middle_m = (low_m + high_m) / 2
        middle = BandSearch(region).at(middle_m)
        return between(middle_m, middle, high_m, high) + between(low_m, low, middle_m, middle)

    ends = (BandSearch(region).at(height_m) for height_m in (lowest_m, highest_m))
    lowest, highest = ends
    return between(lowest_m, lowest, highest_m, highest)


def irregular_from_lower(
    region: Region, num_sats: int, below_m: float, report: Callable[[str], None]
) -> FromLower | None:
    """Return the design with so many satellites at the lowest height found below another one, or None if
    nothing was found there. The steps downwards double as long as designs are
    found, and shrink to a quarter when not."""
    best, height_m, step_m = None, below_m - FIRST_STEP_m, FIRST_STEP_m
    while step_m >= FIRST_STEP_m / 2:
        design = _design_at(region, num_sats, height_m)
        report(f"{num_sats} at {height_m / 1e3:.1f} km: {design.way if design else 'nothing'}")
        if design is not None:
            best, step_m = design, min(2 * step_m, LARGEST_STEP_m)
        elif best is None:
            return None
        else:
            step_m /= 4
        height_m = best.orbit_height_m - step_m
    return FromLower(best, BandSearch(region).at(best.orbit_height_m))


def _design_at(region: Region, num_sats: int, orbit_height_m: float) -> CopiesDesign | None:
    search = search_for_band(region, orbit_height_m, np.arange(1.0, 91.0).tolist())
    for seed in range(NUM_SEEDS):
        design, _ = search.with_sats(num_sats, seed)
        if design is not None:
            return design
    return None
