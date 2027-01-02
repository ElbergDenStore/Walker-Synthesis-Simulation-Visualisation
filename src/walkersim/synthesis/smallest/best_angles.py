"""The best angles of one layout, or the proof that every choice of angles leaves a gap.

The open angles of a layout (`layouts.py`) span a box: a line for a Walker Delta, whose inclination alone is
open, up to three dimensions for a Walker Star. A gap found in the middle of a box tells how large the margin
can be anywhere in it (`lasting_gaps.py`). If that is negative, the whole box is settled. Otherwise it is cut
in two and both halves are searched, with the gaps that are already known tried first.

The next box is always the one that could have the largest margin. So the search soon meets the designs that
cover, if there are any. `first_design` ends there: it answers whether a layout covers at all. `best_design`
goes on. It only asks for a margin that is larger by the tolerance of the layout, and it ends when no box is
left that could have one.

What the answer rests on:

- "Every choice of angles has a gap" rests on `lasting_gaps.py` and the bound in
  `walkersim/exact_coverage/margin.py`. As a check of the program, some designs of each such layout are drawn
  at random, and `find_gap` and the simulation must find a gap in each. If `find_gap` comes to no decision
  within its limit, the layout stays ruled out, because the proof does not rest on this check.
- "This design covers, with this margin" is the verdict of `check_exactly`.
"""

import contextlib
import heapq
import logging
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from walkersim.angle_text import full_angle
from walkersim.exact_coverage.exact_check import (
    Design,
    ZoneRequirement,
    check_exactly,
    find_gap,
    is_confirmed_by_simulation,
)
from walkersim.synthesis.smallest.lasting_gaps import LastingGaps
from walkersim.synthesis.smallest.layouts import DeltaLayout, Layout
from walkersim.synthesis.smallest.quick_look import (
    ROUNDING_deg,
    gap_seen,
    has_a_gap_at_every_inclination,
)

logger = logging.getLogger(__name__)

FINEST_TOLERANCE_deg = 1e-4
"""How exactly the margin of the best design is reported."""
MARGIN_LOST_BY_ROUNDING_deg = 1e-3
"""What a stored design may give up for angles with few decimals, where the best margin is asked for."""
NARROW_BOX_deg = 1e-4
"""A box so small should have been settled before. From here on, gaps are not looked for at random only."""
NARROWEST_BOX_deg = 1e-7
"""A layout whose best margin is 0 to within about this is undecided, which is an error."""
MAX_BOXES = 500_000
MAX_FAILED_PROOFS = 3
"""Of designs at the very edge of coverage, each of which takes seconds."""
ANY_MARGIN_deg = 1.0
"""The tolerance with which a proof ends as soon as the margin is known not to be negative."""
ROUGH_MARGIN_deg = 0.01
"""How exactly the margin of a design is told that was only asked to cover."""
DESIGNS_DRAWN = 3
"""Of each layout without a covering design, as a check of the program."""
WORTH_CLIMBING_deg = 0.01
"""With a tolerance above this, a better design is looked for near each covering one."""


class UndecidedError(ArithmeticError):
    """Neither a covering design nor a gap for every choice of angles could be shown."""


@dataclass(frozen=True)
class LayoutResult:
    """What is proven of one layout over all its angles."""

    best: Design | None
    """The covering design found, or None if every choice of angles has a gap."""
    margin_deg: float | None
    """Its proven margin. From `best_design`: no choice of angles gives one that is larger by more than the
    layout's tolerance."""
    num_checks: int
    """How many boxes of angles settled all others."""

    def __post_init__(self) -> None:
        if self.best is not None and not self.margin_deg >= 0:
            raise ArithmeticError(
                f"{self.best} is given as covering with a margin of {self.margin_deg} degrees"
            )


@dataclass(order=True)
class _Box:
    """A box of angles. The one that could have the largest margin is the first in order."""

    minus_largest_margin_deg: float
    number: int
    middle_deg: np.ndarray = field(compare=False)
    half_widths_deg: np.ndarray = field(compare=False)


