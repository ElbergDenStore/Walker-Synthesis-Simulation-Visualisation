"""The search at one orbit height: the fewest satellites that cover, and what fewer planes cost.

    search = FamilySearch(zone, DeltaFamily(), map_in_order)
    for found in search.designs_at(1000e3):     # the fewest satellites first, then fewer and fewer planes
        ...

**The order of the work.** Sizes are taken from a proven lower bound (`size_bound.py`) upwards. Within a size,
the layouts with the fewest planes come first, and each is settled at every value of its open angles
(`best_angles.py`). The first one that covers says how many satellites are needed, and in how few planes
that number can fly.

**Fewer planes.** Then the search goes on upwards, with only the layouts that have fewer planes than that. The
sizes below are settled for all of them already. So each find has the fewest satellites of its family for its
number of planes or any lower one. The search ends when every lower number of planes is proven never to cover,
or at `LARGEST_SIZE_IN_TRADE` times the smallest size. `searched_to` and `is_complete_at_any_size` say
how far the finds are complete.

**Two families** are compared only as far as both are searched. So once both have their smallest design, each
is told the smaller of the two sizes (`smallest_known`), and ends at `LARGEST_SIZE_IN_TRADE` times that.

**Undecided layouts.** Now and then neither a covering design nor a gap at every choice of angles can be
shown. Such a layout is kept in `undecided`, or in `undecided_with_fewer_planes` once the smallest design is
found. The search for fewer planes then gives up that number of planes, because larger layouts with as many
are mostly as close to call, and each takes seconds.

**Orbit heights** must come from the greatest downwards. A layout with a gap at every choice of angles has one
at every lower height too (`candidates_left` in `walkersim/synthesis/sweep.py`), and so do planes that never
cover. This holds for a Star as well, because its angles are open instead of designed for each height. A
`FamilySearch` remembers what it has settled.
"""

import logging
import math
from collections.abc import Iterator
from functools import partial
from itertools import islice

from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.synthesis.parallel import MapInOrder
from walkersim.synthesis.smallest.best_angles import (
    LayoutResult,
    UndecidedError,
    better_design,
    first_design,
)
from walkersim.synthesis.smallest.found_design import FoundDesign, as_found
from walkersim.synthesis.smallest.layouts import Family, Layout, layouts_of_size
from walkersim.synthesis.smallest.size_bound import fewest_satellites, planes_never_cover

logger = logging.getLogger(__name__)

LARGEST_SIZE_IN_TRADE = 2
"""Where the search for fewer planes ends, in units of the smallest size. The fewest planes that can cover at
all often need many times as many satellites, which nobody would launch."""
LARGEST_SIZE = 10
"""In units of the lower bound: where a search ends that has found nothing."""
HOPEFUL_IN_A_ROW = 3
MOST_PLANES_TESTED = 100
"""When to stop asking which numbers of planes never cover; affects only the speed."""
IMPROVEMENT_deg = 0.01
"""A larger margin is worth looking for if it is larger by this, about 1 km on the ground."""
MARGIN_TOLERANCE_deg = 1e-4
"""How far the margin that is told in the end may be below the true one."""
MAX_BOXES_FOR_MARGIN = 300
"""How long a larger margin is looked for in one layout. A number of steps and not a time, so that every
machine finds the same."""


