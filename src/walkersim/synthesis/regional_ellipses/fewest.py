"""The fewest satellites of one kind of orbit that serve a region.

One number of satellites after the other, and for each every layout (`ellipse_pattern.py`): either a design
that is proven to serve the region, or a proof that no orbit within the limits lets this layout do it
(`none_covers.py`). So the first number with a design is the smallest, among regular constellations on this
track and within these limits.
"""

import math
from collections.abc import Iterable, Sequence
from typing import NamedTuple

import numpy as np

from walkersim.exact_coverage.ellipse_pattern import Layout, layouts_of
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import HIGHEST_ORBIT_m
from walkersim.synthesis.regional.share_bound import ShareBound
from walkersim.synthesis.regional_ellipses.best_design import EllipseDesign, highest_design, trial_design
from walkersim.synthesis.regional_ellipses.none_covers import MOST_BOXES, settle
from walkersim.synthesis.regional_ellipses.orbit_kinds import OrbitKind

MOST_DESIGNS = 4
"""Of one size, among which the one that keeps its satellites highest is chosen."""
LONGER_LOOK = {"circle": 15, "still apogee": 100, "held apogee": 15}
"""How many times more boxes a smaller layout gets that stands between a design and its proof. With four open
numbers, more boxes would take hours and settle little."""


class Undecided(NamedTuple):
    """A layout of which neither was shown: that it serves, or that it never does."""

    layout: Layout
    best_found_deg: float
    """How high the best orbit that was found always keeps a satellite. It is less than is required."""


class Fewest(NamedTuple):
    """The answer for one region, minimum elevation and kind of orbit."""

    design: EllipseDesign | None
    """The smallest constellation, and of the first `MOST_DESIGNS` as small the one that keeps its satellites
    highest. None if none was found up to `searched_to` satellites."""
    searched_to: int
    """Every number of satellites up to this one was searched."""
    undecided: tuple[Undecided, ...]
    """Of the smaller layouts. Without any, the number is proven to be the smallest."""


class Decision(NamedTuple):
    """What became of one layout. If there is neither of the two, no orbit lets it serve."""

    design: EllipseDesign | None
    undecided: Undecided | None


def fewest_satellites(
    kind: OrbitKind, region: Region, first_size: int, most_sats: int, still_open: Sequence[Layout] = ()
) -> Fewest:
    """Search from `first_size` satellites to `most_sats`. Below `first_size`, the caller knows that nothing
    serves but perhaps the layouts in `still_open`, which are asked again."""
    sizes = [*([layout] for layout in still_open), *map(layouts_of, range(first_size, most_sats + 1))]
    undecided: list[Undecided] = []
    for layouts in sizes:
        designs, of_this_size = _decide_all(kind, region, layouts)
        if designs:
            best = max(designs, key=lambda design: design.lowest.proven_deg)
            return after_a_longer_look(kind, region, best, undecided)
        undecided += of_this_size
    return Fewest(None, max(most_sats, first_size - 1), tuple(undecided))


def _decide_all(
    kind: OrbitKind, region: Region, layouts: Iterable[Layout]
) -> tuple[list[EllipseDesign], list[Undecided]]:
    """Return the first `MOST_DESIGNS` designs of these layouts, and the layouts that stay open."""
    designs, undecided = [], []
    for layout in layouts:
        decision = decide(kind, layout, region, kind.limits(layout))
        if decision.design is not None:
            designs.append(decision.design)
            if len(designs) == MOST_DESIGNS:
                break
        elif decision.undecided is not None:
            undecided.append(decision.undecided)
    return designs, undecided


def after_a_longer_look(
    kind: OrbitKind, region: Region, design: EllipseDesign, undecided: Sequence[Undecided]
) -> Fewest:
    """Look longer at the smaller layouts that are open, now that they stand between a design and the claim
    that it is the smallest."""
    still_open = []
    for smaller in undecided:
        layout = smaller.layout
        decision = decide(kind, layout, region, kind.limits(layout), LONGER_LOOK[kind.shape] * MOST_BOXES)
        if decision.design is not None:
            return Fewest(decision.design, layout.num_sats, tuple(still_open))
        if decision.undecided is not None:
            still_open.append(decision.undecided)
    return Fewest(design, design.layout.num_sats, tuple(still_open))


def never_enough(kind: OrbitKind, region: Region) -> int:
    """Return a number of satellites so that fewer never serve the region, in whatever places.

    For circles it comes from the share of the time for which one satellite can be in view (`share_bound.py`);
    it holds for all constellations with one inclination. For ellipses there is no such bound here, so it is
    1.
    """
    if kind.shape != "circle":
        return 1
    return max(1, math.ceil(ShareBound(kind.track, region).up_to_height(HIGHEST_ORBIT_m) - 1e-9))


def decide(
    kind: OrbitKind,
    layout: Layout,
    region: Region,
    tables_of_limits: list[np.ndarray],
    most_boxes: int = MOST_BOXES,
) -> Decision:
    """Say whether a layout serves the region with an orbit within one of the tables of limits
    (`OrbitKind.limits`). One that is too close to call is tried out, and may turn out to serve."""
    designs, open_deg = [], []
    for limits in tables_of_limits:
        settled = settle(kind.track, layout, region, limits, most_boxes)
        if settled.serving is not None:
            designs.append(highest_design(kind, layout, region, limits, settled.serving))
        elif not settled.is_settled:
            tried = trial_design(kind, layout, region, limits)
            if tried.lowest.proven_deg >= region.min_elevation_deg:
                designs.append(tried)
            else:
                open_deg.append(tried.lowest.proven_deg)
    if designs:
        return Decision(max(designs, key=lambda design: design.lowest.proven_deg), None)
    return Decision(None, Undecided(layout, max(open_deg)) if open_deg else None)
