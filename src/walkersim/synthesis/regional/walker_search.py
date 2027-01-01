"""The smallest Walker Delta for a region on a repeating track, against the smallest one for the whole band.

**What is compared.** On one track the inclination decides the height, over a range of 130 to 190 km. So each
regional design is compared with the band's proven minimum at the height of that design. The band's design
serves the region as well, and it may have any track. So a regional design is a *gain* only if it has fewer
satellites than that, and where there is none, the band's design is the smallest one for the region too.

**Most layouts need no search.** A Walker Delta flies on m distinct tracks, 360 / (R m) degrees apart
(`geometry/repeating_track.py`). Turned by that angle it is the same constellation at another moment. So a
region at least that wide sees over time everything that the whole band sees: a design covers it exactly if it
covers the band. Only constellations on few tracks can be better for a region than for its band, those with

    m (width of the region) < 360 / R,

and none if the region is as wide as the distance between two crossings of one track. All others with fewer
satellites than the band's minimum have a gap, because the minimum is proven.

**The order of the work.** The inclinations from 0 to 180 degrees are cut into cells. In each, the sizes go
from the bound of `share_bound.py` up to the band's minimum at the lowest height of the cell, and `settle.py`
decides every layout of few tracks. A cell ends at its first design that covers. So for each cell it is proven
how many satellites are needed, or that nothing is smaller than what the band needs.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.band_minimum import BandMinimum, BandSearch
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.settle import Inclinations, settle
from walkersim.synthesis.regional.share_bound import ShareBound

CELL_deg = 2
"""Width of a cell of inclinations, a multiple of that in `share_bound.py`."""
MARGIN_deg = 8
"""How far below the best inclination the band's designs are looked for that fly on their own track."""


@dataclass(frozen=True)
class RegionalGain:
    """A design for the region with fewer satellites than any for the band at the same height."""

    design: RegionalWalker
    band: BandMinimum
    """At the height of the design."""

    @property
    def num_sats_saved(self) -> int:
        """How many satellites fewer than the band needs."""
        return self.band.num_sats - self.design.num_sats

    @property
    def order(self) -> tuple[int, int]:
        """The largest is the best: most satellites saved, then the smallest design."""
        return self.num_sats_saved, -self.design.num_sats


@dataclass(frozen=True)
class WalkerAnswer:
    """What is known of all Walker Deltas on one track for one region."""

    gains: tuple[RegionalGain, ...]
    """The smallest design of each cell of inclinations in which one is a gain."""
    saves_at_most: int
    """Proven, but for the undecided layouts: no regional Walker Delta on this track has more satellites fewer
    than the band's minimum at its own height."""
    undecided: tuple[str, ...]
    """Layouts for which neither a design nor a gap at every choice was found, each with its inclinations."""

    @property
    def best(self) -> RegionalGain | None:
        """The one that saves most, or None if the band's design is the smallest for the region."""
        return max(self.gains, key=lambda gain: gain.order, default=None)


class BandOnTrack:
    """The band's minimum at the heights that a track has at whole multiples of `CELL_deg` of inclination."""

    def __init__(self, track: RepeatingTrack, region: Region, bound: ShareBound) -> None:
        """Search every height at which a satellite can be in view of all places of the region. If the region
        is so wide that no regional Walker Delta can be better, only the heights that its table needs: from 90
        degrees down to a little below the inclination where the lower bound is smallest, and the same
        inclination above 90 degrees."""
        self.cells = [
            first_deg
            for first_deg in range(0, 180, CELL_deg)
            if not math.isinf(bound.between(first_deg, first_deg + CELL_deg))
        ]
        """First inclination of each cell of `CELL_deg` in which a satellite can be in view of all places."""
        borders = {*self.cells, *(first_deg + CELL_deg for first_deg in self.cells)}
        if region.width_deg >= track.crossing_distance_deg:
            below_90, above_90 = (
                round(bound.best_inclination_deg(*side) / CELL_deg) * CELL_deg
                for side in ((0, 90), (90, 180))
            )
            borders = {border for border in borders if below_90 - MARGIN_deg <= border <= 90} | {above_90}
        search = BandSearch(region)
        self.minima = {
            border: search.at(track.orbit_height_m(border)) for border in sorted(borders, reverse=True)
        }
        """`{inclination: minimum}`, the greatest inclination first, which has the greatest height. The
        minimum never falls from there on."""

    def on_its_own_track(self) -> BandMinimum:
        """Return the smallest of the band's designs that also covers where its own track repeats. Of several
        it is the one at the greatest height.

        That is so for a design with the inclination at whose height it was found, or a greater one: its track
        repeats higher up, and what covers at one height covers at every greater one."""
        flown = [
            minimum
            for inclination_deg, minimum in self.minima.items()
            if minimum.design.inclination_deg >= inclination_deg
        ]
        return min(flown, key=lambda minimum: minimum.num_sats)


def search_walkers(
    track: RepeatingTrack,
    region: Region,
    bound: ShareBound,
    band: BandOnTrack,
    only_few_tracks: bool = True,
) -> WalkerAnswer:
    """Find the smallest Walker Delta for the region at each inclination, where it is smaller than the band's.

    Without `only_few_tracks`, also the layouts are searched that see the whole band, which finds nothing more
    and serves as a test of the argument above.
    """
    if only_few_tracks and region.width_deg >= track.crossing_distance_deg:
        return WalkerAnswer((), 0, ())

    def may_be_smaller(num_tracks: int) -> bool:
        return not only_few_tracks or num_tracks * region.width_deg < track.crossing_distance_deg

    gains, undecided, saves_at_most = [], [], 0
    for first_deg in band.cells:
        limit = band.minima[first_deg].num_sats
        fewest = bound.between(first_deg, first_deg + CELL_deg)
        if fewest >= limit:
            continue
        cell = Inclinations(first_deg + CELL_deg / 2, CELL_deg / 2)
        sizes = range(math.ceil(fewest), limit)
        design, left_open = _smallest_in_cell(track, region, cell, sizes, may_be_smaller)
        undecided += left_open
        if design is None:
            continue
        saves_at_most = max(saves_at_most, limit - design.num_sats)
        gain = RegionalGain(design, BandSearch(region).at(design.orbit_height_m))
        if gain.num_sats_saved > 0:
            gains.append(gain)
    return WalkerAnswer(tuple(gains), saves_at_most, tuple(undecided))


def _smallest_in_cell(
    track: RepeatingTrack,
    region: Region,
    cell: Inclinations,
    sizes: range,
    may_be_smaller: Callable[[int], bool],
) -> tuple[RegionalWalker | None, list[str]]:
    """Return the first design that covers, from the smallest size upwards, and the layouts left undecided."""
    undecided = []
    for num_sats in sizes:
        for num_planes in range(1, num_sats + 1):
            sats_per_plane, left_over = divmod(num_sats, num_planes)
            if left_over:
                continue
            for phasing in range(num_planes):
                numbers = (num_planes, sats_per_plane, phasing)
                if not may_be_smaller(track.num_distinct_tracks(*numbers)):
                    continue
                settled = settle(track, region, numbers, cell)
                if settled.design is not None:
                    return settled.design, undecided
                if settled.is_undecided:
                    undecided.append(f"{num_sats}/{num_planes}/{phasing} at {cell}")
    return None, undecided
