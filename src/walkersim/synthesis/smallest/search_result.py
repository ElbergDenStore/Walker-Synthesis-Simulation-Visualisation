"""What is known of the smallest constellations: of one orbit height, and of all.

`answer_is` says in one of six ways what may be said of the smallest design found, and `designs` is the choice
between fewer satellites and fewer planes. The search may still be running, or have been stopped: then
`is_finished` is False. `result_files.py` writes and reads all this.

What is proven is decided here, and of one kind of constellation in `kind_result.py`, and nowhere else. The
command (`report.py`, `open_questions.py`) and the website (`web/search_words.py`) each have their own
sentences, and ask here which of them is true.
"""

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.synthesis.smallest.found_design import FoundDesign, UndecidedLayout, unbeaten
from walkersim.synthesis.smallest.kind_result import KindResult, not_searched_yet
from walkersim.synthesis.smallest.lower_orbits import elevation_with_room_deg, has_room
from walkersim.synthesis.smallest.search import LARGEST_SIZE_IN_TRADE

__all__ = ["HeightResult", "KindResult", "SmallestSearchResult", "not_searched_yet"]

THE_SMALLEST = "the smallest"
"""Every constellation searched for with fewer satellites is proven to have a gap."""
FEWER_UNDECIDED = "enough, fewer undecided"
"""The number is enough, and all smaller constellations have been searched, but for some layout among them it
could not be decided. Fewer planes may still be looked for."""
SMALLEST_SO_FAR = "smallest so far"
"""The number is enough, but not all smaller constellations have been searched."""
NONE_FOUND = "none found"
"""The search is over, and nothing covers as far as it went."""
NONE_FOUND_SOME_UNDECIDED = "none found, some undecided"
"""The search is over without a design, but some layout that could not be decided may cover."""
NONE_SO_FAR = "none so far"
"""Nothing covers yet, and the search is not over: it still runs, or it was stopped."""

FEW_MORE_SATELLITES = 1.05
MANY_FEWER_PLANES = 0.5
"""A design with at most 5 % more satellites and fewer than half the planes is mostly the better bargain: a
plane takes launches of its own."""


@dataclass(frozen=True)
class FewerPlanes:
    """What a finished search has proven of each number of planes below that of its last design, each in one
    of three groups. None has a design up to `HeightResult.complete_up_to` satellites. Of one kind, a larger
    design may be known."""

    never_cover: tuple[int, ...]
    """So many planes leave a gap however many satellites they hold."""
    undecided: tuple[int, ...]
    """A layout with so many planes could not be decided, so nothing is said of them."""
    not_enough: tuple[int, ...]
    """So many planes leave a gap with up to `HeightResult.complete_up_to` satellites. Of those with more, not
    all were searched."""


