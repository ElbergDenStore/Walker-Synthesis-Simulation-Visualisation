"""Designs of one shell that are not Walker constellations: k equal copies of a group of satellites, each
moved by two angles of its own.

For a whole band of latitudes the group is any Walker Delta, and for a region on a repeating track a train
(`covering_problem.py`). One copy is a Walker constellation again; with groups of one satellite anything is
possible. In between, each number of satellites N = k g has several ways to be put together, and each is a
small covering problem of its own:

1. `choose_copies.py` chooses k copies on a grid, which leaves little open;
2. `push_apart.py` moves them freely until no gap is seen;
3. the best ones get some kicks: a copy is put over the worst gap, and all are pushed again;
4. the exact check proves that the design covers. Where it meets a gap, nothing is returned.

So every design that is returned is proven to cover. That a number of satellites is *not* found proves
nothing. What no such design can pass is the bound of `share_bound.py`. Solving the covering problem with
fractions of satellites instead of whole ones gives the same bound and no better one: if some fractions of
copies cover everything, so do the same fractions spread evenly over all shifts, and then only the share of
the time matters for which a satellite is in view. What remains between bound and design is the price of whole
satellites, and of this search.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cache
from typing import NamedTuple

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.region_check import Region
from walkersim.exact_coverage.several_shells import TrackShell
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.choose_copies import CopyChooser
from walkersim.synthesis.regional.covering_problem import CoveringProblem, band_problem, track_problem
from walkersim.synthesis.regional.push_apart import (
    NO_POINTS,
    Pushed,
    push_apart,
    with_a_copy_moved,
)

LEAST_OVERLAP = 0.99
"""A design needs a mean coverage of 1 at every place. The coarse grid gives it to about a percent.
Inclinations are drawn the more often, the further they are above this."""
ALMOST_deg = -0.02
"""Designs whose samples have no deeper gap than this are handed to the exact check."""
MOST_COPIES = 40
"""More would make each try slow. Up to so many satellites, each can stand for itself."""
WORTH_A_KICK_deg = -0.8
"""Designs with a deeper gap get no kicks."""
MOST_REPAIRS = 12
"""How often the exact check is asked for one design."""
MARGINS_TO_TRY_deg = (0.03, 0.06, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.7, 1.0)
"""What a design that covers is asked for beyond that, one after the other."""
COARSE_deg, SPACING_deg = 3.0, 1.5


class Effort(NamedTuple):
    """How much is tried for one number of satellites."""

    num_choices: int = 150
    """Random ways to put it together for which copies are chosen on the grid."""
    num_moves: int = 60
    num_pushed: int = 20
    """The best of them, which are improved by more moves and then pushed apart."""
    num_more_moves: int = 600
    num_kicked: int = 4
    """The best of those, which get kicks."""
    num_kicks: int = 12


class WayTogether(NamedTuple):
    """One way to put N satellites together."""

    num_copies: int
    group: tuple[int, ...]
    """Planes, satellites per plane and phasing of a Walker Delta, or satellites of a train."""
    inclination_deg: float


@dataclass(frozen=True)
class CopiesDesign:
    """A design that is proven to cover."""

    way: WayTogether
    """With the inclination of the design."""
    orbit_height_m: float
    orbits: tuple[CircularOrbit, ...]
    """Nodes counted from Greenwich at the first moment; for a band from anywhere."""
    margin_deg: float
    """Proven: every footprint could shrink by this angle, seen from the Earth's centre."""

    @property
    def num_sats(self) -> int:
        """Satellites of all copies."""
        return len(self.orbits)


class SizeAnswer(NamedTuple):
    """What the search for one number of satellites came to."""

    design: CopiesDesign | None
    lowest_gap_deg: float
    """Without a design: the margin of the best try, negative. So much the footprints would have to grow."""


