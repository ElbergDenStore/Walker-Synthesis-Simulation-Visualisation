"""The design with fewer satellites that comes closest to covering: why the smallest one is the smallest.

A design with a gap covers with a lower minimum elevation. The highest one with which it still covers is its
*guaranteed elevation*: at its worst place and moment, the satellite that decides stands exactly there. The
closest design is the one with the highest guaranteed elevation.

So this asks the question of the search itself (`best_angles.first_design`) with a lower limit. If a layout
covers with that, the design found has a guaranteed elevation above the limit, which becomes the next limit
for all others. It ends when no layout covers with a limit that is higher by `STEP_deg`. The layouts with the
most satellites come first, because the closest design is mostly among them.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
from walkersim.synthesis.smallest.best_angles import UndecidedError, first_design
from walkersim.synthesis.smallest.layouts import Family, Layout, layouts_of_size
from walkersim.synthesis.smallest.size_bound import fewest_satellites

STEP_deg = 0.05
"""No design has a guaranteed elevation that is higher by more than this: about 5 km on the ground."""
FIRST_LOWERING_deg = 1.0
"""How far below the wanted elevation the first look goes. Each further one goes twice as far."""
LOWEST_deg = 0.0
"""A satellite below the horizon is of no use, so a design that is worse is not looked for."""
PRECISION_deg = 1e-4
"""Of the worst place and moment of a design."""


@dataclass(frozen=True)
class ClosestDesign:
    """The design that comes closest, and how close it is."""

    design: Design
    guaranteed_elevation_deg: float
    """How high the deciding satellite stands at its worst place and moment."""
    num_undecided: int
    """Layouts of which it is not known whether they come closer."""


def closest_design(
    zone: ZoneRequirement, orbit_height_m: float, families: Sequence[Family], fewer_than: int
) -> ClosestDesign | None:
    """Return the design with fewer than `fewer_than` satellites that has the highest guaranteed elevation,
    to within `STEP_deg`. None if every one leaves places without a satellite above the horizon."""
    lowering_deg = FIRST_LOWERING_deg
    while True:
        limit_deg = max(zone.min_elevation_deg - lowering_deg, LOWEST_deg)
        found = _closest_above(zone, orbit_height_m, families, fewer_than, limit_deg)
        if found is not None or limit_deg == LOWEST_deg:
            return found
        lowering_deg *= 2


def _closest_above(
    zone: ZoneRequirement,
    orbit_height_m: float,
    families: Sequence[Family],
    fewer_than: int,
    limit_deg: float,
) -> ClosestDesign | None:
    """Return the closest design if its guaranteed elevation is above `limit_deg`, or else None."""
    best: ClosestDesign | None = None
    num_undecided = 0
    lowered = replace(zone, min_elevation_deg=limit_deg)
    fewest = min(fewest_satellites(lowered, orbit_height_m, one.inclination_range_deg) for one in families)
    for size in range(fewer_than - 1, int(min(fewest, fewer_than)) - 1, -1):
        for layout in (one for family in families for one in layouts_of_size(size, family)):
            try:
                better = _better_than(zone, orbit_height_m, layout, limit_deg)
            except UndecidedError:
                num_undecided += 1
                continue
            if better is not None:
                best = better
                limit_deg = min(best.guaranteed_elevation_deg + STEP_deg, zone.min_elevation_deg)
    return best and replace(best, num_undecided=num_undecided)


def _better_than(
    zone: ZoneRequirement, orbit_height_m: float, layout: Layout, limit_deg: float
) -> ClosestDesign | None:
    """Return a design of a layout whose guaranteed elevation is above `limit_deg` and that no other of the
    layout beats by `STEP_deg`, or None."""
    best: ClosestDesign | None = None
    while True:
        result = first_design(replace(zone, min_elevation_deg=limit_deg), orbit_height_m, layout)
        if result.best is None:
            return best
        verdict = check_exactly(result.best, zone, PRECISION_deg)
        if not verdict.has_gap:  # so near to covering that no place can be named: any other says more
            return best
        best = ClosestDesign(result.best, verdict.best_elevation_deg, 0)
        limit_deg = min(max(best.guaranteed_elevation_deg, limit_deg) + STEP_deg, zone.min_elevation_deg)