class FamilySearch:
    """The search for the smallest design of one family, at one orbit height after the other, highest
    first."""

    def __init__(
        self,
        zone: ZoneRequirement,
        family: Family,
        map_in_order: MapInOrder = lambda function, items: [function(item) for item in items],
        layouts_at_once: int = 1,
    ) -> None:
        """`map_in_order` may share out the work over several processors, `layouts_at_once` at a time. The
        result does not depend on it."""
        self._zone, self._family = zone, family
        self._map_in_order, self._layouts_at_once = map_in_order, layouts_at_once
        self.layouts_with_gaps: set[Layout] = set()
        """Those with at least `smallest_above` satellites."""
        self.smallest_above = 1
        """The smallest size that covers at the last orbit height. Every smaller one is settled."""
        self.planes_that_never_cover: set[int] = set()
        """So many planes leave a gap however many satellites they hold."""
        self._hopeful_planes: set[int] = set()
        """Those tested at the present height for which it was not proven."""
        self._is_first = True
        """Whether the smallest design is still being looked for."""
        self.undecided: list[Layout] = []
        """Layouts smaller than the smallest design at the present height that may cover: neither a covering
        design nor a gap at every choice of angles could be shown."""
        self.undecided_planes: set[int] = set()
        """Numbers of planes that the search for fewer planes gave up at an undecided layout. Larger layouts
        with as many planes are not searched."""
        self.undecided_with_fewer_planes: list[Layout] = []
        """Those layouts."""
        self.smallest_known = math.inf
        """A number of satellites that is enough in another family at the present height. The search for fewer
        planes ends at `LARGEST_SIZE_IN_TRADE` times this, if that is earlier. Set it once the first design is
        given."""
        self.lower_bound = 1.0
        """Fewer satellites are never enough at the present height."""
        self.searched_to = 0
        """The largest size of which every layout with few enough planes is settled at the present height."""
        self.is_complete_at_any_size = False
        """Whether the search at the present height ended because no lower number of planes can cover with any
        number of satellites. If not, nothing is known of designs with more than `searched_to`. Numbers of
        planes that were given up as undecided are left out of this."""
        self.num_layouts = self.num_checks = 0
        """How many layouts were settled at the present height, and how many boxes of angles that took."""

    def designs_at(self, orbit_height_m: float) -> Iterator[FoundDesign]:
        """Give the smallest design, and then those with fewer planes and more satellites, as far as there are
        any.

        The angles are the first that cover, not the best (`with_larger_margin`).
        """
        self.undecided, self.num_layouts, self.num_checks, self.searched_to = [], 0, 0, 0
        self._hopeful_planes, self.undecided_planes = set(), set()
        self.undecided_with_fewer_planes = []
        self.smallest_known, self.is_complete_at_any_size = math.inf, False
        self.lower_bound = fewest_satellites(self._zone, orbit_height_m, self._family.inclination_range_deg)
        if math.isinf(self.lower_bound):
            self.is_complete_at_any_size = True
            return
        most_planes = self._family.num_planes_range[1]
        size = max(int(self.lower_bound), self.smallest_above)
        largest_size = max(LARGEST_SIZE * self.lower_bound, size)
        self._is_first = True
        while size <= largest_size:
            if not self._may_cover(orbit_height_m, most_planes):
                self.is_complete_at_any_size = True
                return
            found = self.first_design_between(orbit_height_m, size, largest_size, most_planes)
            if found is None:
                return
            if self._is_first:
                self._is_first, smallest_size = False, found.num_sats
                if not self.undecided:
                    self.smallest_above = found.num_sats
            yield found
            largest_size = LARGEST_SIZE_IN_TRADE * min(smallest_size, self.smallest_known)
            size, most_planes = found.num_sats + 1, found.num_planes - 1

    def _may_cover(self, orbit_height_m: float, most_planes: float) -> bool:
        """Return whether some number of planes up to `most_planes` may be enough."""
        if math.isinf(most_planes):
            return True
        self._test_planes(orbit_height_m, most_planes)
        return any(self._is_open(num_planes) for num_planes in range(1, int(most_planes) + 1))

    def _is_open(self, num_planes: int) -> bool:
        return num_planes not in self.planes_that_never_cover | self.undecided_planes

    def _test_planes(self, orbit_height_m: float, most_planes: float) -> None:
        """Find out which numbers of planes up to `most_planes` never cover.

        It takes them in order and gives up when several in a row may be enough: more planes then mostly are,
        too. One that is not tested is only searched in vain.
        """
        num_hopeful = 0
        for num_planes in range(1, int(min(most_planes, MOST_PLANES_TESTED)) + 1):
            if num_planes in self.planes_that_never_cover:
                continue
            if num_planes not in self._hopeful_planes and planes_never_cover(
                self._zone, orbit_height_m, self._family, num_planes
            ):
                self.planes_that_never_cover.add(num_planes)
                num_hopeful = 0
                continue
            self._hopeful_planes.add(num_planes)
            num_hopeful += 1
            if num_hopeful == HOPEFUL_IN_A_ROW:
                return

    def first_design_between(
        self,
        orbit_height_m: float,
        first_size: int,
        last_size: float,
        most_planes: float = math.inf,
    ) -> FoundDesign | None:
        """Return the smallest covering design of `first_size` to `last_size` satellites, or None.

        With two equal sizes it answers whether any layout of that size covers. None is a proof unless
        `undecided` or `undecided_with_fewer_planes` has grown.
        """
        decide = partial(_decide, self._zone, orbit_height_m)
        layouts = self._open_layouts(first_size, last_size, most_planes)
        while batch := list(islice(layouts, self._layouts_at_once)):
            for layout, result in zip(batch, self._map_in_order(decide, batch), strict=True):
                if not self._is_open(layout.num_planes):  # given up by an earlier layout of this batch
                    continue
                self.num_layouts += 1
                self.num_checks += 0 if result is None else result.num_checks
                if result is None and self._is_first:
                    self.undecided.append(layout)
                elif result is None:
                    self.undecided_with_fewer_planes.append(layout)
                    self.undecided_planes.add(layout.num_planes)
                elif result.best is None:
                    self.layouts_with_gaps.add(layout)
                else:
                    found = as_found(result.best, result.margin_deg)
                    self.searched_to = found.num_sats
                    return found
        self.searched_to = int(last_size)
        return None

    def _open_layouts(self, first_size: int, last_size: float, most_planes: float) -> Iterator[Layout]:
        """Give the layouts that are not settled yet, the smallest first."""
        for size in range(first_size, int(last_size) + 1):
            for layout in layouts_of_size(size, self._family, most_planes):
                if self._is_open(layout.num_planes) and layout not in self.layouts_with_gaps:
                    yield layout
            logger.debug("Nothing with up to %d satellites covers", size)


def _decide(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> LayoutResult | None:
    """Settle one layout. None if it is undecided."""
    try:
        return first_design(zone, orbit_height_m, layout)
    except UndecidedError as error:
        logger.warning("%s", error)
        return None


def with_larger_margin(zone: ZoneRequirement, family: Family, found: FoundDesign) -> FoundDesign:
    """Return the design with the largest margin met among those with the same numbers of planes and
    satellites.

    That no better one exists is likely, but not proven. The margin itself is, to within
    `MARGIN_TOLERANCE_deg`.
    """
    orbit_height_m = found.orbit_height_km * 1e3
    best, margin_deg = found.design(), found.margin_deg
    for layout in family.layouts(found.num_planes, found.sats_per_plane):
        tolerance_deg = max(IMPROVEMENT_deg, layout.margin_tolerance_deg)
        result = better_design(zone, orbit_height_m, layout, margin_deg, tolerance_deg, MAX_BOXES_FOR_MARGIN)
        if result.best is not None and result.margin_deg > margin_deg:
            best, margin_deg = result.best, result.margin_deg
    verdict = check_exactly(best, zone, MARGIN_TOLERANCE_deg)
    return as_found(best, max(verdict.margin_lower_bound_deg, margin_deg))