@dataclass(frozen=True)
class HeightResult:
    """What a search found at one orbit height."""

    orbit_height_km: float
    kinds: tuple[KindResult, ...]
    has_best_margins: bool
    """False as long as the designs are the first ones that cover, with whatever margin."""
    made_with: dict[str, Any]
    """Commit, package versions and number of processors."""

    @property
    def complete_up_to(self) -> float:
        """The size up to which every kind was searched; infinite if none was left out at any size."""
        return min(kind.complete_up_to for kind in self.kinds)

    @property
    def designs(self) -> list[FoundDesign]:
        """The choice: the designs of all kinds that no other beats in both satellites and planes, the fewest
        satellites first.

        Once the height `is_finished`, each has the fewest satellites of all kinds for its number of planes or
        fewer, but for what is `undecided`. So the choice then ends at `complete_up_to`: a larger design of
        one kind may be beaten by one of the other that was not searched for. Before, each is only known to
        cover.
        """
        choice = unbeaten(design for kind in self.kinds for design in kind.designs)
        if not self.is_finished:
            return choice
        return [*choice[:1], *(design for design in choice[1:] if design.num_sats <= self.complete_up_to)]

    @property
    def kinds_without_smallest(self) -> list[str]:
        """The kinds whose search still goes on without a design. Each is searched until it has its smallest
        one, also above the number of satellites that is enough in the other kind."""
        return [kind.kind for kind in self.kinds if not kind.designs and not kind.is_finished]

    @property
    def undecided(self) -> list[tuple[str, UndecidedLayout]]:
        """The kind and the numbers of every undecided layout that would belong to the choice if it covers,
        the smallest first."""
        return sorted(
            (
                (kind.kind, layout)
                for kind in self.kinds
                for layout in kind.undecided_layouts
                if not any(layout.is_beaten_by(design) for design in self.designs)
            ),
            key=lambda pair: (pair[1].num_sats, pair[1].num_planes),
        )

    @property
    def every_line_is_fewest(self) -> bool:
        """Whether each of `designs` is proven to have the fewest satellites, of all kinds searched, for its
        number of planes or fewer. False without a design."""
        is_searched = self.is_finished and self.answer_is != SMALLEST_SO_FAR
        return bool(self.designs) and is_searched and not self.undecided

    @property
    def is_whole_trade(self) -> bool:
        """Whether every kind was searched up to twice the satellites of `smallest`: if fewer planes than
        those of `designs` cover with so many, that is only where a layout is `undecided`. False without a
        design."""
        return (
            self.smallest is not None
            and self.complete_up_to >= LARGEST_SIZE_IN_TRADE * self.smallest.num_sats
        )

    @property
    def with_far_fewer_planes(self) -> FoundDesign | None:
        """The smallest of `designs` that has hardly more satellites than `smallest` and far fewer planes
        (`FEW_MORE_SATELLITES`, `MANY_FEWER_PLANES`). None if there is none."""
        for design in self.designs[1:]:
            is_little_larger = design.num_sats <= FEW_MORE_SATELLITES * self.smallest.num_sats
            if is_little_larger and design.num_planes < MANY_FEWER_PLANES * self.smallest.num_planes:
                return design
        return None

    @property
    def fewer_planes(self) -> FewerPlanes:
        """What is proven of fewer planes than those of the last design. Only for a finished height. Without a
        design there is no such number of planes, and all groups are empty."""
        fewer = range(1, self.designs[-1].num_planes) if self.designs else ()
        in_doubt = {layout.num_planes for _, layout in self.undecided}
        never = [planes for planes in fewer if self._never_covers_with(planes)]
        undecided = [planes for planes in fewer if planes in in_doubt and planes not in never]
        rest = [planes for planes in fewer if planes not in never and planes not in undecided]
        return FewerPlanes(tuple(never), tuple(undecided), tuple(rest))

    @property
    def fewer_planes_never_cover(self) -> bool:
        """Whether fewer planes than those of the last design are proven never to cover, at any number of
        satellites. Mostly they are not: the search for fewer planes ends at twice the smallest size. False
        without a design."""
        return bool(self.designs) and all(map(self._never_covers_with, range(1, self.designs[-1].num_planes)))

    @property
    def never_covers(self) -> bool:
        """Whether it is proven that nothing that was searched for covers, at any number of satellites."""
        return all(kind.never_covers for kind in self.kinds)

    def _never_covers_with(self, num_planes: int) -> bool:
        return all(kind.never_covers_with(num_planes) for kind in self.kinds)

    @property
    def smallest(self) -> FoundDesign | None:
        """The design with the fewest satellites, or None if nothing covers."""
        return self.designs[0] if self.designs else None

    @property
    def undecided_with_fewer_satellites(self) -> list[UndecidedLayout]:
        """The undecided layouts with fewer satellites than `smallest`: if one covers, it is smaller."""
        return self.undecided_below(math.inf if self.smallest is None else self.smallest.num_sats)

    def undecided_below(self, num_sats: float) -> list[UndecidedLayout]:
        """Return the layouts of `undecided` with fewer satellites."""
        return [layout for _, layout in self.undecided if layout.num_sats < num_sats]

    def is_searched_below(self, num_sats: int) -> bool:
        """Return whether every constellation of every kind with fewer satellites was searched."""
        return all(kind.is_searched_below(num_sats) for kind in self.kinds)

    @property
    def is_finished(self) -> bool:
        """Whether every kind was searched to its end."""
        return all(kind.is_finished for kind in self.kinds)

    @property
    def answer_is(self) -> str:
        """What `smallest` is: `THE_SMALLEST` or another of the constants above. It can be the smallest before
        the height is finished, while fewer planes are still looked for."""
        if self.smallest is None and not self.is_finished:
            return NONE_SO_FAR
        if self.smallest is None:
            return NONE_FOUND_SOME_UNDECIDED if self.undecided else NONE_FOUND
        if not self.is_searched_below(self.smallest.num_sats):
            return SMALLEST_SO_FAR
        return FEWER_UNDECIDED if self.undecided_with_fewer_satellites else THE_SMALLEST


