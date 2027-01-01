"""Does a Walker Delta of given numbers T/P/F cover a region from a repeating track, at any inclination and
any place over the Earth? Either a design that does, or the proof that none does.

Two angles are open: the inclination, taken in cells, and the longitude of the first node, the *offset*. With
m distinct tracks (`geometry/repeating_track.py`), a turn by 360 / (R m) degrees gives the same tracks again,
so offsets from 0 to that are all there are.

**A gap settles many offsets.** Let a place at the longitude L have a gap of depth g when the offset is x: its
highest satellite is missing by the angle g. Turning the constellation by y puts the same gap at L + y. So all
offsets for which that is a longitude of the region are settled as well, which are as many as the region is
wide. And a place a little further along the parallel has the gap too, as long as it is nearer than g divided
by the rate of the margin (`margin.py`).

**And it settles many inclinations.** Tilting an orbit by an angle moves each satellite by that angle or less.
So for all inclinations within h of the one looked at, the gap is at least g less h times the rate. The height
of the orbit changes with the inclination too. The satellites are therefore put at the greatest height in the
cell: a gap there is a gap at every lower height (docs/certificate.md, "The exact check").

**The order of the work.** In the middle of a cell of inclinations, random places and moments are looked at
for the offsets that are still open, which settles most cells. Otherwise each of many open offsets is given a
place that is moved to where its satellites stand lower, for as long as that settles more. Then one offset
goes through the exact check, which shows that it covers or meets a gap. What is still open is looked at in
two cells of half the width.
"""

import math
from collections import deque
from dataclasses import dataclass, replace

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.region_check import PatternOverEarth, Region, geometry_over_earth
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.designs import RegionalWalker, delta_over_earth

PLACES_PER_LOOK, LOOKS = 256, 2
"""The random places with which each cell begins."""
OFFSETS_PER_LOOK, PLACES_PER_OFFSET = 128, 48
STEPS_DOWNWARDS, TRIES_PER_STEP, FIRST_STEP = 9, 8, math.radians(1.5)
"""How deep gaps are looked for."""
MOST_DEEP_LOOKS = 300
"""Such looks go on in a cell while at least half of the gaps are more than twice as deep as what the tilt may
take away. All numbers up to here affect only the speed."""
NARROWEST_CELL_deg = 1e-4
"""A cell so narrow that is still open is undecided."""
LARGEST_CHECK_deg = 0.3
"""Above this half width of a cell, the exact check is not worth its time: the gaps it finds are mostly too
shallow to settle the cell."""
DECIMALS = (2, 3, 4, 6)
"""Of the two angles of a design. The fewest with which it still covers."""


@dataclass(frozen=True)
class Inclinations:
    """A cell of inclinations."""

    middle_deg: float
    half_width_deg: float

    @property
    def halves(self) -> list["Inclinations"]:
        """The cell cut in two."""
        half = self.half_width_deg / 2
        return [Inclinations(self.middle_deg - half, half), Inclinations(self.middle_deg + half, half)]


@dataclass(frozen=True)
class Settled:
    """What is known of one T/P/F in one cell of inclinations."""

    design: RegionalWalker | None
    """One that is proven to cover the region, if there is one."""
    is_undecided: bool = False
    """Whether neither a design nor a gap for every choice was found."""


def settle(
    track: RepeatingTrack,
    region: Region,
    numbers: tuple[int, int, int],
    inclinations: Inclinations,
) -> Settled:
    """Look for a design with these numbers (planes, satellites per plane, phasing) in a cell of inclinations,
    or show that every one has a gap."""
    every_offset = OpenOffsets(2 * math.pi / track.turns / track.num_distinct_tracks(*numbers))
    random = np.random.default_rng(0)
    inclinations = _without_rings_over_the_equator(track, region, numbers, inclinations, random)
    open_cells = deque([(inclinations, every_offset)])
    is_undecided = False
    while open_cells:
        cell, offsets = open_cells.popleft()  # the widest first, which meet a covering design soonest
        look = _Look(track, region, numbers, cell, random)
        offsets = look.at_random_places(offsets)
        for _ in range(MOST_DEEP_LOOKS):
            if not offsets.pieces:
                break
            offsets, gaps_are_deep = look.at_deep_gaps(offsets)
            if not gaps_are_deep:
                break
        if offsets.pieces and cell.half_width_deg <= LARGEST_CHECK_deg:
            design, offsets = look.at_one_offset(offsets)
            if design is not None:
                return Settled(design)
        if not offsets.pieces:
            continue
        if cell.half_width_deg < NARROWEST_CELL_deg:
            is_undecided = True
            continue
        open_cells += [(half, offsets) for half in cell.halves]
    return Settled(None, is_undecided)


