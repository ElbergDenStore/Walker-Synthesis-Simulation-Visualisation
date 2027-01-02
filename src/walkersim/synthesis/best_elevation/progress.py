"""What a search writes while it runs, and how it ends when its time is over.

    progress = Progress(folder, max_minutes=10, side=None)
    progress.write(height)                             # heights/1000km.json is there from now on
    follow = progress.follower_of("delta")
    best_elevations(..., progress.watched(map_in_order), follow=follow)     # tells what is proven, as it goes

`watched` hands out the layouts a few at a time and raises `TimeIsUpError` once the time is over. The file
then says what the search has told, and a later search goes on from there.

**What a stopped search keeps.** The search tells what is proven after each group of layouts, which is all
with one number of planes and of satellites per plane: `best_elevations` says when. Designs that the group
under way had found already are not kept, and the later search finds them again. It could not go on in the
middle of a group: from a better design it would ask the rest at a higher elevation, come to other angles of
the same quality, and so end with another result than a search that was never stopped.
"""

import math
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from walkersim.synthesis.best_elevation.result_files import read_search, write_designs, write_height
from walkersim.synthesis.best_elevation.search import ElevationAnswer
from walkersim.synthesis.best_elevation.search_result import HeightResult
from walkersim.synthesis.parallel import MapInOrder
from walkersim.synthesis.sides import Side
from walkersim.synthesis.smallest.layouts import Layout
from walkersim.synthesis.smallest.progress import SECONDS_BETWEEN_WRITING, TimeIsUpError


class Progress:
    """The file of the orbit height that is being searched, up to date to within a second, or to within a
    group of layouts if one takes longer."""

    height: HeightResult
    """What is known of it."""

    def __init__(self, folder: Path, max_minutes: float | None, side: Side | None) -> None:
        """`side` is where the users stand in the simulations of the designs (`sides.py`)."""
        self._folder, self._side = folder, side
        self._ends_at = math.inf if max_minutes is None else time.monotonic() + 60 * max_minutes
        self._written_at = -math.inf

    def write(self, height: HeightResult) -> None:
        """Take this for what is known of an orbit height, and write it with all that follows from it."""
        self.height = height
        self._write_height()
        write_designs(read_search(self._folder), self._side)

    def follower_of(self, kind: str) -> Callable[[ElevationAnswer], None]:
        """Return the function that takes what the search of one kind has proven."""
        (before,) = [known for known in self.height.kinds if known.kind == kind]
        begin_s = time.perf_counter()

        def follow(answer: ElevationAnswer) -> None:
            seconds = before.search_time_s + time.perf_counter() - begin_s
            now = replace(before, answer=answer, search_time_s=seconds)
            kinds = tuple(now if known.kind == kind else known for known in self.height.kinds)
            designs, self.height = self.height.designs, replace(self.height, kinds=kinds)
            if answer.is_finished or self.height.designs != designs:
                self.write(self.height)
            elif time.monotonic() - self._written_at > SECONDS_BETWEEN_WRITING:
                self._write_height()

        return follow

    def watched(self, map_in_order: MapInOrder, at_once: int) -> MapInOrder:
        """Return the same function for a search, which now ends when the time is over. It hands out `at_once`
        layouts at a time, because one number of planes can have hundreds."""

        def settle(function: Callable[[Layout], Any], layouts: Sequence[Layout]) -> list[Any]:
            settled = []
            for first in range(0, len(layouts), at_once):
                if time.monotonic() > self._ends_at:
                    self._write_height()
                    raise TimeIsUpError
                settled += map_in_order(function, layouts[first : first + at_once])
            return settled

        return settle

    def _write_height(self) -> None:
        write_height(self._folder, self.height)
        self._written_at = time.monotonic()
