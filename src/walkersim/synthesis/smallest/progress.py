"""What a search writes while it runs, and how it ends when its time is over.

    progress = Progress(folder, made_with, max_minutes=10)
    search = FamilySearch(zone, family, progress.watched(map_in_order))
    progress.begin(1000, ("delta", "star"))                 # heights/1000km.json is there from now on
    progress.follow(lambda searched_to: KindResult(...))    # how to say what is known at any moment

A search hands out its layouts in the order of their size. When it hands out one with N satellites, every
smaller one is settled. `watched` listens to that: it notes the size, and raises `TimeIsUpError` once the time
is over. The file then says what is proven until then.
"""

import math
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from walkersim.synthesis.parallel import MapInOrder
from walkersim.synthesis.sides import Side
from walkersim.synthesis.smallest.layouts import Layout
from walkersim.synthesis.smallest.result_files import (
    HeightResult,
    KindResult,
    not_searched_yet,
    read_search,
    write_designs,
    write_height,
)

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

    def begin(self, height_km: float, kinds: Sequence[str]) -> None:
        """Begin with an orbit height, of which nothing is known yet."""
        self._height_km = height_km
        self._kinds = {kind: not_searched_yet(kind) for kind in kinds}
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
