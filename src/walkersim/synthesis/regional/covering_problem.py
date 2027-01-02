"""The fewest satellites that always cover a region, as a covering problem on a grid.

**Shifts instead of moments.** To wait is the same as to move every satellite on along its orbit. For a whole
band of latitudes, to go to another longitude is the same as to turn every orbital plane back. So what a place
sees at some moment is what it sees from the constellation *shifted* by two angles: the nodes by one and the
places along the orbit by another. The region is always covered exactly if the constellation covers each of
its places after every shift.

**Copies of a group.** To make the problem small, the constellation is put together from k equal parts. Each
is the same group of satellites, moved by two angles of its own:

- for a band, a Walker Delta of g satellites. One copy is that Delta. Two or more are in general no Walker
  constellation any more, and with g = 1 every satellite stands for itself;
- for a region on a repeating ground track, a *train*: g satellites that follow each other on one track at
  equal distances. (Another group would not look the same again from the region.)

A group looks the same after some shifts, and only the shifts up to those have to be looked at. They are the
grid of `CoveringProblem`: rows and steps. For a track there is one row, the steps are moments, and the
tracks between two crossings of the equator are the `kinds` of copies. Shells that are locked to each other
(`exact_coverage/several_shells.py`) give kinds of their own.

**The sets.** `is_covered[kind, place, row, step]` says whether the copy of a kind, moved by a row and a step,
serves a place at the first moment. The same copy serves it after the shift p exactly if the entry at p + its
own shift is true. So one array holds the sets of all copies.

The grid only has to *find* a design. Nothing between its places and steps is looked at here, so what comes
out can have gaps. `push_apart.py` closes small ones, and the exact check decides (`proof`).
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import cached_property
from itertools import product

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.exact_coverage.margin import margin_geometry
from walkersim.exact_coverage.region_check import Region
from walkersim.exact_coverage.worst_point import Pattern, WorstPoint

PLACES_EVERY_deg = 4.0
"""Of latitude and of longitude, for the grid."""
SMALLEST_NUMBER_OF_PLACES = 4
"""From edge to edge of a region that is not a single parallel or meridian."""

Proof = Callable[[Sequence[CircularOrbit]], WorstPoint]


@dataclass(frozen=True)
class Shell:
    """One height and one inclination, which copies can be put into."""

    inclination_deg: float
    orbit_radius_m: Callable[[float], float]
    """From the inclination in degrees. On a track the height depends on it."""
    turns_per_turn: float = 1.0
    """Turns of these satellites for each turn of the first shell."""


@dataclass(frozen=True)
class Copies:
    """Where the copies of a group are: one shell, node and place along the orbit for each, in radians."""

    shells: np.ndarray
    nodes: np.ndarray
    along: np.ndarray

    def __len__(self) -> int:
        return len(self.shells)


@dataclass(frozen=True)
class CoveringProblem:
    """What must be covered, and the copies it can be covered with. `bands_and_tracks.py` makes them."""

    region: Region
    shells: tuple[Shell, ...]
    group_nodes: np.ndarray
    """`[shell, satellite]`: the satellites of a copy, relative to its own node. In radians."""
    group_along: np.ndarray
    """`[shell, satellite]`: the same for the places along the orbit."""
    kinds: tuple[tuple[int, float], ...]
    """Shell and node of each kind of copy."""
    row_shift: tuple[float, float]
    """Node and phase from the first row to the one after the last, in radians. The phase is how far the
    satellites of the first shell have moved."""
    step_shift: tuple[float, float]
    """The same for the steps."""
    spacing_deg: float
    """About how far apart rows and steps are."""
    proof: Proof
    """The exact check for constellations made of such copies."""
    earth_turn_per_phase: float
    """How far the Earth turns under the planes while the phase grows by one. The proof counts longitudes
    over the Earth. 0 for a band, where they are counted among the orbits."""

    @cached_property
    def places(self) -> np.ndarray:
        """`[place, (latitude, longitude)]` of the grid, in radians."""
        return places_of(self.region, PLACES_EVERY_deg, SMALLEST_NUMBER_OF_PLACES)

    @cached_property
    def is_covered(self) -> np.ndarray:
        """`[kind, place, row, step]`: the sets, as said above."""
        nodes, phases = self.shift(*self._fractions())
        covered = np.zeros((len(self.kinds), len(self.places), nodes.size), dtype=bool)
        for number, (shell, node) in enumerate(self.kinds):
            pattern = self.pattern(self.orbits(Copies(np.array([shell]), np.array([node]), np.zeros(1))))
            for place, (latitude, longitude) in enumerate(self.places):
                seen_from = np.full(nodes.size, latitude), longitude - nodes.ravel(), phases.ravel()
                covered[number, place] = self.margins(pattern, np.stack(seen_from, axis=1)) >= 0
        return covered.reshape(*covered.shape[:2], *nodes.shape)

    @property
    def sats_per_copy(self) -> int:
        """Satellites of the group."""
        return self.group_nodes.shape[1]

    @property
    def num_points(self) -> int:
        """Places times shifts of the grid: what has to be covered."""
        return self.is_covered[0].size

    def shift(self, rows: np.ndarray, steps: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return node and phase of shifts given as fractions of all rows and of all steps."""
        return tuple(
            rows * row + steps * step for row, step in zip(self.row_shift, self.step_shift, strict=True)
        )

    def copies_at(self, chosen: Sequence[tuple[int, int, int]]) -> Copies:
        """Return the copies at some `(kind, row, step)` of the grid."""
        kinds, rows, steps = np.array(chosen).T
        nodes, phases = self.shift(rows / self.is_covered.shape[2], steps / self.is_covered.shape[3])
        shells = np.array([self.kinds[kind][0] for kind in kinds])
        nodes = nodes + np.array([self.kinds[kind][1] for kind in kinds])
        return Copies(
            shells, nodes, phases * np.array([self.shells[shell].turns_per_turn for shell in shells])
        )

    def satellites(self, copies: Copies) -> Copies:
        """Return every satellite of the copies, one copy after the other."""
        return Copies(
            np.repeat(copies.shells, self.sats_per_copy),
            (copies.nodes[:, None] + self.group_nodes[copies.shells]).ravel(),
            (copies.along[:, None] + self.group_along[copies.shells]).ravel(),
        )

    def orbits(self, copies: Copies) -> list[CircularOrbit]:
        """Return the orbit of every satellite. Nodes are counted from Greenwich at the first moment."""
        sats = self.satellites(copies)
        return [
            CircularOrbit(
                self.shells[shell].orbit_radius_m(self.shells[shell].inclination_deg),
                math.radians(self.shells[shell].inclination_deg),
                float(node % (2 * np.pi)),
                float(along % (2 * np.pi)),
            )
            for shell, node, along in zip(sats.shells, sats.nodes, sats.along, strict=True)
        ]

    def pattern(self, orbits: Sequence[CircularOrbit]) -> list[tuple[Pattern, float]]:
        """Return the satellites of each height as a function of the phase, with their turns per turn."""
        found = []
        for shell in self.shells:
            radius_m = shell.orbit_radius_m(shell.inclination_deg)
            at_this_height = [orbit for orbit in orbits if orbit.radius_m == radius_m]
            if at_this_height:
                found.append((Pattern(at_this_height, np.eye(3)), shell.turns_per_turn))
        return found

    def margins(self, pattern: list[tuple[Pattern, float]], points: np.ndarray) -> np.ndarray:
        """Return the coverage margin in radians at `[point, (latitude, longitude among the orbits, phase)]`:
        of the satellite, of any height, with the largest one."""
        region = self.region
        each = [
            margin_geometry(part.orbit_radius_m, region.min_elevation_deg, region.latitude_range_deg).margin(
                part.highest_satellite(points * [1, 1, turns_per_turn])
            )
            for part, turns_per_turn in pattern
        ]
        return np.max(each, axis=0)

    def point_at(self, worst: WorstPoint) -> np.ndarray:
        """Return the worst point that the proof has met, as `points` gives it, `[1, 3]`."""
        longitude = worst.longitude + self.earth_turn_per_phase * worst.phase
        return np.array([[worst.latitude, longitude, worst.phase]])

    def samples(self, spacing_deg: float) -> np.ndarray:
        """Return `[sample, (latitude, longitude, row, step)]` all over what must be covered: places in
        radians, rows and steps as fractions of all of them."""
        places = places_of(self.region, spacing_deg, SMALLEST_NUMBER_OF_PLACES)
        rows, steps = (fraction.ravel() for fraction in self._fractions(spacing_deg, middle=0.5))
        place, moment = (numbers.ravel() for numbers in np.indices((len(places), rows.size)))
        return np.column_stack([places[place], rows[moment], steps[moment]])

    def samples_around(self, samples: np.ndarray, distance_deg: float) -> np.ndarray:
        """Return some samples and their neighbours at a distance in every direction, at most 26 each, all
        in the region."""
        region, distance = self.region, math.radians(distance_deg)
        edges = np.radians([region.latitude_range_deg, region.longitude_range_deg])
        lengths = math.hypot(*self.row_shift), math.hypot(*self.step_shift)
        sizes = [
            0 if edges[0, 0] == edges[0, 1] else distance,
            0 if edges[1, 0] == edges[1, 1] else distance,
            *(distance / length if length else 0 for length in lengths),
        ]
        offsets = np.array(list(product(*([-size, 0, size] if size else [0] for size in sizes))))
        around = (samples[:, None] + offsets).reshape(-1, 4)
        around[:, :2] = np.clip(around[:, :2], edges[:, 0], edges[:, 1])
        return around

    def points(self, samples: np.ndarray) -> np.ndarray:
        """Return samples as `[sample, (latitude, longitude among the orbits, phase)]` in radians."""
        latitude, longitude, rows, steps = samples.T
        nodes, phases = self.shift(rows, steps)
        return np.stack([latitude, longitude - nodes, phases], axis=1)

    def at_inclination(self, inclination_deg: float) -> "CoveringProblem":
        """Return the same problem with the only shell at another inclination."""
        (shell,) = self.shells
        return replace(self, shells=(replace(shell, inclination_deg=inclination_deg),))

    def _fractions(
        self, spacing_deg: float | None = None, middle: float = 0.0
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return rows and steps as fractions of all of them, both `[row, step]`."""
        spacing = math.radians(spacing_deg or self.spacing_deg)
        num_rows = max(1, math.ceil(math.hypot(*self.row_shift) / spacing))
        num_steps = max(2, math.ceil(math.hypot(*self.step_shift) / spacing))
        rows, steps = np.indices((num_rows, num_steps))
        return (rows + middle) / num_rows, (steps + middle) / num_steps


def places_of(region: Region, spacing_deg: float, fewest: int) -> np.ndarray:
    """Return places all over a region, its edges among them, `[place, (latitude, longitude)]` in radians."""
    (south, north), (west, east) = region.latitude_range_deg, region.longitude_range_deg
    nearest_equator_deg = 0 if south <= 0 <= north else min(abs(south), abs(north))
    parallel = math.cos(math.radians(nearest_equator_deg))
    latitudes, longitudes = (
        np.linspace(first, last, 1 if first == last else max(fewest, math.ceil(length / spacing_deg) + 1))
        for first, last, length in ((south, north, north - south), (west, east, (east - west) * parallel))
    )
    return np.radians([(latitude, longitude) for latitude in latitudes for longitude in longitudes])
