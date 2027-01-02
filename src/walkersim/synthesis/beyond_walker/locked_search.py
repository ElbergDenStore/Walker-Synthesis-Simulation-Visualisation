"""Two shells locked to each other and to the Earth, for one region: is a pair cheaper than one shell?

**Which pairs.** Two tracks that close after the same number of days, and two inclinations at which the planes
turn alike (`exact_coverage/locked_shells.py`). That leaves one free angle: the inclination of the lower
shell. The higher one is less steep, so it can serve the latitudes nearer to the equator.

**What is compared.** A satellite higher up is worth more, so numbers of satellites cannot be added. As in
`split_band.py`, the cost of a pair is n_1 / N_1 + n_2 / N_2, where N_1 and N_2 are what one shell of that
height needs. From a cost of 1 on, a single shell is at least as cheap, whatever the prices.

**The search** is that of `irregular_search.py`, with trains in either shell. Ways to share out the cost are
drawn at random, always below the cost of the best design so far. To judge a search that finds nothing, the
same search looks with the same effort for designs of one shell alone.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import NamedTuple

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.exact_coverage.locked_shells import TrackShell, locked_partner_deg
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.beyond_walker.bands_and_tracks import track_problem
from walkersim.synthesis.beyond_walker.check_and_repair import Closed, closed
from walkersim.synthesis.beyond_walker.choose_copies import CopyChooser
from walkersim.synthesis.beyond_walker.covering_problem import CoveringProblem
from walkersim.synthesis.beyond_walker.irregular_search import SPACING_deg
from walkersim.synthesis.beyond_walker.push_apart import push_apart, with_a_copy_moved
from walkersim.synthesis.regional.band_minimum import BandSearch

MOST_TRAINS = 12
CHEAPEST = 0.8
"""Pairs are looked for from this cost up."""
MOST_DRAWS = 1000
NUM_MOVES = 150
SHARE_PUSHED = 0.15
"""Of the choices on the grid, those with least open that are pushed apart."""
NUM_KICKED, NUM_KICKS = 4, 12


class PairOfShells(NamedTuple):
    """Two locked shells and what each would need alone."""

    shells: tuple[TrackShell, TrackShell]
    alone: tuple[int, int]
    """The band's proven minimum at each height."""


class Shares(NamedTuple):
    """One way to put a pair together."""

    sats_per_train: int
    num_trains: tuple[int, int]
    """In the lower and in the higher shell."""

    def cost(self, alone: tuple[int, int]) -> float:
        """Return the sum of each shell's satellites over what it would need alone."""
        return sum(
            self.sats_per_train * trains / sats for trains, sats in zip(self.num_trains, alone, strict=True)
        )


@dataclass(frozen=True)
class LockedDesign:
    """Satellites in two locked shells, proven to cover a region."""

    pair: PairOfShells
    shares: Shares
    orbits: tuple[CircularOrbit, ...]
    margin_deg: float

    @property
    def cost(self) -> float:
        """Below 1: cheaper than either shell alone at some prices."""
        return self.shares.cost(self.pair.alone)


class LockedAnswer(NamedTuple):
    """What came of one search."""

    design: LockedDesign | None
    """The cheapest found below a cost of 1."""
    closest: tuple[float, Shares, float] | None
    """Of the tries without a design, the one with the smallest gap: its margin in degrees, its shares and
    its cost."""


def locked_pairs(
    lower: RepeatingTrack, higher: RepeatingTrack, region: Region, inclinations_deg: list[float]
) -> list[PairOfShells]:
    """Return the locked pairs on two tracks for some inclinations of the lower shell."""
    pairs = []
    for inclination_deg in inclinations_deg:
        first = TrackShell(lower, inclination_deg)
        partner_deg = locked_partner_deg(first, higher)
        if partner_deg is None:
            continue
        second = TrackShell(higher, partner_deg)
        alone = tuple(
            BandSearch(region).at(shell.track.orbit_height_m(shell.inclination_deg)).num_sats
            for shell in (first, second)
        )
        pairs.append(PairOfShells((first, second), alone))
    return pairs


