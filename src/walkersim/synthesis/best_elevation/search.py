"""The highest elevation that at most N satellites guarantee, and what fewer planes cost.

    horizon = ZoneRequirement((54.58, 83.67), min_elevation_deg=0.0)
    answer = best_elevations(horizon, 1000e3, DeltaFamily(), num_sats=56)
    answer.best.min_elevation_deg      # 20.39
    answer.designs                     # the best with 2, 3 and 4 planes

**What is found.** A design *guarantees* the elevation e if every place of the band always has a satellite at
e or higher; if k satellites are needed, k of them. That is what the exact check decides ("the design covers
at the minimum elevation e"). The answer is given in whole hundredths of a degree. For the elevation e of the
best design, two things are proven:

- the design guarantees e, with its angles as printed: `find_gap` proves it at e itself;
- no design of the family with at most N satellites guarantees e + 0.01, or a little more where a question
  could not be decided (below).

**Why one pass is enough.** Whether a design guarantees an elevation is asked at one limit after the other,
and the orbits do not depend on the limit. So a design that guarantees e guarantees everything below, and one
that has a gap at e has one at every elevation above. The search keeps the best elevation so far and asks of
each layout (planes, satellites per plane and phasing, see `smallest/layouts.py`) the question of the main
search: does it cover, at some choice of its angles, one hundredth above the best so far?

- If not, the layout is settled for good. The best elevation only rises, so the layout has a gap at every
  choice of angles one hundredth above the final answer too.
- If so, the search looks for the best angles of that layout nearby, and asks again one hundredth above those.
  This ends with a no, which settles the layout as well.

Each layout therefore gets one no, and a yes only while it is the best so far. A bisection over the elevation
would ask all layouts about twelve times.

**Undecided questions.** The main search can stay undecided at a limit that the best angles of a layout meet
almost exactly. This happens above all with a single ring of satellites above the equator, where the worst
places lie along a whole curve. Then the question is asked again 0.01, 0.02, 0.04 ... degrees higher, until it
is answered. A no there settles the layout at that limit. All further layouts are asked at that limit too, and
the second side of the answer names it.

**Fewer planes.** The layouts come in the order of their number of planes. So when all with up to P planes are
settled, the best so far is the answer for up to P planes, by the same argument, and the limit asked by then
is the second side of it. Each number of planes that raises the answer gives one design.

**Which proofs this rests on.** Every question is one of the main search at a fixed minimum elevation: the yes
is the exact check of one design, the no is `first_design` of `smallest/best_angles.py`. The bound on the
number of satellites (`smallest/size_bound.py`) is also used at a fixed elevation: sizes that are too small
one hundredth above the best so far are too small above that. What the main search concludes from one orbit
height to a lower one, or from planes of ever more satellites, is not used. The search for the best angles of
a layout proves nothing and does not need to: if it misses them, the next question is answered with yes once
more.

**While it runs.** An `ElevationAnswer` that is not finished says up to which number of planes all layouts are
settled. For these its two sides hold as above. Of more planes it holds the designs found so far, and no
second side.
"""

import logging
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import partial

import numpy as np

from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, find_gap
from walkersim.exact_coverage.margin import margin_geometry
from walkersim.synthesis.parallel import MapInOrder
from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.smallest.best_angles import (
    UndecidedError,
    better_design,
    first_design,
)
from walkersim.synthesis.smallest.found_design import FoundDesign, as_found
from walkersim.synthesis.smallest.layouts import Family, Layout
from walkersim.synthesis.smallest.size_bound import fewest_satellites

logger = logging.getLogger(__name__)

STEP_deg = 0.01
"""The two sides of the answer are this far apart."""
CLIMB_TOLERANCE_deg = 0.01
MAX_BOXES_TO_CLIMB = 60
"""How well the best angles of a layout are looked for before the next question. Affects only the speed."""
HIGHEST_deg = 90.0
"""No design guarantees it: a satellite would have to stand straight above every place at all times."""


@dataclass(frozen=True)
class RatedDesign:
    """A design with the elevation at which every place always has enough satellites."""

    min_elevation_deg: float
    """Proven for exactly these angles, in whole hundredths of a degree."""
    design: FoundDesign
    """Its margin is what it has left at that elevation."""


@dataclass(frozen=True)
class PlaneLimit:
    """An elevation that no design with up to so many planes guarantees."""

    num_planes: int
    elevation_deg: float


