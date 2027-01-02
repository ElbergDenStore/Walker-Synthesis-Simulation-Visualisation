"""Moving the copies of a covering design by small angles until no gap is left.

A choice on a grid of a degree or two mostly has small gaps. Here nodes, places along the orbit and, for one
shell, the inclination move freely. What is made small is

    sum over all samples of (shortfall)^2,      shortfall = max(0, wanted margin - margin of the sample),

where the margin is that of the best satellite (`margin.py`). So each gap pulls at the satellite that is
nearest to it. Nothing else pulls: where there is enough margin, satellites may go. The sum is smooth enough
for a gradient method (L-BFGS). It ends at a local optimum, and it is only looked at samples, so the exact
check has the last word.

**The gradient.** With s the direction of the satellite and p that of the place, both from the Earth's centre,
the margin is a limit less arccos(p . s). On the ellipsoid the limit is slightly different for each pair. It
is taken from the exact kernel at the start of each round and then held, and a few rounds follow each other.
"""

import math
from dataclasses import replace
from typing import NamedTuple

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.margin import ellipsoid_point
from walkersim.synthesis.beyond_walker.covering_problem import Copies, CoveringProblem
from walkersim.synthesis.beyond_walker.descent import minimize

SCALE = 1e4
"""Brings the sum of squared radians near 1, where the optimiser's tolerances fit."""
MOST_ROUNDS = 4
CLOSER_LOOK_BELOW = 0.7
"""A closer look is taken around samples with less margin than this times their distance. Between samples the
margin can fall by about 0.87 times it, in the middle of a cube of them, but hardly ever does."""
MOST_LOOKED_AT = 6000
"""Of these samples, the lowest. What is missed here, the exact check finds."""


class Stage(NamedTuple):
    """How closely the samples are spaced, and what is asked for, in degrees."""

    spacing_deg: float
    is_closer_look: bool
    """Whether only the samples with least margin of the stage before are looked at, and around them."""
    wanted_margin_deg: float
    """A little more than 0, because of what lies between the samples."""
    near_deg: float
    """Samples with this much margin to spare are left out."""
    num_steps: int
    hopeless_deg: float
    """Below this lowest margin the design is given up after the stage."""


STAGES = (
    Stage(3.0, False, 0.3, 3.0, 60, -1.2),
    Stage(1.5, False, 0.1, 1.0, 80, -0.5),
    Stage(0.75, False, 0.05, 0.4, 100, -0.2),
    Stage(0.25, True, 0.03, 0.2, 100, -0.06),
    Stage(0.08, True, 0.015, 0.1, 100, -math.inf),
)
NO_POINTS = np.empty((0, 3))


class Pushed(NamedTuple):
    """A design after its satellites were moved."""

    problem: CoveringProblem
    """With the inclination of the design."""
    copies: Copies
    margin_deg: float
    """The lowest of any sample of the last stage."""
    worst_point: np.ndarray
    """Of these samples: `(latitude, longitude among the orbits, phase)` in radians."""
    is_finished: bool
    """Whether it went through all stages."""


def push_apart(
    problem: CoveringProblem,
    copies: Copies,
    more_points: np.ndarray = NO_POINTS,
    to_spare_deg: float = 0.0,
) -> Pushed:
    """Return the design with its copies moved to where the samples have no gap, or the smallest ones.

    `more_points` are `[point, (latitude, longitude among the orbits, phase)]` to look at as well, and
    `to_spare_deg` is a margin to ask for beyond that of the stages."""
    samples = margins = everywhere = np.empty(0)
    for stage in STAGES:
        stage = stage._replace(wanted_margin_deg=stage.wanted_margin_deg + to_spare_deg)
        if stage.is_closer_look:
            of_samples = margins[: len(samples)]
            least = np.argsort(of_samples)[:MOST_LOOKED_AT]
            enough = math.radians(to_spare_deg + 3 * CLOSER_LOOK_BELOW * stage.spacing_deg)
            least = least[of_samples[least] < max(enough, 2 * of_samples.min())]
            samples = problem.samples_around(samples[least], stage.spacing_deg)
        else:
            samples = problem.samples(stage.spacing_deg)
            # A closer look sees only small parts. These points see to it that no gap opens elsewhere.
            everywhere = problem.points(samples)
        points = np.concatenate(
            [problem.points(samples), *([everywhere] if stage.is_closer_look else []), more_points]
        )
        for round_number in range(MOST_ROUNDS + 1):
            margins = problem.margins(problem.pattern(problem.orbits(copies)), points)
            if margins.min() >= 0.8 * math.radians(stage.wanted_margin_deg) or round_number == MOST_ROUNDS:
                break
            is_near = margins < math.radians(stage.wanted_margin_deg + stage.near_deg)
            problem, copies = _round(problem, copies, points[is_near], margins[is_near], stage)
        lowest_deg = math.degrees(margins.min())
        pushed = Pushed(
            problem, copies, lowest_deg, points[margins.argmin()], stage.spacing_deg == STAGES[-1].spacing_deg
        )
        if lowest_deg < stage.hopeless_deg:
            break
    return pushed