@dataclass(frozen=True)
class SmallestSearchResult:
    """A search as read from its folder, whether it is over or not."""

    folder: Path
    config: SmallestSearchConfig
    heights: tuple[HeightResult, ...]
    """The orbit heights whose search has begun, lowest first."""

    @property
    def is_finished(self) -> bool:
        """Whether every orbit height was searched to its end. Better margins may still be looked for."""
        return self.num_heights_finished == len(set(self.config.orbit_height_values_km()))

    @property
    def num_heights_finished(self) -> int:
        """How many orbit heights were searched to their end."""
        return sum(height.is_finished for height in self.heights)

    @property
    def smallest(self) -> FoundDesign | None:
        """The design with the fewest satellites of all heights; of several, the lowest."""
        found = [height.smallest for height in self.heights if height.smallest is not None]
        return min(found, key=lambda design: design.num_sats, default=None)

    @property
    def undecided_with_fewer_satellites(self) -> list[UndecidedLayout]:
        """The undecided layouts of all orbit heights with fewer satellites than `smallest`; without a design,
        all."""
        fewest = math.inf if self.smallest is None else self.smallest.num_sats
        return [layout for height in self.heights for layout in height.undecided_below(fewest)]

    @property
    def without_room(self) -> list[FoundDesign]:
        """The designs of all orbit heights that have no room for real orbits: if all their satellites flew as
        much lower as real ones do, their margin would not be enough. An estimate (`lower_orbits.py`), not a
        proof."""
        return [
            design
            for height in self.heights
            for design in height.designs
            if not has_room(design, self.config.min_elevation_deg)
        ]

    @property
    def has_room(self) -> bool:
        """Whether `smallest` is not one of those `without_room`. False without a design."""
        return self.smallest is not None and self.smallest not in self.without_room

    @property
    def elevation_with_room_deg(self) -> float:
        """A minimum elevation to ask for instead of that of the configuration, if a design has no room: what
        covers at it, from any orbit height of the search, still keeps the one asked for if it flies as
        much lower."""
        heights_m = [height_km * 1e3 for height_km in self.config.orbit_height_values_km()]
        return max(elevation_with_room_deg(height_m, self.config.min_elevation_deg) for height_m in heights_m)

    @property
    def answer_is(self) -> str:
        """What `smallest` is, among all orbit heights of the configuration: `THE_SMALLEST` or another of the
        constants above."""
        if self.smallest is None and not self.is_finished:
            return NONE_SO_FAR
        if self.smallest is None:
            return NONE_FOUND_SOME_UNDECIDED if self.undecided_with_fewer_satellites else NONE_FOUND
        has_every_height = len(self.heights) == len(set(self.config.orbit_height_values_km()))
        fewest = self.smallest.num_sats
        if not has_every_height or not all(height.is_searched_below(fewest) for height in self.heights):
            return SMALLEST_SO_FAR
        return FEWER_UNDECIDED if self.undecided_with_fewer_satellites else THE_SMALLEST
