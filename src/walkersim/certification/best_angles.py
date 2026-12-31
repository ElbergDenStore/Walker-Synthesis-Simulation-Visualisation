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
NARROWEST_BOX_deg = 1e-7
"""A layout whose best margin is 0 to within about this is undecided, which is an error."""
MAX_BOXES = 500_000
DESIGNS_DRAWN = 3
CLIMBING_STEPS = 300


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
    """Return the design with the largest margin, or the proof that every choice of angles has a gap."""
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
        if gaps.look_for_gaps(box.middle_deg, box.half_widths_deg) >= to_beat_deg:
            # No gap seems to be left here, so this design is worth a proof.
            proven_deg = gaps.prove(box.middle_deg, box.half_widths_deg, layout.margin_tolerance_deg / 5)
            if proven_deg >= 0 and (best_deg is None or proven_deg > margin_deg):
                best_deg, margin_deg = box.middle_deg, proven_deg
                to_beat_deg = margin_deg + layout.margin_tolerance_deg
        largest_deg, widest = gaps.largest_margin_in_box(box.middle_deg, box.half_widths_deg)
        if largest_deg < to_beat_deg:
            continue
        if box.half_widths_deg.max() < NARROWEST_BOX_deg or num_checks > MAX_BOXES:
            raise ArithmeticError(
                f"{layout} at {orbit_height_m / 1e3:g} km is undecided near {box.middle_deg}, so the smallest "
                "constellation is not known"
            )
        for middle_deg, half_widths_deg in _halves(box, widest):
            heapq.heappush(boxes, _Box(-largest_deg, num_checks, middle_deg, half_widths_deg))

    if best_deg is None:
        _draw_designs(zone, orbit_height_m, layout)
        return LayoutResult(None, None, num_checks)
    return LayoutResult(*_improve(zone, orbit_height_m, layout, gaps, best_deg), num_checks)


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


def _improve(
    zone: ZoneRequirement, orbit_height_m: float, layout: Layout, gaps: LastingGaps, best_deg: np.ndarray
) -> tuple[Design, float]:
    """Look near a covering design for one with a larger margin, and return the better one with its proof.

    This proves nothing about other designs: it only makes use of the tolerance that the search left.
    """
    first_deg, last_deg = layout.angle_ranges_deg.T
    random = np.random.default_rng(0)
    point = np.zeros(3)
    angles_deg, step_deg = best_deg, 0.1
    highest_deg = gaps.look_for_gaps(angles_deg, point)
    for _ in range(CLIMBING_STEPS):
        tried_deg = np.clip(angles_deg + step_deg * random.normal(size=3), first_deg, last_deg)
        lowest_margin_deg = gaps.look_for_gaps(tried_deg, point)
        if lowest_margin_deg > highest_deg:
            angles_deg, highest_deg = tried_deg, lowest_margin_deg
        else:
            step_deg *= 0.97
    designs = [layout.at(orbit_height_m, angles) for angles in (best_deg, angles_deg)]
    margins_deg = [check_exactly(one, zone, FINEST_TOLERANCE_deg).margin_lower_bound_deg for one in designs]
    better = int(np.argmax(margins_deg))
    return designs[better], margins_deg[better]
