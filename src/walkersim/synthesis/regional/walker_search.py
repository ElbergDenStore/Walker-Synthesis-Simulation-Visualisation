"""The smallest Walker Delta for a region on a repeating track, against the smallest one for the whole band.

**What is compared.** On one track the inclination decides the height, over a range of 130 to 190 km. So each
regional design is compared with the band's proven minimum at the height of that design. The band's design
serves the region as well, and it may have any track. So a regional design is a *gain* only if it has fewer
satellites than that, and where there is none, nothing at that height is smaller than the band's design. That
does not make it the smallest on the track: another inclination is another height.

**A wide region sees what the band sees.** After R turns of the satellites and D of the Earth a track repeats.
After each single turn the satellites stand among their orbits as before, and the Earth has turned on by 360 D
/ R degrees. So a gap at some latitude comes back at the same latitude and R longitudes, 360 / R degrees
apart. A region that reaches over 360 / R degrees of longitude *at every one of its latitudes* has one of
them. So it is covered exactly if the band is. This holds for every constellation of circular orbits with one
height and one inclination, a Delta, a Star or an irregular one, in any field that is alike at all longitudes.
A box of latitudes and longitudes that wide is such a region. A country that is wide in the middle and narrow
at its ends is not. It is searched as a stack of strips of latitude (`outlines.py`), and in what follows its
width is that of its narrowest strip.

**Most layouts need no search.** A Walker Delta that flies on m distinct tracks, 360 / (R m) degrees apart
(`geometry/repeating_track.py`), is the same constellation again after a turn by that angle, at another
moment. So for a Delta a box of 360 / (R m) degrees is wide enough, and only those on few tracks can be better
for a region than for its band:

    m (width of the region) < 360 / R.

All others with fewer satellites than the band's minimum have a gap, because the minimum is proven.

**The order of the work.** The inclinations from 0 to 180 degrees are cut into cells. In each, the sizes go
from the bound of `share_bound.py` up to the band's minimum at the lowest height of the cell, and `settle.py`
decides every layout of few tracks. A cell ends at its first design that covers. So for each *cell* it is
proven how many satellites are needed, or that nothing is smaller than what the band needs at its lowest
height. Lower in the cell, where the band needs more, a design of the same size or a larger one may save more:
`WalkerAnswer.saves_at_most` is the limit for that. If the band's minimum is undecided at some height, the
number used is too large, and so is the limit, never too small.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import NamedTuple

from walkersim.exact_coverage.region_check import Area
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.band_minimum import BandMinimum, BandSearch
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.settle import Inclinations, Numbers, settle
from walkersim.synthesis.regional.share_bound import ShareBound

SEARCH_CELL_deg = 2
"""Width of a cell of inclinations, a multiple of `CELL_deg` in `share_bound.py`."""
BELOW_BEST_deg = 8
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


class OpenLayout(NamedTuple):
    """A layout for which neither a design nor a gap at every choice of inclination and place was found."""

    numbers: Numbers
    cell: Inclinations

    @property
    def num_sats(self) -> int:
        """Satellites in the constellation."""
        return self.numbers.num_planes * self.numbers.sats_per_plane


@dataclass(frozen=True)
class WalkerAnswer:
    """What is known of all Walker Deltas on one track for one region."""

    gains: tuple[RegionalGain, ...]
    """From each cell of inclinations the first design found of the smallest size that covers, if that is a
    gain."""
    designs: dict[int, RegionalWalker]
    """`{first inclination of a cell: design}`: the same, also where it is no gain."""
    saves_at_most: int
    """Proven, but for the undecided layouts: no regional Walker Delta on this track has more satellites fewer
    than the band's minimum at its own height."""
    undecided: tuple["OpenLayout", ...]
    """Layouts that were too close to call."""

    @property
    def best(self) -> RegionalGain | None:
        """The one that saves most, or None if the band's design is the smallest for the region."""
        return max(self.gains, key=lambda gain: gain.order, default=None)