def first_design(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> LayoutResult:
    """Return the first covering design met, or the proof that every choice of angles has a gap.

    Raises `UndecidedError` if neither can be shown.
    """
    if isinstance(layout, DeltaLayout) and has_a_gap_at_every_inclination(zone, orbit_height_m, layout):
        _draw_designs(zone, orbit_height_m, layout, count=1)
        return LayoutResult(None, None, num_checks=1)
    search = _AngleSearch(
        zone,
        orbit_height_m,
        layout,
        ANY_MARGIN_deg,
        climbs=False,
        max_failed_proofs=MAX_FAILED_PROOFS,
        seeks_deepest=True,
    )
    search.run(is_enough=lambda: search.best_deg is not None)
    if search.best_deg is None:
        _draw_designs(zone, orbit_height_m, layout, count=1)
    return search.result(margin_lost_deg=ROUGH_MARGIN_deg, precision_deg=ROUGH_MARGIN_deg)


def best_design(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> LayoutResult:
    """Return the design with the largest margin, or the proof that every choice of angles has a gap."""
    search = _AngleSearch(zone, orbit_height_m, layout)
    search.run()
    if search.best_deg is None:
        _draw_designs(zone, orbit_height_m, layout, DESIGNS_DRAWN)
    return search.result()


def better_design(
    zone: ZoneRequirement,
    orbit_height_m: float,
    layout: Layout,
    than_margin_deg: float,
    tolerance_deg: float,
    max_boxes: int,
) -> LayoutResult:
    """Return a design whose margin is larger than one that is known already, or none.

    It is as good as the best of the layout to within `tolerance_deg`, unless the search ended at
    `max_boxes`. So `best` None says nothing about coverage here. The ends of the ranges are tried first: a
    ring right above the equator or over the poles is often the best, and halving never reaches an end.
    """
    search = _AngleSearch(
        zone,
        orbit_height_m,
        layout,
        tolerance_deg,
        than_margin_deg,
        climbs=False,
        max_failed_proofs=MAX_FAILED_PROOFS,
    )
    for end_deg in layout.angle_ranges_deg.T:
        search.try_angles(end_deg, np.zeros(3))
    # What cannot be decided matters only to a proof that nothing is better, and none is asked for here.
    with contextlib.suppress(UndecidedError):
        search.run(is_enough=lambda: search.num_checks >= max_boxes)
    try:
        return search.result(margin_lost_deg=tolerance_deg, precision_deg=tolerance_deg / 10)
    except UndecidedError:
        return LayoutResult(None, None, search.num_checks)


class _AngleSearch:
    """The search in the box of all angles of a layout, and the best design so far.

    Two margins are compared. The limit of a box is one that no design in it exceeds. `to_beat_deg` is what a
    design needs to matter: 0 as long as none covers, and later the best margin plus the tolerance. A box is
    settled when the first is below the second.
    """

    def __init__(
        self,
        zone: ZoneRequirement,
        orbit_height_m: float,
        layout: Layout,
        tolerance_deg: float | None = None,
        known_margin_deg: float | None = None,
        climbs: bool = True,
        max_failed_proofs: float = math.inf,
        seeks_deepest: bool = False,
    ) -> None:
        """`seeks_deepest` says whether to look for the deepest gap where the exact check met a shallow one
        (`LastingGaps.prove`). It is worth it where the question is only whether any design covers."""
        self._zone, self._orbit_height_m, self._layout = zone, orbit_height_m, layout
        self._gaps = LastingGaps(layout, orbit_height_m, zone)
        self._tolerance_deg = layout.margin_tolerance_deg if tolerance_deg is None else tolerance_deg
        self._max_failed_proofs, self._num_failed_proofs = max_failed_proofs, 0
        self._seeks_deepest = seeks_deepest
        self._climbs = climbs and self._tolerance_deg > WORTH_CLIMBING_deg
        self.best_deg: np.ndarray | None = None
        """The angles of the best covering design so far."""
        self.margin_deg = 0.0
        self.to_beat_deg = 0.0 if known_margin_deg is None else known_margin_deg + self._tolerance_deg
        self.num_checks = 0

    def run(self, is_enough: Callable[[], bool] = lambda: False) -> None:
        """Settle all boxes, or stop as soon as `is_enough`."""
        first_deg, last_deg = self._layout.angle_ranges_deg.T
        boxes = [_Box(-np.inf, 0, (first_deg + last_deg) / 2, (last_deg - first_deg) / 2)]
        while boxes and -boxes[0].minus_largest_margin_deg >= self.to_beat_deg and not is_enough():
            box = heapq.heappop(boxes)
            self.num_checks += 1
            largest_deg, widest = self._gaps.largest_margin_in_box(box.middle_deg, box.half_widths_deg)
            if largest_deg < self.to_beat_deg:
                continue
            self.try_angles(box.middle_deg, box.half_widths_deg)
            largest_deg, widest = self._gaps.largest_margin_in_box(box.middle_deg, box.half_widths_deg)
            if largest_deg < self.to_beat_deg or is_enough():
                continue
            if box.half_widths_deg.max() < NARROWEST_BOX_deg or self.num_checks > MAX_BOXES:
                self._give_up(box.middle_deg)
            for middle_deg, half_widths_deg in _halves(box, widest):
                heapq.heappush(boxes, _Box(-largest_deg, self.num_checks, middle_deg, half_widths_deg))

    def try_angles(self, middle_deg: np.ndarray, half_widths_deg: np.ndarray) -> None:
        """Look for gaps of the design in the middle of a box, and keep it if it is the best so far."""
        if not self._layout.has_separate_planes(middle_deg):
            return
        lowest_deg = self._gaps.look_for_gaps(middle_deg, half_widths_deg)
        is_nearly_settled = 0 < half_widths_deg.max() < NARROW_BOX_deg
        if lowest_deg < self.to_beat_deg and not is_nearly_settled:
            return
        # Either this design may be the best, or the deepest gap was missed. A proof settles both.
        proven_deg = self._gaps.prove(
            middle_deg, half_widths_deg, self._tolerance_deg / 5, self._seeks_deepest
        )
        if proven_deg < 0:
            self._count_failed_proof(middle_deg)
            return
        if self.best_deg is not None and proven_deg <= self.margin_deg:
            return
        self.best_deg, self.margin_deg = middle_deg, proven_deg
        if self._climbs:
            self.best_deg, self.margin_deg = _climb(self._gaps, self._layout, middle_deg, proven_deg)
        self.to_beat_deg = max(self.to_beat_deg, self.margin_deg + self._tolerance_deg)

    def _count_failed_proof(self, angles_deg: np.ndarray) -> None:
        """Give up after too many designs in which the exact check met neither a gap nor a proof."""
        seen_deg, _ = self._gaps.largest_margin_in_box(angles_deg, np.zeros(3))
        self._num_failed_proofs += seen_deg >= 0
        if self._num_failed_proofs > self._max_failed_proofs:
            self._give_up(angles_deg)

    def _give_up(self, angles_deg: np.ndarray) -> None:
        raise UndecidedError(
            f"{self._orbit_height_m / 1e3:g} km: whether {self._layout} covers is undecided. It is too close "
            f"to call near the angles {np.round(angles_deg, 7).tolist()} (degrees)"
        )

    def result(
        self,
        margin_lost_deg: float = MARGIN_LOST_BY_ROUNDING_deg,
        precision_deg: float = FINEST_TOLERANCE_deg,
    ) -> LayoutResult:
        """Return the best design so far with angles of few decimals.

        They may cost as much margin as `margin_lost_deg`. The margin is proven to within `precision_deg`.
        """
        if self.best_deg is None:
            return LayoutResult(None, None, self.num_checks)
        rounded = _with_few_decimals(
            self._zone, self._orbit_height_m, self._layout, self.best_deg, margin_lost_deg, precision_deg
        )
        return LayoutResult(*rounded, self.num_checks)


def always_has_a_gap(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> bool:
    """Return whether every choice of angles is proven to have a gap. False proves nothing.

    It gives up at the first choice at which no gap is found, so it is quick where `first_design` would have
    to prove that a design covers.
    """
    gaps = LastingGaps(layout, orbit_height_m, zone)
    first_deg, last_deg = layout.angle_ranges_deg.T
    boxes = [_Box(0.0, 0, (first_deg + last_deg) / 2, (last_deg - first_deg) / 2)]
    while boxes:
        box = boxes.pop()
        if gaps.largest_margin_in_box(box.middle_deg, box.half_widths_deg)[0] < 0:
            continue
        gaps.look_for_gaps(box.middle_deg, box.half_widths_deg)
        largest_deg, widest = gaps.largest_margin_in_box(box.middle_deg, box.half_widths_deg)
        if largest_deg < 0:
            continue
        seen_deg, _ = gaps.largest_margin_in_box(box.middle_deg, np.zeros(3))
        if seen_deg >= 0 or box.half_widths_deg.max() < NARROW_BOX_deg:
            return False
        boxes += [_Box(0.0, 0, *half) for half in _halves(box, widest)]
    return True


def _with_few_decimals(
    zone: ZoneRequirement,
    orbit_height_m: float,
    layout: Layout,
    angles_deg: np.ndarray,
    margin_lost_deg: float,
    precision_deg: float,
) -> tuple[Design, float]:
    """Return a covering design with its angles rounded, and the margin that is proven for the rounded one.

    A stored design is typed in again by people, and rounding it later could open a gap. It gets the fewest
    decimals that cost at most `margin_lost_deg` and at most half of the margin.
    """
    exact = layout.at(orbit_height_m, angles_deg)
    margin_deg = _proven_margin_deg(exact, zone, precision_deg)
    if margin_deg < 0:
        raise UndecidedError(f"{exact} was proven to cover, but not again")
    least_deg = max(margin_deg / 2, margin_deg - margin_lost_deg)
    for num_decimals in range(2, 10):
        rounded = layout.at(orbit_height_m, layout.rounded(angles_deg, num_decimals))
        rounded_margin_deg = _proven_margin_deg(rounded, zone, precision_deg)
        if rounded_margin_deg >= least_deg:
            return rounded, rounded_margin_deg
    return exact, margin_deg


def _proven_margin_deg(design: Design, zone: ZoneRequirement, precision_deg: float) -> float:
    """Return a margin that is proven to within `precision_deg`, or negative if none is.

    If that takes more points than the exact check allows, the margin is only proven not to be negative, which
    takes fewer.
    """
    verdict = check_exactly(design, zone, precision_deg)
    if verdict.is_undecided:
        verdict = find_gap(design, zone, ANY_MARGIN_deg)
    return verdict.margin_lower_bound_deg


def _halves(box: _Box, angle: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """Cut a box in two across one angle."""
    half_widths_deg = box.half_widths_deg.copy()
    half_widths_deg[angle] /= 2
    away = np.zeros(3)
    away[angle] = half_widths_deg[angle]
    return [(box.middle_deg - away, half_widths_deg), (box.middle_deg + away, half_widths_deg)]


def _draw_designs(zone: ZoneRequirement, orbit_height_m: float, layout: Layout, count: int) -> None:
    """Check that designs drawn at random have a gap, with the exact check and with the simulation.

    Two outcomes confirm nothing and contradict nothing: the exact check stays undecided, or the gap that it
    meets first is so shallow that the simulation may round it away. The log then says what the simulation
    sees elsewhere.
    """
    first_deg, last_deg = layout.angle_ranges_deg.T
    random = np.random.default_rng(layout.num_planes)
    for share in random.random((count, 3)):
        design = layout.at(orbit_height_m, first_deg + share * (last_deg - first_deg))
        verdict = find_gap(design, zone)
        if verdict.has_gap and is_confirmed_by_simulation(design, zone, verdict):
            continue
        if verdict.is_covered or verdict.lowest_margin_deg < -ROUNDING_deg:
            raise ArithmeticError(f"{design} was ruled out, but no gap is found in it")
        logger.debug(_without_confirmation(design, zone))


def _without_confirmation(design: Design, zone: ZoneRequirement) -> str:
    """Return what is on record of a design that is ruled out, but whose gap the control did not confirm."""
    name = (
        f"{design.num_planes} x {design.sats_per_plane} at {design.orbit_height_m / 1e3:g} km and "
        f"{full_angle(design.inclination_deg)} degrees is proven to have a gap"
    )
    undecided = "the exact check, run again as a control, did not come to a clear answer"
    gap = gap_seen(design, zone)
    if gap is None:
        return f"{name}; {undecided}."
    number = zone.min_satellites_in_view
    satellite = "highest satellite" if number == 1 else f"satellite number {number} from the highest"
    return (
        f"{name}: at the latitude {gap.latitude_deg:.4f} degrees the {satellite} stands at "
        f"{gap.elevation_deg:.4f} degrees at one moment, in the simulation; {undecided}."
    )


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
        if layout.has_separate_planes(tried_deg) and gaps.look_for_gaps(tried_deg, point) > margin_deg:
            proven_deg = gaps.prove(tried_deg, point, layout.margin_tolerance_deg / 100)
            if proven_deg > margin_deg:
                angles_deg, margin_deg = tried_deg, proven_deg
                step_deg *= 1.5
        step_deg *= 0.97
    return angles_deg, margin_deg
