"""The best angles of one layout, or the proof that every choice of angles leaves a gap.

The open angles of a layout (`layouts.py`) span a box: a line for a Walker Delta, whose inclination alone is
open, up to three dimensions for a Walker Star. A gap found in the middle of a box tells how large the margin
can be anywhere in it (`lasting_gaps.py`). If that is negative, the whole box is settled. Otherwise it is cut
in two and both halves are searched, with the gaps that are already known tried first.

The next box is always the one that could have the largest margin. So the search soon meets the designs that
cover, if there are any. From then on it only asks for a margin that is larger by the tolerance of the layout,
and it ends when no box is left that could have one.

What the answer rests on:

- "Every choice of angles has a gap" rests on `lasting_gaps.py` and the bound in
  `walkersim/exact_coverage/margin.py`. As a check of the program, some designs of each such layout are drawn
  at random, and `find_gap` and the simulation must find a gap in each.
- "This design covers, with this margin" is the verdict of `check_exactly`.
"""

import heapq
from dataclasses import dataclass, field

import numpy as np

from walkersim.certification.lasting_gaps import LastingGaps
from walkersim.certification.layouts import Layout
from walkersim.exact_coverage.exact_check import (
    Design,
    ZoneRequirement,
    check_exactly,
    find_gap,
    is_confirmed_by_simulation,
)

FINEST_TOLERANCE_deg = 1e-4
"""How exactly the margin of the best design is reported."""
MARGIN_LOST_BY_ROUNDING_deg = 1e-3
"""What a stored design may give up at most for angles with few decimals."""
NARROW_BOX_deg = 1e-4
"""A box so small should have been settled before. From here on, gaps are not looked for at random only."""
NARROWEST_BOX_deg = 1e-7
"""A layout whose best margin is 0 to within about this is undecided, which is an error."""
MAX_BOXES = 500_000
DESIGNS_DRAWN = 3
WORTH_CLIMBING_deg = 0.01
"""With a tolerance above this, a better design is looked for near each covering one."""


@dataclass(frozen=True)
class LayoutResult:
    """What is proven of one layout over all its angles."""

    best: Design | None
    """The covering design with the largest margin found, or None if every choice of angles has a gap."""
    margin_deg: float | None
    """Its proven margin. No choice of angles gives one that is larger by more than the layout's tolerance."""
    num_checks: int
    """How many boxes of angles settled all others."""


@dataclass(order=True)
class _Box:
    """A box of angles. The one that could have the largest margin is the first in order."""

    minus_largest_margin_deg: float
    number: int
    middle_deg: np.ndarray = field(compare=False)
    half_widths_deg: np.ndarray = field(compare=False)


