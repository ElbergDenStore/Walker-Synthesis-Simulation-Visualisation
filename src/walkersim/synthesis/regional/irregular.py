"""Constellations for a region that are not Walker constellations: satellites chosen from a dense Walker
pattern on repeating tracks, as if all others had been taken away.

They stay in one shell, so they stay together as any shell does. Which satellites to choose is a covering
problem, which `train_cover.py` solves at some places. The exact check then looks for the worst place of the
whole region. If that has a gap, it joins the places and the choice is made again, until the design is proven
to cover.

So each design that is returned does cover. That no smaller one exists is not proven. The search made the
columns `irregular_...` of `data/regional_designs/`. `irregular_search.py` is a later one that finds more.

Separately, `can_spare_a_satellite` decides whether the region can do without one of the satellites of a given
Walker design.
"""

import math
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.train_cover import Train, TrainGrid

PLACES_EVERY_deg = 4.0
LONGER_SEARCH = 4
NUM_LONGER_SEARCHES = 2
"""The lengths of trains that did best are searched again, this much longer."""
MOST_ROUNDS = 40
"""Of the exact check. A choice that still has a gap then is given up."""


class Effort(NamedTuple):
    """How much is tried."""

    lengths: range
    """Numbers of satellites per train. Short trains leave more choices and take longer."""
    num_moves: int
    """Of the first local search with each length."""


FOR_A_PLACE = Effort(range(1, 9), 5000)
FOR_A_REGION = Effort(range(4, 9), 1000)
FOR_A_WIDE_REGION = Effort(range(5, 9), 300)
"""More places to serve make every move slower."""


@dataclass(frozen=True)
class IrregularDesign:
    """Satellites of one shell on repeating tracks, proven to cover a region."""

    track: RepeatingTrack
    inclination_deg: float
    sats_per_train: int
    orbits: tuple[CircularOrbit, ...]
    num_sats_of_pattern: int
    """Of the Walker pattern from which the satellites were chosen."""
    margin_deg: float
    """Proven: every footprint could shrink by this angle, seen from the Earth's centre."""

    @property
    def num_sats(self) -> int:
        """Satellites that are left."""
        return len(self.orbits)

    @property
    def orbit_height_m(self) -> float:
        """The height at which the track repeats."""
        return self.track.orbit_height_m(self.inclination_deg)


def search_irregular(track: RepeatingTrack, region: Region, inclination_deg: float) -> IrregularDesign | None:
    """Return the smallest design found at one inclination, or None if none was proven to cover."""
    lengths, num_moves = FOR_A_REGION
    if region.width_deg == 0:
        lengths, num_moves = FOR_A_PLACE
    elif region.width_deg >= track.crossing_distance_deg:
        lengths, num_moves = FOR_A_WIDE_REGION
    searches = [_TrainSearch(track, region, inclination_deg, length) for length in lengths]
    designs = [search.design(num_moves) for search in searches]
    most_hopeful = sorted(searches, key=lambda search: search.smallest_met)[:NUM_LONGER_SEARCHES]
    designs += [search.design(LONGER_SEARCH * num_moves) for search in most_hopeful]
    return min(filter(None, designs), key=lambda design: design.num_sats, default=None)


class _TrainSearch:
    """The search with trains of one length."""

    def __init__(
        self, track: RepeatingTrack, region: Region, inclination_deg: float, sats_per_train: int
    ) -> None:
        self._track, self._region, self._inclination_deg = track, region, inclination_deg
        self._sats_per_train = sats_per_train
        self._grid = TrainGrid(track, region, inclination_deg, sats_per_train, places_on_the_edge(region))
        self._random = np.random.default_rng(0)
        self._trains: list[Train] = []
        self.smallest_met = math.inf
        """Satellites of the smallest proven design."""

    def design(self, num_moves: int) -> IrregularDesign | None:
        """Search on from the last choice and return a design that is proven to cover."""
        for round_number in range(MOST_ROUNDS):
            if not self._grid.can_serve_every_place:
                return None
            moves = num_moves if round_number == 0 else num_moves // 10
            self._trains = self._grid.completed(self._trains)
            self._trains = self._grid.with_fewer(self._trains, moves, self._random)
            orbits = self._grid.orbits(self._trains)
            worst = worst_point_of_region(
                orbits, self._track, self._region, sats_per_track=self._sats_per_train, tolerance_deg=0.02
            )
            if worst.lower_bound >= 0:
                self.smallest_met = min(self.smallest_met, len(orbits))
                return IrregularDesign(
                    self._track,
                    self._inclination_deg,
                    self._sats_per_train,
                    tuple(orbits),
                    self._grid.num_sats_of_grid,
                    math.degrees(worst.lower_bound),
                )
            self._grid.add_places([(math.degrees(worst.latitude), math.degrees(worst.longitude))])
        return None


def places_on_the_edge(region: Region) -> list[tuple[float, float]]:
    """Return places all along the edge of a region, `(latitude, longitude)` in degrees. Gaps inside it come
    later, from the exact check."""
    (south, north), (west, east) = region.latitude_range_deg, region.longitude_range_deg
    latitudes, longitudes = (
        np.unique(np.linspace(first, last, math.ceil((last - first) / PLACES_EVERY_deg) + 1)).tolist()
        for first, last in ((south, north), (west, east))
    )
    return [
        (latitude, longitude)
        for latitude in latitudes
        for longitude in longitudes
        if latitude in (south, north) or longitude in (west, east)
    ]


def can_spare_a_satellite(walker: RegionalWalker, region: Region) -> bool | None:
    """Return whether a Walker design still covers the region after one of its satellites is taken away. None
    if the exact check did not decide it.

    Satellites on one track do the same one after the other, so one of each track stands for all.
    """
    orbits, by_track = walker.orbits, {}
    for number, orbit in enumerate(orbits):
        by_track.setdefault(_track_number(walker, orbit), number)
    is_open = False
    for number in by_track.values():
        others = orbits[:number] + orbits[number + 1 :]
        worst = worst_point_of_region(others, walker.track, region, tolerance_deg=1.0, stop_at_gap=True)
        if worst.lower_bound >= 0:
            return True
        is_open |= worst.margin >= 0
    return None if is_open else False


def _track_number(walker: RegionalWalker, orbit: CircularOrbit) -> int:
    """Return on which of the distinct tracks of a Walker design a satellite flies."""
    crossing = orbit.ascending_node_rad - math.radians(walker.first_node_deg)
    crossing += walker.track.days_per_turn * orbit.argument_of_latitude_rad
    distance = 2 * math.pi / walker.track.turns / walker.num_tracks
    return round(crossing / distance) % walker.num_tracks