def _without_rings_over_the_equator(
    track: RepeatingTrack,
    region: Region,
    numbers: tuple[int, int, int],
    inclinations: Inclinations,
    random: np.random.Generator,
) -> Inclinations:
    """Return what is left of a cell that begins at 0 or ends at 180 degrees, if all orbits over the equator
    itself leave a gap.

    There all planes are one ring, which passes every place the same way again and again, whatever the
    offset. So one gap settles every offset, and by its depth also the inclinations near by. Without this
    step each offset would be settled for itself, which takes very long if the gap is shallow."""
    first_deg = inclinations.middle_deg - inclinations.half_width_deg
    last_deg = inclinations.middle_deg + inclinations.half_width_deg
    if first_deg > 0 and last_deg < 180:
        return inclinations
    ring = Inclinations(0.0 if first_deg <= 0 else 180.0, 0.0)
    settled_deg = _Look(track, region, numbers, ring, random, track.orbit_height_m(last_deg)).lasts_deg()
    if first_deg <= 0:
        first_deg = min(settled_deg, last_deg - NARROWEST_CELL_deg)
    else:
        last_deg = max(180 - settled_deg, first_deg + NARROWEST_CELL_deg)
    return Inclinations((first_deg + last_deg) / 2, (last_deg - first_deg) / 2)