class LockedSearch:
    """The search for one region and two tracks."""

    def __init__(self, region: Region, pairs: list[PairOfShells], report: Callable[[str], None]) -> None:
        self._region, self._pairs, self._report = region, pairs, report
        self._problem = lru_cache(maxsize=64)(self._new_problem)

    def _new_problem(self, number: int, sats_per_train: int) -> CoveringProblem:
        return track_problem(self._region, self._pairs[number].shells, sats_per_train, SPACING_deg)

    def search(self, is_allowed: Callable[[Shares], bool], num_tries: int, seed: int = 0) -> LockedAnswer:
        """Look for the cheapest design of the allowed shares. The same seed gives the same answer."""
        random = np.random.default_rng(seed)
        best: LockedDesign | None = None
        tries: list[tuple[int, Shares, Closed]] = []
        met: list[float] = []
        for _ in range(num_tries):
            drawn = self._drawn(is_allowed, best.cost if best else 1.0, random)
            if drawn is None:
                break
            number, shares = drawn
            problem = self._problem(number, shares.sats_per_train)
            shells = [0] * shares.num_trains[0] + [1] * shares.num_trains[1]
            choice = CopyChooser(problem).choose(shells, NUM_MOVES, random)
            met.append(choice.share_open)
            if choice.share_open <= np.quantile(met, SHARE_PUSHED):
                found = closed(push_apart(problem, problem.copies_at(choice.copies)))
                tries.append((number, shares, found))
                best = self._better(best, *tries[-1])
        tries.sort(key=lambda one: -one[2].margin)
        for place, (number, shares, found) in enumerate(tries[:NUM_KICKED]):
            for _ in range(NUM_KICKS):
                if best and best.cost <= shares.cost(self._pairs[number].alone):
                    break
                moved = with_a_copy_moved(found.pushed, random)
                found = max(
                    found, closed(push_apart(found.pushed.problem, moved)), key=lambda one: one.margin
                )
                best = self._better(best, number, shares, found)
            tries[place] = number, shares, found
        if best or not tries:
            return LockedAnswer(best, None)
        number, shares, found = max(tries, key=lambda one: one[2].margin)
        return LockedAnswer(
            None, (math.degrees(found.margin), shares, shares.cost(self._pairs[number].alone))
        )

    def _drawn(
        self, is_allowed: Callable[[Shares], bool], below: float, random: np.random.Generator
    ) -> tuple[int, Shares] | None:
        """Return the number of a pair and shares of it that cost between `CHEAPEST` and `below`, always the
        longest trains that do. None if so many draws met no such shares."""
        for _ in range(MOST_DRAWS):
            number = int(random.integers(len(self._pairs)))
            alone = self._pairs[number].alone
            trains = tuple(int(count) for count in random.integers(0, MOST_TRAINS + 1, 2))
            if sum(trains) == 0:
                continue
            cost_of_one = Shares(1, trains).cost(alone)
            most = math.ceil(below / cost_of_one - 1e-9) - 1
            shares = Shares(most, trains)
            if most >= 1 and is_allowed(shares) and shares.cost(alone) >= CHEAPEST:
                return number, shares
        return None

    def _better(
        self, best: LockedDesign | None, number: int, shares: Shares, found: Closed
    ) -> LockedDesign | None:
        """Return the new design if it is proven to cover and cheaper than the best, or the best."""
        pair = self._pairs[number]
        if not found.covers or (best and best.cost <= shares.cost(pair.alone)):
            return best
        orbits = found.pushed.problem.orbits(found.pushed.copies)
        design = LockedDesign(pair, shares, tuple(orbits), math.degrees(found.margin))
        self._report(f"cost {design.cost:.4f}: {shares}, {pair}")
        return design
