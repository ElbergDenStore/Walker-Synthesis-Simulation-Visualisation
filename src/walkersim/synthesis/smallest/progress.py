"""What a search writes while it runs, and how it ends when its time is over.

    progress = Progress(folder, made_with, max_minutes=10, side=None)
    search = FamilySearch(zone, family, progress.watched(map_in_order))
    progress.begin(1000, [not_searched_yet("delta")])       # heights/1000km.json is there from now on
    deltas = KindAtHeight(search, "delta", 1000, progress)
    while deltas.find_next():                               # writes each design, and the sizes in between
        ...

A search hands out its layouts in the order of their size. When it hands out one with N satellites, every
smaller one is settled. `watched` listens to that: it notes the size, and raises `TimeIsUpError` once the time
is over. The file then says what is proven until then.
"""

import logging
import math
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from walkersim.synthesis.parallel import MapInOrder
from walkersim.synthesis.sides import Side
from walkersim.synthesis.smallest.found_design import FoundDesign, as_undecided
from walkersim.synthesis.smallest.layouts import Layout
from walkersim.synthesis.smallest.report import first_answer
from walkersim.synthesis.smallest.result_files import (
    HeightResult,
    KindResult,
    read_search,
    write_designs,
    write_height,
)
from walkersim.synthesis.smallest.search import FamilySearch

logger = logging.getLogger(__name__)

SECONDS_BETWEEN_WRITING = 1.0


class TimeIsUpError(Exception):
    """The search has used the time that it was given."""


class Progress:
    """The file of the orbit height that is being searched, always up to date to within a second."""

    def __init__(
        self, folder: Path, made_with: dict[str, Any], max_minutes: float | None, side: Side | None
    ) -> None:
        """`side` is where the users stand in the simulations of the designs (`sides.py`)."""
        self._folder, self._made_with, self._side = folder, made_with, side
        self._ends_at = math.inf if max_minutes is None else time.monotonic() + 60 * max_minutes
        self._height_km = 0.0
        self._kinds: dict[str, KindResult] = {}
        self._known_now: Callable[[int], KindResult]
        self._written_at = -math.inf

    def begin(self, height_km: float, kinds: Sequence[KindResult]) -> None:
        """Begin with an orbit height, of which `kinds` is what is known already."""
        self._height_km = height_km
        self._kinds = {kind.kind: kind for kind in kinds}
        self._write()

    def follow(self, known_now: Callable[[int], KindResult]) -> None:
        """Follow the search of one kind. `known_now` returns what it knows, given the size up to which all is
        settled."""
        self._known_now = known_now

    def watched(self, map_in_order: MapInOrder) -> MapInOrder:
        """Return the same function for a search, which now tells here how far it is."""

        def settle(function: Callable[[Layout], Any], layouts: Sequence[Layout]) -> list[Any]:
            is_over = time.monotonic() > self._ends_at
            if is_over or time.monotonic() - self._written_at > SECONDS_BETWEEN_WRITING:
                known = self._known_now(layouts[0].num_planes * layouts[0].sats_per_plane - 1)
                self._kinds[known.kind] = known
                self._write()
            self.check_time()
            return map_in_order(function, layouts)

        return settle

    def check_time(self) -> None:
        """Raise `TimeIsUpError` if the time is over."""
        if time.monotonic() > self._ends_at:
            raise TimeIsUpError

    def has_found(self, result: KindResult) -> None:
        """Write that a kind has one more design, or that its search is over, with all that follows from
        it."""
        self._kinds[result.kind] = result
        self._write()
        write_designs(read_search(self._folder), self._side)

    def _write(self) -> None:
        kinds = tuple(self._kinds.values())
        write_height(self._folder, HeightResult(self._height_km, kinds, False, self._made_with))
        self._written_at = time.monotonic()


class KindAtHeight:
    """The search of one kind at one orbit height, a design at a time."""

    def __init__(
        self,
        search: FamilySearch,
        kind: str,
        height_km: float,
        progress: Progress,
        come_next: Sequence[str] = (),
    ) -> None:
        """The kinds that `come_next` are searched after this one, and may need fewer satellites."""
        self._search, self.kind, self._height_km, self._progress = search, kind, height_km, progress
        self._come_next = come_next
        self._to_come = search.designs_at(height_km * 1e3)
        self._found: list[FoundDesign] = []
        self._seconds, self._begin_s = 0.0, 0.0
        self._is_over = False

    @property
    def smallest(self) -> FoundDesign | None:
        """The smallest design, which is the first one found."""
        return self._found[0] if self._found else None

    def find_next(self) -> bool:
        """Look for the next design, the smallest one first and then those with fewer planes. Write what is
        known after it, and return whether there may be another one."""
        if self._is_over:
            return False
        self._progress.follow(self._known)
        self._begin_s = time.perf_counter()
        design = next(self._to_come, None)
        if design is None:
            self._is_over = True
        else:
            self._found.append(design)
        result = self._known(self._search.searched_to)
        self._seconds = result.search_time_s
        self._progress.has_found(result)
        if len(self._found) == (0 if self._is_over else 1):
            logger.info(first_answer(self._height_km, result, self._come_next))
        return not self._is_over

    def _known(self, searched_to: int) -> KindResult:
        """Return what is known, given the size up to which all is settled."""
        search = self._search
        return KindResult(
            kind=self.kind,
            designs=tuple(self._found),
            lower_bound=None if math.isinf(search.lower_bound) else int(search.lower_bound),
            searched_to=searched_to,
            planes_that_never_cover=tuple(sorted(search.planes_that_never_cover)),
            num_undecided=len(search.undecided),
            undecided_planes=tuple(sorted(search.undecided_planes)),
            num_layouts=search.num_layouts,
            search_time_s=self._seconds + time.perf_counter() - self._begin_s,
            is_finished=self._is_over,
            undecided_layouts=tuple(map(as_undecided, search.undecided + search.undecided_with_fewer_planes)),
            is_complete_at_any_size=search.is_complete_at_any_size,
        )