@dataclass(frozen=True)
class ElevationAnswer:
    """What is proven of one family with at most so many satellites, at one orbit height."""

    designs: tuple[RatedDesign, ...]
    """For each number of planes that raises the elevation the best design, the fewest planes first. Empty if
    none guarantees the elevation where the search began."""
    limits: tuple[PlaneLimit, ...]
    """The other side, the fewest planes first. Each holds for all numbers of planes below that of the next
    one, the last for any number that is settled."""
    planes_settled: int | None
    """Every layout with so many planes or fewer is settled; None if all are, so if the search is finished."""

    @property
    def is_finished(self) -> bool:
        """Whether no layout is left to settle."""
        return self.planes_settled is None

    @property
    def best(self) -> RatedDesign | None:
        """The design that guarantees the highest elevation."""
        return self.designs[-1] if self.designs else None

    @property
    def has_proven_best(self) -> bool:
        """Whether `best` is proven to be the best of this family: none reaches one step more. False without a
        design."""
        return is_a_step_below(self.best, self.none_reaches_deg())

    def none_reaches_deg(self, num_planes: float = math.inf) -> float:
        """Return an elevation that is proven to be out of reach with up to `num_planes` planes: `STEP_deg`
        above the best design with so few, or a little more where a question could not be decided. Without
        such a design it is the elevation where the search began, or a little more. Where not all numbers of
        planes are settled, it is `HIGHEST_deg`, which nothing reaches."""
        if self.planes_settled is not None and num_planes > self.planes_settled:
            return HIGHEST_deg
        return [limit.elevation_deg for limit in self.limits if limit.num_planes <= num_planes][-1]


def one_step_above(elevation_deg: float) -> float:
    """Return the next hundredth of a degree."""
    return round(elevation_deg + STEP_deg, 2)


def is_a_step_below(rated: RatedDesign | None, none_reaches_deg: float) -> bool:
    """Return whether a design is proven to be the best of those of which none reaches an elevation: the two
    sides of the answer are then one step apart. If not, what lies between was not decided. Without a design
    nothing is the best."""
    return rated is not None and none_reaches_deg <= one_step_above(rated.min_elevation_deg)


def best_elevations(
    zone: ZoneRequirement,
    orbit_height_m: float,
    family: Family,
    num_sats: int,
    map_in_order: MapInOrder = lambda function, items: [function(item) for item in items],
    uses_all: bool = False,
    known: ElevationAnswer | None = None,
    follow: Callable[[ElevationAnswer], None] = lambda answer: None,
) -> ElevationAnswer:
    """Return the best designs of a family with at most `num_sats` satellites, or with exactly so many if it
    `uses_all`.

    Designs that do not guarantee the minimum elevation of `zone`, a whole hundredth, are of no interest.
    `map_in_order` may share out the work over several processors; the result does not depend on it. `follow`
    is told what is proven, after each number of planes and each group of layouts with a better design; a
    group is all with one number of planes and of satellites per plane. If the search is stopped with an
    exception, it goes on later from what `follow` was told last, given as `known`.
    """
    search = _Search(zone, orbit_height_m, family, map_in_order, known)
    fewest_planes, most_planes = family.num_planes_range
    if known is not None and known.planes_settled is not None:
        fewest_planes = max(fewest_planes, known.planes_settled + 1)
    for num_planes in range(int(fewest_planes), int(min(most_planes, num_sats)) + 1):
        for sats_per_plane in _sats_per_plane(num_sats, num_planes, family, uses_all):
            if num_planes * sats_per_plane < search.lower_bound:
                continue
            if search.settle(num_planes, family.layouts(num_planes, sats_per_plane)):
                follow(search.answer(planes_settled=num_planes - 1))
        follow(search.answer(planes_settled=num_planes))
    return search.answer(planes_settled=None)


def _sats_per_plane(num_sats: int, num_planes: int, family: Family, uses_all: bool) -> range:
    """Return the numbers of satellites per plane to try, the most first, because they are likely to be the
    best."""
    fewest, most = family.sats_per_plane_range
    largest = num_sats // num_planes
    if uses_all:
        is_possible = num_sats % num_planes == 0 and fewest <= largest <= most
        return range(largest, largest - 1 if is_possible else largest, -1)
    return range(int(min(largest, most)), int(fewest) - 1, -1)