class OpenOffsets:
    """The offsets, from 0 to a period, for which no gap is known yet. Angles in radians."""

    def __init__(self, period: float, pieces: list[tuple[float, float]] | None = None) -> None:
        self.period = period
        self.pieces = [(0.0, period)] if pieces is None else pieces
        """First and last offset of each piece."""

    def without(self, first: np.ndarray, last: np.ndarray) -> "OpenOffsets":
        """Return what is left without the ranges from `first` to `last`, `[range]`, and those a whole number
        of periods away."""
        if (last - first >= self.period).any():
            return OpenOffsets(self.period, [])
        first, last = first % self.period, last - (first // self.period) * self.period
        ranges = sorted(
            [*zip(first.tolist(), last.tolist(), strict=True)]
            + [*zip((first - self.period).tolist(), (last - self.period).tolist(), strict=True)]
        )
        pieces = []
        for start, end in self.pieces:
            for from_here, to_here in ranges:
                if to_here <= start:
                    continue
                if from_here >= end:
                    break
                if from_here > start:
                    pieces.append((start, from_here))
                start = to_here
            if start < end:
                pieces.append((start, end))
        return OpenOffsets(self.period, pieces)

    def random_ones(self, count: int, random: np.random.Generator) -> np.ndarray:
        """Return open offsets, the same number from each piece, and more or less `count`."""
        per_piece = max(count // len(self.pieces), 1)
        first, last = np.array(self.pieces).T
        return (first + random.random((per_piece, len(first))) * (last - first)).ravel()

    @property
    def middle_of_widest(self) -> float:
        """The middle of the widest open piece."""
        first, last = max(self.pieces, key=lambda piece: piece[1] - piece[0])
        return (first + last) / 2


class _Look:
    """The constellation in the middle of a cell of inclinations, for every offset."""

    def __init__(
        self,
        track: RepeatingTrack,
        region: Region,
        numbers: tuple[int, int, int],
        cell: Inclinations,
        random: np.random.Generator,
        greatest_height_m: float | None = None,
    ) -> None:
        """The satellites are at the greatest height that the track has in the cell, unless given."""
        self._region, self._random = region, random
        self._walker = RegionalWalker(track, *numbers, inclination_deg=cell.middle_deg, first_node_deg=0.0)
        if greatest_height_m is None:
            greatest_height_m = track.orbit_height_m(min(cell.middle_deg + cell.half_width_deg, 180.0))
        self._pattern = PatternOverEarth(delta_over_earth(self._walker, greatest_height_m), track)
        self._geometry = geometry_over_earth(EARTH_RADIUS_EQUATOR_m + greatest_height_m, region, track)
        ranges_deg = [
            region.latitude_range_deg,
            region.longitude_range_deg,
            (0.0, 360 * track.turns * self._walker.num_tracks / self._walker.num_sats),
        ]
        self._ranges = np.radians(ranges_deg).T
        """First and last latitude, longitude and phase, `[2, 3]`."""
        # Only the satellites move when the orbits tilt, so the rate is without the turning of the Earth.
        tilt = math.radians(cell.half_width_deg)
        self._lost_by_tilt = self._geometry.rate_per_orbit_angle * tilt

    def at_random_places(self, offsets: OpenOffsets) -> OpenOffsets:
        """Return the offsets that are still open after a look at random places and phases."""
        first, last = self._ranges
        for _ in range(LOOKS):
            offset = offsets.random_ones(PLACES_PER_LOOK, self._random)
            places = first + self._random.random((len(offset), 3)) * (last - first)
            places[0::3, 0], places[1::3, 0] = first[0], last[0]  # where most gaps are
            latitude, longitude, phase = places.T
            offsets = self._without_gaps_at(offsets, offset, latitude, longitude, phase)
            if not offsets.pieces:
                break
        return offsets

    def at_deep_gaps(self, offsets: OpenOffsets) -> tuple[OpenOffsets, bool]:
        """Look for deep gaps with many open offsets. Returns the offsets that are then still open, and
        whether most of the gaps were so deep that more of such looks are worth their time."""
        offset = offsets.random_ones(OFFSETS_PER_LOOK, self._random)
        places, margin = self._deep_gaps(offset)
        are_deep = float(np.median(margin)) < -2 * self._lost_by_tilt
        return self._without_gaps_at(offsets, offset, *places.T), are_deep

    def at_one_offset(self, offsets: OpenOffsets) -> tuple[RegionalWalker | None, OpenOffsets]:
        """Decide one of the open offsets by the exact check. Returns a covering design near it, if there is
        one, and the offsets that are then still open."""
        offset = offsets.middle_of_widest
        design = replace(self._walker, first_node_deg=math.degrees(offset))
        worst = design.worst_point(self._region, tolerance_deg=1.0, stop_at_gap=True)
        if worst.lower_bound >= 0:
            return _rounded_as_far_as_it_covers(design, self._region), offsets
        met = np.array([[worst.latitude], [worst.longitude], [worst.phase]])
        return None, self._without_gaps_at(offsets, np.array([offset]), *met)

    def lasts_deg(self) -> float:
        """Return by how many degrees the orbits may tilt before a gap of the constellation with the offset 0
        may close. 0 if none is found."""
        _, margin = self._deep_gaps(np.zeros(OFFSETS_PER_LOOK))
        return math.degrees(max(-margin.min(), 0.0) / self._geometry.rate_per_orbit_angle) * (1 - 1e-9)

    def _deep_gaps(self, offset: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Look for a deep gap with each offset, `[offset]`, and return its place `[offset, (latitude,
        longitude, phase)]` and its margin.

        Of some random places the one with the lowest margin is taken, and moved by random steps to where the
        satellites stand lower. This may miss the deepest gap, which only costs time."""
        first, last = self._ranges
        places = first + self._random.random((len(offset), PLACES_PER_OFFSET, 3)) * (last - first)
        places[:, 0::3, 0], places[:, 1::3, 0] = first[0], last[0]  # where most gaps are
        place, margin = self._lowest(offset, places)
        step = FIRST_STEP
        for _ in range(STEPS_DOWNWARDS):
            moves = step * self._random.normal(size=(len(offset), TRIES_PER_STEP, 3))
            tries = place[:, None] + moves
            tries[..., :2] = np.clip(tries[..., :2], first[:2], last[:2])
            tried, its_margin = self._lowest(offset, tries)
            is_lower = its_margin < margin
            place = np.where(is_lower[:, None], tried, place)
            margin = np.minimum(margin, its_margin)
            step /= 2
        return place, margin

    def _lowest(self, offset: np.ndarray, places: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return the place of lowest margin for each offset, `[offset, 3]`, among `[offset, place, 3]`, and
        that margin."""
        offsets = np.repeat(offset, places.shape[1])
        margin = self._margin(offsets, places.reshape(-1, 3)).reshape(places.shape[:2])
        each, lowest = np.arange(len(offset)), margin.argmin(axis=1)
        return places[each, lowest], margin[each, lowest]

    def _margin(self, offset: np.ndarray, places: np.ndarray) -> np.ndarray:
        """Return the margin at places `[place, (latitude, longitude, phase)]`, each with its offset."""
        # Turning the constellation to the east is turning the places to the west.
        points = places.copy()
        points[:, 1] -= offset
        return self._geometry.margin(self._pattern.highest_satellite(points))

    def _without_gaps_at(
        self,
        offsets: OpenOffsets,
        offset: np.ndarray,
        latitude: np.ndarray,
        longitude: np.ndarray,
        phase: np.ndarray,
    ) -> OpenOffsets:
        """Return the offsets that are open after a look at these places, `[place]`, each with its offset."""
        margin = self._margin(offset, np.stack([latitude, longitude, phase], axis=1)) + self._lost_by_tilt
        is_gap = margin < 0
        if not is_gap.any():
            return offsets
        offset, longitude = offset[is_gap], longitude[is_gap]
        along_parallel = self._geometry.rate_per_ground_angle * np.cos(latitude[is_gap])
        further = np.minimum(-margin[is_gap] / np.maximum(along_parallel, 1e-12), np.pi) * (1 - 1e-9)
        west, east = np.radians(self._region.longitude_range_deg)
        return offsets.without(offset - (longitude - west) - further, offset + (east - longitude) + further)


def _rounded_as_far_as_it_covers(design: RegionalWalker, region: Region) -> RegionalWalker:
    """Return a design that covers with as few decimals as it is still proven to cover with."""
    for decimals in DECIMALS:
        rounded = replace(
            design,
            inclination_deg=round(design.inclination_deg, decimals),
            first_node_deg=round(design.first_node_deg, decimals),
        )
        if rounded.worst_point(region, tolerance_deg=1.0, stop_at_gap=True).lower_bound >= 0:
            return rounded
    return design
