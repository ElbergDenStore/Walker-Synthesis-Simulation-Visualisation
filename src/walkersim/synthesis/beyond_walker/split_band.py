"""Two shells that slip past each other, one for each part of a band: what the cheapest pair costs.

**Which shells.** Two shells that slip past each other in both ways: their planes turn against each other,
and their satellites run ahead of each other along the orbits. Shells of one height and two inclinations do,
and so do most shells of two heights. **Not** among them are shells of two heights whose inclinations are
matched so that their planes turn alike. They can help each other, and `exact_coverage/planes_in_step.py` is
for them.

**Why they cannot help each other.** Sooner or later every position of one shell meets every position of the
other. So if at some latitude the first shell alone leaves a gap now and then, and the second one too, the two
gaps come together one day. Hence **each latitude must be served by one of the shells alone**, and in the best
case the two share out the band: one serves it up to some latitude, the other one from there. (That one shell
serves both ends and the other the middle is not looked at.)

**What is compared.** At equal heights the two numbers of satellites are added. If the heights differ, a
satellite higher up is worth more. So each number is divided by what one shell of that height needs for the
whole band:

    cost = n_1 / N_1 + n_2 / N_2.

If the cost is 1 or more, one of the two single shells is at least as cheap as the pair, whatever a satellite
costs at each height. If it is below 1, there are prices at which the pair is the cheapest.

**The proof for every border.** What a part of the band needs never falls as the part grows. So for all
borders between a and b the pair needs at least the minimum up to a and the minimum from b. The borders are
bisected until that alone shows that no pair is worth it and none is much cheaper than the best one met, or
the interval is `FINEST_deg` wide.
"""

import heapq
from functools import cache
from typing import NamedTuple

from walkersim.exact_coverage.region_check import Region
from walkersim.synthesis.regional.band_minimum import BandMinimum, BandSearch

FINEST_deg = 0.2
CLOSE_ENOUGH = 0.05
"""Once no pair is worth it, the cheapest one need not be known better than this."""


class Pair(NamedTuple):
    """Two shells that share out a band."""

    border_deg: float
    """The first serves the band up to this latitude, the second from there."""
    first: BandMinimum
    second: BandMinimum
    cost: float
    at_least: float
    """Proven for shells that slip in both ways: no pair of Walker shells at these heights that shares out the
    band costs less."""
    is_proven: bool
    """Whether every minimum that was used is."""


class BandParts:
    """The smallest shells for parts of one band, each calculated once."""

    def __init__(self, latitude_range_deg: tuple[float, float], min_elevation_deg: float) -> None:
        """The latitudes must be on one side of the equator; a band on both sides needs what its farther side
        needs from the equator on."""
        self.latitude_range_deg, self._min_elevation_deg = latitude_range_deg, min_elevation_deg
        self.minimum = cache(self._minimum)

    def _minimum(self, south_deg: float, north_deg: float, orbit_height_m: float) -> BandMinimum:
        part = Region((south_deg, north_deg), (0.0, 0.0), self._min_elevation_deg)
        return BandSearch(part).at(orbit_height_m)


def cheapest_pair(parts: BandParts, first_height_m: float, second_height_m: float) -> Pair:
    """Return the cheapest way to share out a band between a shell for its first latitudes and one for the
    rest."""
    south_deg, north_deg = parts.latitude_range_deg
    whole = [
        parts.minimum(south_deg, north_deg, height_m).num_sats
        for height_m in (first_height_m, second_height_m)
    ]
    asked = [parts.minimum(south_deg, north_deg, height_m) for height_m in (first_height_m, second_height_m)]

    def first(border_deg: float) -> BandMinimum:
        asked.append(parts.minimum(south_deg, border_deg, first_height_m))
        return asked[-1]

    def second(border_deg: float) -> BandMinimum:
        asked.append(parts.minimum(border_deg, north_deg, second_height_m))
        return asked[-1]

    def cost(up_to_deg: float, from_deg: float) -> float:
        return first(up_to_deg).num_sats / whole[0] + second(from_deg).num_sats / whole[1]

    best_cost, best_deg = min((cost(border, border), border) for border in (south_deg, north_deg))
    open_intervals = [(cost(south_deg, north_deg), south_deg, north_deg)]
    while True:
        at_least, low_deg, high_deg = heapq.heappop(open_intervals)
        is_decided = at_least >= max(1.0, best_cost - CLOSE_ENOUGH)
        if is_decided or at_least >= best_cost or high_deg - low_deg <= FINEST_deg:
            break
        middle_deg = round((low_deg + high_deg) / 2, 3)
        best_cost, best_deg = min((best_cost, best_deg), (cost(middle_deg, middle_deg), middle_deg))
        for interval in ((low_deg, middle_deg), (middle_deg, high_deg)):
            heapq.heappush(open_intervals, (cost(*interval), *interval))
    return Pair(
        best_deg,
        first(best_deg),
        second(best_deg),
        best_cost,
        min(at_least, best_cost),
        all(minimum.is_proven for minimum in asked),
    )