def _round(
    problem: CoveringProblem, copies: Copies, samples: np.ndarray, margins: np.ndarray, stage: Stage
) -> tuple[CoveringProblem, Copies]:
    """Return problem and copies after one run of the optimiser."""
    shortfall = _Shortfall(problem, copies.shells, samples, math.radians(stage.wanted_margin_deg))
    inclination = np.radians([shell.inclination_deg for shell in problem.shells])
    start = np.concatenate([copies.nodes, copies.along, inclination])
    shortfall.hold_limits(start, margins)
    found = minimize(shortfall, start, stage.num_steps)
    nodes, along = found[: len(copies)], found[len(copies) : 2 * len(copies)]
    if len(problem.shells) == 1:
        problem = problem.at_inclination(math.degrees(found[-1]))
    return problem, Copies(copies.shells, nodes, along)


class _Shortfall:
    """The sum that is made small, and its gradient, as a function of `[nodes, along, inclinations]`."""

    def __init__(
        self, problem: CoveringProblem, shells: np.ndarray, samples: np.ndarray, wanted_margin: float
    ) -> None:
        self._problem, self._shells, self._wanted = problem, shells, wanted_margin
        latitude, longitude, self._phase = samples.T
        axis_distance_m, height_m, _ = ellipsoid_point(latitude)
        geocentric = np.arctan2(height_m, axis_distance_m)
        self._places = np.stack(
            [
                np.cos(geocentric) * np.cos(longitude),
                np.cos(geocentric) * np.sin(longitude),
                np.sin(geocentric),
            ],
            axis=1,
        )
        self._limits = np.zeros((len(problem.shells), 1))
        """`[shell, 1]` at first, then `[shell, sample]`: the central angle at which a satellite still
        serves."""

    def hold_limits(self, angles: np.ndarray, margins: np.ndarray) -> None:
        """Set the limits so that the margins are right where the round begins."""
        problem = self._problem
        for number, shell in enumerate(problem.shells):
            nearest_m = EARTH_RADIUS_EQUATOR_m * math.cos(math.radians(problem.region.min_elevation_deg))
            radius_m = shell.orbit_radius_m(shell.inclination_deg)
            self._limits[number] = math.acos(nearest_m / radius_m) - math.radians(
                problem.region.min_elevation_deg
            )
        _, _, nearly = self._best_satellite(angles)
        self._limits = self._limits + (margins - nearly)

    def __call__(self, angles: np.ndarray) -> tuple[float, np.ndarray]:
        """Return the sum and its gradient."""
        sat, parts, margin = self._best_satellite(angles)
        short = self._wanted - margin
        is_short = short > 0
        gradient = np.zeros_like(angles)
        if not is_short.any():
            return 0.0, gradient
        node, along, inclination, turns = (part[is_short] for part in parts)
        place, along = self._places[is_short], along + turns * self._phase[is_short]
        direction = _direction(node, along, inclination)
        cosine = (place * direction).sum(axis=1)
        # d(margin) = d(cosine) / sin(central angle).
        factor = -2 * SCALE * short[is_short] / np.sqrt(np.maximum(1 - cosine**2, 1e-12))
        by_node = np.stack([-direction[:, 1], direction[:, 0], np.zeros(len(node))], axis=1)
        by_along = _direction(node, along + np.pi / 2, inclination)
        by_inclination = np.sin(along)[:, None] * np.stack(
            [np.sin(node) * np.sin(inclination), -np.cos(node) * np.sin(inclination), np.cos(inclination)],
            axis=1,
        )
        num_copies = len(self._shells)
        copy = sat[is_short] // self._problem.sats_per_copy
        columns = [(copy, by_node), (num_copies + copy, by_along)]
        if len(self._problem.shells) == 1:
            columns.append((np.full(len(copy), 2 * num_copies), by_inclination))
        for column, by_angle in columns:
            gradient += np.bincount(column, factor * (place * by_angle).sum(axis=1), len(angles))
        return float(SCALE * (short[is_short] ** 2).sum()), gradient

    def _best_satellite(self, angles: np.ndarray) -> tuple[np.ndarray, list[np.ndarray], np.ndarray]:
        """Return for each sample the number of the satellite with the largest margin; its node, place along
        the orbit, inclination and turns per turn; and that margin."""
        num_copies = len(self._shells)
        sats = self._problem.satellites(
            Copies(self._shells, angles[:num_copies], angles[num_copies : 2 * num_copies])
        )
        inclination = angles[2 * num_copies :][sats.shells]
        turns = np.array([shell.turns_per_turn for shell in self._problem.shells])[sats.shells]
        best = np.zeros(len(self._places), dtype=int)
        margin = np.full(len(self._places), -np.inf)
        for number, shell in enumerate(self._problem.shells):
            members = np.flatnonzero(sats.shells == number)
            if not len(members):
                continue
            arguments = sats.nodes[members], sats.along[members], inclination[members]
            now = _direction(*arguments)
            quarter_later = _direction(arguments[0], arguments[1] + np.pi / 2, arguments[2])
            phase = (shell.turns_per_turn * self._phase)[:, None]
            # einsum and not a matrix product, which would start threads of the linear algebra library.
            cosine = np.einsum("px,sx->ps", self._places * np.cos(phase), now)
            cosine += np.einsum("px,sx->ps", self._places * np.sin(phase), quarter_later)
            nearest = cosine.argmax(axis=1)
            here = self._limits[number] - np.arccos(np.clip(cosine[np.arange(len(nearest)), nearest], -1, 1))
            is_better = here > margin
            best[is_better], margin[is_better] = members[nearest[is_better]], here[is_better]
        return best, [sats.nodes[best], sats.along[best], inclination[best], turns[best]], margin