class IrregularSearch:
    """The search for one region on one track, or for a whole band at one height."""

    def __init__(
        self,
        problem: Callable[[tuple[int, ...], float, float], CoveringProblem],
        groups: Callable[[int], Sequence[tuple[int, ...]]],
        inclinations_deg: Sequence[float],
        effort: Effort = Effort(),
    ) -> None:
        """`problem` is asked with a group, an inclination and a spacing of the grid, `groups` with a number
        of satellites."""
        self._problem, self._groups, self._effort = problem, groups, effort
        self._coverage = {
            inclination_deg: self._mean_coverage(inclination_deg) for inclination_deg in inclinations_deg
        }
        """The share of the time for which one satellite at most serves the place that it serves least."""

    def _mean_coverage(self, inclination_deg: float) -> float:
        one = self._problem(self._groups(1)[0], inclination_deg, COARSE_deg)
        return float(one.is_covered.mean(axis=(2, 3)).max(axis=0).min())

    def with_sats(self, num_sats: int, seed: int = 0) -> SizeAnswer:
        """Look for a design with a number of satellites. The same seed gives the same answer."""
        random = np.random.default_rng([seed, num_sats])
        pushed: list[tuple[WayTogether, Pushed]] = []
        for way, choice in self._best_choices(num_sats, random):
            problem = self._problem(way.group, way.inclination_deg, SPACING_deg)
            pushed.append((way, push_apart(problem, problem.copies_at(choice))))
            if design := self._proven(*pushed[-1]):
                return SizeAnswer(design, design.margin_deg)
        pushed.sort(key=lambda found: -found[1].margin_deg)
        for number, (way, best) in enumerate(pushed[: self._effort.num_kicked]):
            may_close = way.num_copies > 1 and best.margin_deg > WORTH_A_KICK_deg
            for _ in range(self._effort.num_kicks if may_close else 0):
                other = push_apart(best.problem, with_a_copy_moved(best, random))
                if other.margin_deg > best.margin_deg:
                    best = other
                    if design := self._proven(way, best):
                        return SizeAnswer(design, design.margin_deg)
            pushed[number] = way, best
        return SizeAnswer(None, max((min(best.margin_deg, 0.0) for _, best in pushed), default=-math.inf))

    def _best_choices(
        self, num_sats: int, random: np.random.Generator
    ) -> list[tuple[WayTogether, list[tuple[int, int, int]]]]:
        """Return choices on the grid that leave little open, for ways drawn at random."""
        overlap = np.maximum(np.array(list(self._coverage.values())) * num_sats - LEAST_OVERLAP, 0)
        if not overlap.any():
            return []
        likelihood = overlap**2 / (overlap**2).sum()
        copies = [number for number in range(1, MOST_COPIES + 1) if num_sats % number == 0]
        found = []
        for _ in range(self._effort.num_choices):
            num_copies = int(random.choice(copies))
            groups = self._groups(num_sats // num_copies)
            way = WayTogether(
                num_copies,
                groups[int(random.integers(len(groups)))],
                float(random.choice(list(self._coverage), p=likelihood)),
            )
            problem = self._problem(way.group, way.inclination_deg, SPACING_deg)
            choice = CopyChooser(problem).choose([0] * num_copies, self._effort.num_moves, random)
            found.append((choice.share_open, len(found), way, choice.copies))
        improved = []
        for _, number, way, chosen in sorted(found)[: self._effort.num_pushed]:
            chooser = CopyChooser(self._problem(way.group, way.inclination_deg, SPACING_deg))
            choice = chooser.improve(chosen, self._effort.num_more_moves, random)
            improved.append((choice.share_open, number, way, choice.copies))
        return [(way, chosen) for _, _, way, chosen in sorted(improved)]

    @staticmethod
    def _proven(way: WayTogether, pushed: Pushed) -> CopiesDesign | None:
        """Return the design, with as much margin as is easily had, if the exact check proves that it
        covers."""
        covering = closed(pushed)
        if covering is None:
            return None
        for to_spare_deg in MARGINS_TO_TRY_deg:
            better = closed(push_apart(covering[0].problem, covering[0].copies, to_spare_deg=to_spare_deg))
            if better is None or better[1] <= covering[1]:
                break
            covering = better
        problem, orbits = covering[0].problem, covering[0].problem.orbits(covering[0].copies)
        return CopiesDesign(
            way._replace(inclination_deg=problem.shells[0].inclination_deg),
            orbits[0].radius_m - EARTH_RADIUS_EQUATOR_m,
            tuple(orbits),
            math.degrees(covering[1]),
        )


def closed(pushed: Pushed) -> tuple[Pushed, float] | None:
    """Return a design that the exact check proves to cover, with its proven margin in radians. Where the
    check still meets a small gap, that point joins the samples, and the copies are pushed once more. None if
    that does not end well."""
    more_points = NO_POINTS
    for _ in range(MOST_REPAIRS):
        if pushed.margin_deg < ALMOST_deg or not pushed.is_finished:
            return None
        worst = pushed.problem.proof(pushed.problem.orbits(pushed.copies))
        if worst.lower_bound >= 0:
            return pushed, worst.lower_bound
        more_points = np.concatenate([more_points, pushed.problem.point_at(worst)])
        pushed = push_apart(pushed.problem, pushed.copies, more_points)
    return None


def search_on_track(
    track: RepeatingTrack, region: Region, inclinations_deg: Sequence[float], effort: Effort = Effort()
) -> IrregularSearch:
    """Return the search for a region from a repeating track."""

    def problem(group: tuple[int, ...], inclination_deg: float, spacing_deg: float) -> CoveringProblem:
        return track_problem(region, [TrackShell(track, inclination_deg)], group[0], spacing_deg)

    return IrregularSearch(problem, lambda num_sats: [(num_sats,)], inclinations_deg, effort)


def search_for_band(
    region: Region, orbit_height_m: float, inclinations_deg: Sequence[float], effort: Effort = Effort()
) -> IrregularSearch:
    """Return the search for all longitudes of a region's latitudes."""

    def problem(group: tuple[int, ...], inclination_deg: float, spacing_deg: float) -> CoveringProblem:
        return band_problem(region, orbit_height_m, inclination_deg, group, spacing_deg)

    return IrregularSearch(problem, walker_groups, inclinations_deg, effort)


@cache
def walker_groups(num_sats: int) -> list[tuple[int, int, int]]:
    """Return every Walker Delta of a size: planes, satellites per plane, phasing."""
    return [
        (num_planes, num_sats // num_planes, phasing)
        for num_planes in range(1, num_sats + 1)
        if num_sats % num_planes == 0
        for phasing in range(num_planes)
    ]