def best_design(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> LayoutResult:
    """Return the design with the largest margin, or the proof that every choice of angles has a gap.

    The loop compares two margins. `largest_deg` is a limit that no design in a box exceeds. `to_beat_deg` is
    what a design needs to matter: 0 as long as none covers, and later the best margin plus the tolerance. A
    box is settled when the first is below the second.
    """
    gaps = LastingGaps(layout, orbit_height_m, zone)
    first_deg, last_deg = layout.angle_ranges_deg.T
    boxes = [_Box(-np.inf, 0, (first_deg + last_deg) / 2, (last_deg - first_deg) / 2)]
    best_deg, margin_deg, to_beat_deg = None, None, 0.0
    num_checks = 0
    while boxes and -boxes[0].minus_largest_margin_deg >= to_beat_deg:
        box = heapq.heappop(boxes)
        num_checks += 1
        largest_deg, widest = gaps.largest_margin_in_box(box.middle_deg, box.half_widths_deg)
        if largest_deg < to_beat_deg:
            continue
        lowest_deg = gaps.look_for_gaps(box.middle_deg, box.half_widths_deg)
        if lowest_deg >= to_beat_deg or box.half_widths_deg.max() < NARROW_BOX_deg:
            # Either this design may be the best, or the deepest gap was missed. A proof settles both.
            proven_deg = gaps.prove(box.middle_deg, box.half_widths_deg, layout.margin_tolerance_deg / 5)
            if proven_deg >= 0 and (best_deg is None or proven_deg > margin_deg):
                best_deg, margin_deg = box.middle_deg, proven_deg
                if layout.margin_tolerance_deg > WORTH_CLIMBING_deg:
                    best_deg, margin_deg = _climb(gaps, layout, best_deg, margin_deg)
                to_beat_deg = margin_deg + layout.margin_tolerance_deg
        largest_deg, widest = gaps.largest_margin_in_box(box.middle_deg, box.half_widths_deg)
        if largest_deg < to_beat_deg:
            continue
        if box.half_widths_deg.max() < NARROWEST_BOX_deg or num_checks > MAX_BOXES:
            raise ArithmeticError(
                f"{layout} at {orbit_height_m / 1e3:g} km is undecided near {box.middle_deg}, so the "
                "smallest constellation is not known"
            )
        for middle_deg, half_widths_deg in _halves(box, widest):
            heapq.heappush(boxes, _Box(-largest_deg, num_checks, middle_deg, half_widths_deg))

    if best_deg is None:
        _draw_designs(zone, orbit_height_m, layout)
        return LayoutResult(None, None, num_checks)
    return LayoutResult(*_with_few_decimals(zone, orbit_height_m, layout, best_deg), num_checks)


def _with_few_decimals(
    zone: ZoneRequirement, orbit_height_m: float, layout: Layout, angles_deg: np.ndarray
) -> tuple[Design, float]:
    """Return a covering design with its angles rounded, and the margin that is proven for the rounded one.

    A stored design is typed in again by people, and rounding it later could open a gap. It gets the fewest
    decimals that cost at most `MARGIN_LOST_BY_ROUNDING_deg` and at most half of the margin.
    """
    exact = layout.at(orbit_height_m, angles_deg)
    margin_deg = check_exactly(exact, zone, FINEST_TOLERANCE_deg).margin_lower_bound_deg
    least_deg = max(margin_deg / 2, margin_deg - MARGIN_LOST_BY_ROUNDING_deg)
    for num_decimals in range(2, 10):
        rounded = layout.at(orbit_height_m, layout.rounded(angles_deg, num_decimals))
        rounded_margin_deg = check_exactly(rounded, zone, FINEST_TOLERANCE_deg).margin_lower_bound_deg
        if rounded_margin_deg >= least_deg:
            return rounded, rounded_margin_deg
    return exact, margin_deg


def _halves(box: _Box, angle: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """Cut a box in two across one angle."""
    half_widths_deg = box.half_widths_deg.copy()
    half_widths_deg[angle] /= 2
    away = np.zeros(3)
    away[angle] = half_widths_deg[angle]
    return [(box.middle_deg - away, half_widths_deg), (box.middle_deg + away, half_widths_deg)]


def _draw_designs(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> None:
    """Check that designs drawn at random have a gap, with the exact check and with the simulation."""
    first_deg, last_deg = layout.angle_ranges_deg.T
    random = np.random.default_rng(layout.num_planes)
    for share in random.random((DESIGNS_DRAWN, 3)):
        design = layout.at(orbit_height_m, first_deg + share * (last_deg - first_deg))
        verdict = find_gap(design, zone)
        if not (verdict.has_gap and is_confirmed_by_simulation(design, zone, verdict)):
            raise ArithmeticError(f"{design} was ruled out, but no gap is found in it")


def _climb(
    gaps: LastingGaps, layout: Layout, angles_deg: np.ndarray, margin_deg: float
) -> tuple[np.ndarray, float]:
    """Return angles near those of a covering design that give a larger margin, and that margin.

    It tries random steps, which proves nothing about other designs. But the larger the margin that the others
    have to beat, the fewer boxes are left.
    """
    first_deg, last_deg = layout.angle_ranges_deg.T
    random = np.random.default_rng(0)
    point, step_deg = np.zeros(3), 10 * layout.margin_tolerance_deg
    while step_deg > layout.margin_tolerance_deg / 10:
        tried_deg = np.clip(angles_deg + step_deg * random.normal(size=3), first_deg, last_deg)
        if gaps.look_for_gaps(tried_deg, point) > margin_deg:
            proven_deg = gaps.prove(tried_deg, point, layout.margin_tolerance_deg / 100)
            if proven_deg > margin_deg:
                angles_deg, margin_deg = tried_deg, proven_deg
                step_deg *= 1.5
        step_deg *= 0.97
    return angles_deg, margin_deg