class _Search:
    """The best designs so far, the fewest planes first, and what is asked of the next layouts."""

    def __init__(
        self,
        zone: ZoneRequirement,
        orbit_height_m: float,
        family: Family,
        map_in_order: MapInOrder,
        known: ElevationAnswer | None,
    ) -> None:
        self._orbit_height_m, self._family, self._map_in_order = orbit_height_m, family, map_in_order
        self.designs: list[RatedDesign] = []
        self.limits: list[PlaneLimit] = []
        self._ask(zone, num_planes=0)
        if known is not None:
            self.designs, self.limits = list(known.designs), list(known.limits)
            last = self.limits[-1]
            self._ask(_at(zone, last.elevation_deg), last.num_planes)

    def answer(self, planes_settled: int | None) -> ElevationAnswer:
        """Return what is proven, given up to how many planes all layouts are settled; None if all are."""
        return ElevationAnswer(tuple(self.designs), tuple(self.limits), planes_settled)

    def _ask(self, zone: ZoneRequirement, num_planes: int) -> None:
        """Ask for more from now on: no design so far, with up to `num_planes` planes, covers `zone`."""
        self._asked = zone
        if self.limits and self.limits[-1].num_planes == num_planes:
            self.limits.pop()
        self.limits.append(PlaneLimit(num_planes, zone.min_elevation_deg))
        self.lower_bound = fewest_satellites(zone, self._orbit_height_m, self._family.inclination_range_deg)
        """No smaller constellation does what is asked now, nor anything higher."""

    def settle(self, num_planes: int, layouts: Sequence[Layout]) -> bool:
        """Look for a better design among layouts of one number of planes, not smaller than before. Return
        whether there is one."""
        settled = self._map_in_order(partial(_settle, self._asked, self._orbit_height_m), layouts)
        better = [layout.best for layout in settled if layout.best is not None]
        if better:
            if self.designs and self.designs[-1].design.num_planes == num_planes:
                self.designs.pop()
            best = max(better, key=lambda rated: rated.min_elevation_deg)
            self.designs.append(best)
            planes = count_text(num_planes, "plane")
            logger.info(
                "%.2f degrees with %s of %d, so far",
                best.min_elevation_deg,
                planes,
                best.design.sats_per_plane,
            )
        none_reaches_deg = max(layout.none_reaches_deg for layout in settled)
        if none_reaches_deg > self._asked.min_elevation_deg:
            self._ask(_at(self._asked, none_reaches_deg), num_planes)
        return bool(better)


@dataclass(frozen=True)
class _SettledLayout:
    """What is proven of one layout over all its angles."""

    best: RatedDesign | None
    """Its best design from the elevation asked upwards, None if it has none there."""
    none_reaches_deg: float


def _at(zone: ZoneRequirement, min_elevation_deg: float) -> ZoneRequirement:
    return replace(zone, min_elevation_deg=min_elevation_deg)


def _settle(asked: ZoneRequirement, orbit_height_m: float, layout: Layout) -> _SettledLayout:
    """Return the best design of a layout that covers `asked`, and an elevation at which none covers."""
    best, step_deg = None, STEP_deg
    while asked.min_elevation_deg < HIGHEST_deg:
        try:
            result = first_design(asked, orbit_height_m, layout)
        except UndecidedError:
            logger.debug("Undecided at %.2f degrees: %s", asked.min_elevation_deg, layout)
            asked = _at(asked, min(round(asked.min_elevation_deg + step_deg, 2), HIGHEST_deg))
            step_deg *= 2
            continue
        if result.best is None:
            break
        tolerance_deg = max(CLIMB_TOLERANCE_deg, layout.margin_tolerance_deg)
        better = better_design(
            asked, orbit_height_m, layout, result.margin_deg, tolerance_deg, MAX_BOXES_TO_CLIMB
        )
        if better.best is not None and better.margin_deg > result.margin_deg:
            result = better
        best, step_deg = rate(result.best, asked, result.margin_deg), STEP_deg
        asked = _at(asked, one_step_above(best.min_elevation_deg))
    return _SettledLayout(best, asked.min_elevation_deg)


def rate(design: Design, zone: ZoneRequirement, margin_deg: float) -> RatedDesign:
    """Return a design with the highest whole hundredth of a degree that its margin allows, proven at that
    elevation.

    The design is known to cover `zone` with this margin, an angle at the Earth's centre. If the margin given
    is smaller than the true one, the design may guarantee a little more than is returned. A margin is the
    difference of one function of the limit and of the elevation of the satellite
    (`exact_coverage/margin.py`), so it says how high that satellite stands: the elevation at which `margin`
    returns it. The check at that elevation is made afresh all the same.
    """
    geometry = margin_geometry(design.orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg)
    above_deg = np.arange(round(one_step_above(zone.min_elevation_deg) / STEP_deg), 90 / STEP_deg) * STEP_deg
    is_guaranteed = np.degrees(geometry.margin(np.sin(np.radians(above_deg)))) <= margin_deg
    for elevation_deg in above_deg[is_guaranteed][::-1].round(2).tolist():
        verdict = find_gap(design, _at(zone, elevation_deg))
        if verdict.is_covered:
            return RatedDesign(elevation_deg, as_found(design, verdict.margin_lower_bound_deg))
    return RatedDesign(zone.min_elevation_deg, as_found(design, margin_deg))


def lower_bound_at(zone: ZoneRequirement, orbit_height_m: float, family: Family) -> int | None:
    """Return a number of satellites below which none of the family meets the requirement of `zone`. More may
    be needed. None if no number is enough."""
    lower_bound = fewest_satellites(zone, orbit_height_m, family.inclination_range_deg)
    return None if math.isinf(lower_bound) else int(lower_bound)