class BandOnTrack:
    """The band's minimum at the heights that a track has at whole multiples of `SEARCH_CELL_deg` of
    inclination."""

    def __init__(self, track: RepeatingTrack, region: Area, bound: ShareBound) -> None:
        """Search every height at which a satellite can be in view of all places of the region. If the region
        is so wide that no regional Walker Delta can be better, only the heights that its table needs: from 90
        degrees down to a little below the inclination where the lower bound is smallest, and the
        inclination above 90 degrees where it is smallest."""
        self.cells = [
            first_deg
            for first_deg in range(0, 180, SEARCH_CELL_deg)
            if not math.isinf(bound.between(first_deg, first_deg + SEARCH_CELL_deg))
        ]
        """First inclination of each cell of `SEARCH_CELL_deg` in which a satellite can be in view of all
        places."""
        borders = {*self.cells, *(first_deg + SEARCH_CELL_deg for first_deg in self.cells)}
        if region.narrowest_deg >= track.crossing_distance_deg:
            below_90, above_90 = (
                round(bound.best_inclination_deg(*side) / SEARCH_CELL_deg) * SEARCH_CELL_deg
                for side in ((0, 90), (90, 180))
            )
            borders = {border for border in borders if below_90 - BELOW_BEST_deg <= border <= 90} | {above_90}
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
    region: Area,
    bound: ShareBound,
    band: BandOnTrack,
    only_few_tracks: bool = True,
) -> WalkerAnswer:
    """Find the smallest Walker Delta for the region at each inclination, where it is smaller than the band's.

    Without `only_few_tracks`, also the layouts are searched that see the whole band, which finds nothing more
    and serves as a test of the argument above.
    """
    if only_few_tracks and region.narrowest_deg >= track.crossing_distance_deg:
        return WalkerAnswer((), {}, 0, ())

    may_be_smaller = may_beat_its_band(track, region) if only_few_tracks else lambda num_tracks: True
    gains, designs, undecided, saves_at_most = [], {}, [], 0
    for first_deg in band.cells:
        limit = band.minima[first_deg].num_sats
        fewest = bound.between(first_deg, first_deg + SEARCH_CELL_deg)
        if fewest >= limit:
            continue
        cell = Inclinations(first_deg + SEARCH_CELL_deg / 2, SEARCH_CELL_deg / 2)
        sizes = range(math.ceil(fewest), limit)
        design, left_open = smallest_in_cell(track, region, cell, sizes, may_be_smaller)
        undecided += left_open
        if design is None:
            continue
        designs[first_deg] = design
        saves_at_most = max(saves_at_most, limit - design.num_sats)
        gain = RegionalGain(design, BandSearch(region).at(design.orbit_height_m))
        if gain.num_sats_saved > 0:
            gains.append(gain)
    return WalkerAnswer(tuple(gains), designs, saves_at_most, tuple(undecided))


def may_beat_its_band(track: RepeatingTrack, region: Area) -> Callable[[int], bool]:
    """Return whether a Delta on so many distinct tracks can cover the region and not its band."""
    return lambda num_tracks: num_tracks * region.narrowest_deg < track.crossing_distance_deg


def smallest_in_cell(
    track: RepeatingTrack,
    region: Area,
    cell: Inclinations,
    sizes: range,
    may_be_smaller: Callable[[int], bool],
) -> tuple[RegionalWalker | None, list[OpenLayout]]:
    """Return the first design that covers, from the smallest size upwards, and the layouts left undecided."""
    undecided = []
    for num_sats in sizes:
        for num_planes in range(1, num_sats + 1):
            sats_per_plane, left_over = divmod(num_sats, num_planes)
            if left_over:
                continue
            for phasing in range(num_planes):
                numbers = Numbers(num_planes, sats_per_plane, phasing)
                if not may_be_smaller(track.num_distinct_tracks(*numbers)):
                    continue
                settled = settle(track, region, numbers, cell)
                if settled.design is not None:
                    return settled.design, undecided
                if settled.is_undecided:
                    undecided.append(OpenLayout(numbers, cell))
    return None, undecided
