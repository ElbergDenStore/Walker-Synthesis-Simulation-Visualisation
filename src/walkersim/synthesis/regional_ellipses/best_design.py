"""The orbit of one layout that keeps its satellites highest over a region.

The eccentricity, the angles and the place over the Earth are improved together by differential evolution
(Storn and Price, 1997; SciPy), on sampled places and phases. That is a good answer and not a proven best one.
The design is then rounded to what is printed, and how high it always keeps a satellite is proven for the
rounded numbers.
"""

from typing import NamedTuple

import numpy as np
from scipy.optimize import differential_evolution

from walkersim.exact_coverage.ellipse_check import (
    EllipseConstellation,
    LowestElevation,
    lowest_elevation,
    regular_constellation,
)
from walkersim.exact_coverage.ellipse_pattern import (
    Layout,
    Orbits,
    phases_of_one_picture,
    places_in,
    sampled_lowest_elevation_deg,
    satellites_m,
)
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_ellipse import RepeatingEllipse
from walkersim.synthesis.regional_ellipses.orbit_kinds import OrbitKind

NUM_LATITUDES, NUM_LONGITUDES, PHASE_STEP_deg = 3, 3, 5.0
ORBITS_PER_NUMBER = 12
MOST_ROUNDS = 100
DECIMALS = np.array([4, 2, 2, 2])
"""Printed of eccentricity, inclination, argument of perigee and first node."""
MOST_MORE_DECIMALS = 8
"""How many more are tried for a design so close to a gap that rounding opens one."""


class EllipseDesign(NamedTuple):
    """A constellation and what is proven of it."""

    layout: Layout
    ellipse: RepeatingEllipse
    first_node_deg: float
    lowest: LowestElevation

    @property
    def constellation(self) -> EllipseConstellation:
        """Its satellites."""
        return regular_constellation(self.ellipse, self.layout, self.first_node_deg)


def highest_design(
    kind: OrbitKind, layout: Layout, region: Region, limits: np.ndarray, serving: np.ndarray
) -> EllipseDesign:
    """Return the best orbit found within one table of `OrbitKind.limits`. `serving` is an orbit that serves
    the region, as a row of that table. What is returned serves it too."""
    found = _improved(kind, layout, region, limits, serving)
    for more_decimals in range(MOST_MORE_DECIMALS):
        designs = [stated_design(kind, layout, region, orbit, more_decimals) for orbit in (found, serving)]
        best = max(designs, key=lambda design: design.lowest.proven_deg)
        if best.lowest.proven_deg >= region.min_elevation_deg:
            return best
    raise ArithmeticError(f"no rounding keeps {best} serving")


def trial_design(kind: OrbitKind, layout: Layout, region: Region, limits: np.ndarray) -> EllipseDesign:
    """Return the best orbit found of a layout of which nobody knows whether it can serve the region."""
    return stated_design(kind, layout, region, _improved(kind, layout, region, limits, None))


def _improved(
    kind: OrbitKind, layout: Layout, region: Region, limits: np.ndarray, start: np.ndarray | None
) -> np.ndarray:
    """Return the orbit that keeps its satellites highest at the sampled places and phases, as a row of
    `limits`."""
    places = places_in(region, NUM_LATITUDES, NUM_LONGITUDES)
    phase = phases_of_one_picture(kind.track, layout, PHASE_STEP_deg)
    is_open = limits[:, 1] > limits[:, 0]
    middle = limits.mean(axis=1)

    def all_numbers(open_numbers: np.ndarray) -> np.ndarray:
        """Return `[number, orbit]` with the fixed numbers put back."""
        numbers = np.repeat(middle[:, np.newaxis], open_numbers.shape[1], axis=1)
        numbers[is_open] = open_numbers
        return numbers

    def how_low_deg(open_numbers: np.ndarray) -> np.ndarray:
        orbits = Orbits(*all_numbers(open_numbers))
        return -sampled_lowest_elevation_deg(satellites_m(kind.track, layout, orbits, phase), places)

    found = differential_evolution(
        how_low_deg,
        limits[is_open],
        x0=None if start is None else np.clip(start, *limits.T)[is_open],
        popsize=ORBITS_PER_NUMBER,
        maxiter=MOST_ROUNDS,
        tol=1e-4,
        rng=0,
        polish=False,
        updating="deferred",
        vectorized=True,
    )
    return all_numbers(found.x[:, np.newaxis])[:, 0]


def stated_design(
    kind: OrbitKind, layout: Layout, region: Region, numbers: np.ndarray, more_decimals: int = 0
) -> EllipseDesign:
    """Return the design for eccentricity and three angles in radians, rounded as it is printed, with its
    proof. The inclination at which the apogee stays is not rounded."""
    eccentricity, *angles = numbers.tolist()
    in_print = np.array([eccentricity, *np.degrees(angles)])
    rounded = [
        round(value, int(decimals) + more_decimals)
        for value, decimals in zip(in_print.tolist(), DECIMALS, strict=True)
    ]
    if kind.shape == "still apogee":
        rounded[1] = float(in_print[1])
    ellipse = RepeatingEllipse(kind.track, *rounded[:3])
    constellation = regular_constellation(ellipse, layout, rounded[3])
    lowest = lowest_elevation(constellation, region)
    if lowest.proven_deg < region.min_elevation_deg <= lowest.seen_deg:  # closer than the usual tolerance
        closer = lowest_elevation(constellation, region, stop_below_deg=region.min_elevation_deg)
        lowest = closer if closer.proven_deg >= region.min_elevation_deg else lowest
    return EllipseDesign(layout, ellipse, rounded[3], lowest)