def _direction(node: np.ndarray, along: np.ndarray, inclination: np.ndarray) -> np.ndarray:
    """Return the directions of satellites from the Earth's centre, `[satellite, xyz]`."""
    return np.stack(
        [
            np.cos(node) * np.cos(along) - np.sin(node) * np.sin(along) * np.cos(inclination),
            np.sin(node) * np.cos(along) + np.cos(node) * np.sin(along) * np.cos(inclination),
            np.sin(along) * np.sin(inclination),
        ],
        axis=1,
    )


def with_a_copy_moved(pushed: Pushed, random: np.random.Generator) -> Copies:
    """Return the copies with one of them, drawn at random, put over the worst sample: a start for another
    search."""
    problem, copies = pushed.problem, pushed.copies
    number = int(random.integers(len(copies)))
    shell = problem.shells[copies.shells[number]]
    inclination = math.radians(shell.inclination_deg)
    latitude, longitude, phase = pushed.worst_point.tolist()
    sine = math.sin(latitude) / math.sin(inclination)
    along = math.asin(max(-1.0, min(1.0, sine)))
    if random.random() < 0.5:
        along = math.pi - along  # on its way south
    from_node = math.atan2(math.cos(inclination) * math.sin(along), math.cos(along))
    moved = replace(copies, nodes=copies.nodes.copy(), along=copies.along.copy())
    moved.nodes[number] = longitude - from_node
    moved.along[number] = along - shell.turns_per_turn * phase
    return moved
