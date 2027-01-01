"""What is known of the smallest constellations: of one kind at one orbit height, of one height, and of all.

`answer_is` says in one of six ways what may be said of the smallest design found, and `designs` is the choice
between fewer satellites and fewer planes. The search may still be running, or have been stopped: then
`is_finished` is False. `result_files.py` writes and reads all this.

What is proven is decided here and nowhere else. The command (`report.py`, `open_questions.py`) and the
website (`web/search_words.py`) each have their own sentences, and ask here which of them is true.
"""

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.synthesis.smallest.found_design import FoundDesign, UndecidedLayout, unbeaten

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


@dataclass(frozen=True)
class KindResult:
    """What is known of one kind of constellation at one orbit height."""

    kind: str
    designs: tuple[FoundDesign, ...]
    """The fewest satellites first, each with fewer planes than the one before. Empty if nothing covers."""
    lower_bound: int | None
    """Fewer satellites are never enough, by a closed argument (`size_bound.py`). None if no number is."""
    searched_to: int
    """Every size up to here is settled, above the smallest design for fewer planes only."""
    planes_that_never_cover: tuple[int, ...]
    """So many planes leave a gap however many satellites they hold."""
    num_undecided: int
    """Layouts smaller than the smallest design for which neither a covering design nor a gap at every choice
    of angles could be shown. So a smaller design may exist."""
    undecided_planes: tuple[int, ...]
    """Numbers of planes, fewer than those of the smallest design, that were given up at an undecided layout.
    Larger layouts with as many planes were not searched."""
    num_layouts: int
    """How many were settled at this height; the others had been at a greater one, or are below the bound."""
    search_time_s: float
    is_finished: bool = True
    """False while it is searched, and if the search was stopped. `designs` and `searched_to` then say what is
    proven so far: the first design is the smallest one all the same, but some with fewer planes may be
    missing. Without a design, `searched_to` satellites or fewer are not enough."""
    undecided_layouts: tuple[UndecidedLayout, ...] = ()
    """All that could not be decided: those counted in `num_undecided`, and then the one at which each of the
    `undecided_planes` was given up."""
    is_complete_at_any_size: bool = False
    """Whether nothing larger is left to search either, because no fewer planes can ever cover."""

    @property
    def complete_up_to(self) -> float:
        """For any constellation of this kind with up to so many satellites that covers, one of `designs`
        needs no more satellites and no more planes. The undecided are left out of this."""
        return math.inf if self.is_finished and self.is_complete_at_any_size else self.searched_to

    @property
    def never_covers(self) -> bool:
        """Whether no constellation of this kind covers, however many satellites it has: no orbit comes near
        enough to every latitude (`lower_bound` is None), or so few planes as are allowed always leave a
        gap."""
        return self.lower_bound is None or (not self.designs and math.isinf(self.complete_up_to))

    @property
    def undecided_in_fewer_planes(self) -> list[UndecidedLayout]:
        """The undecided layouts with fewer planes than every one of `designs`; all of them without a design.
        Only if there is none is it proven that nothing in so few planes covers with `searched_to` satellites
        or fewer."""
        if not self.designs:
            return list(self.undecided_layouts)
        fewest_planes = self.designs[-1].num_planes
        return [layout for layout in self.undecided_layouts if layout.num_planes < fewest_planes]

    def never_covers_with(self, num_planes: int) -> bool:
        """Return whether so many planes are proven to leave a gap however many satellites they hold."""
        return self.lower_bound is None or num_planes in self.planes_that_never_cover

    def is_proven_fewest(self, design: FoundDesign) -> bool:
        """Return whether no constellation of this kind with as few planes covers with fewer satellites than
        one of `designs`."""
        return not any(layout.could_replace(design) for layout in self.undecided_layouts)


def not_searched_yet(kind: str) -> KindResult:
    """Return the result of a kind before its search begins: nothing is known."""
    return KindResult(
        kind=kind,
        designs=(),
        lower_bound=1,
        searched_to=0,
        planes_that_never_cover=(),
        num_undecided=0,
        undecided_planes=(),
        num_layouts=0,
        search_time_s=0.0,
        is_finished=False,
    )


@dataclass(frozen=True)
class FewerPlanes:
    """What a finished search has proven of each number of planes below that of its last design. None of them
    has a design, and each is in one of three groups."""

    never_cover: tuple[int, ...]
    """So many planes leave a gap however many satellites they hold."""
    undecided: tuple[int, ...]
    """A layout with so many planes could not be decided, so nothing is said of them."""
    not_enough: tuple[int, ...]
    """So many planes leave a gap with up to `HeightResult.complete_up_to` satellites. More were not tried."""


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
        number of planes or fewer."""
        return self.is_finished and not self.undecided and self.answer_is != SMALLEST_SO_FAR

    @property
    def fewer_planes(self) -> FewerPlanes:
        """What is proven of fewer planes than those of the last design. Only for a finished height with a
        design."""
        fewer = range(1, self.designs[-1].num_planes)
        in_doubt = {layout.num_planes for _, layout in self.undecided}
        never = [planes for planes in fewer if self._never_covers_with(planes)]
        undecided = [planes for planes in fewer if planes in in_doubt and planes not in never]
        rest = [planes for planes in fewer if planes not in never and planes not in undecided]
        return FewerPlanes(tuple(never), tuple(undecided), tuple(rest))

    @property
    def has_fewest_planes(self) -> bool:
        """Whether the last design is proven to have the fewest planes with which anything covers, at any
        number of satellites. Mostly it is not: the search for fewer planes ends at twice the smallest
        size."""
        return all(self._never_covers_with(planes) for planes in range(1, self.designs[-1].num_planes))

    def _never_covers_with(self, num_planes: int) -> bool:
        return all(kind.never_covers_with(num_planes) for kind in self.kinds)

    @property
    def smallest(self) -> FoundDesign | None:
        """The design with the fewest satellites, or None if nothing covers."""
        return self.designs[0] if self.designs else None

    @property
    def undecided_with_fewer_satellites(self) -> list[UndecidedLayout]:
        """The undecided layouts with fewer satellites than `smallest`: if one covers, it is smaller."""
        layouts = [layout for _, layout in self.undecided]
        if self.smallest is None:
            return layouts
        return [layout for layout in layouts if layout.num_sats < self.smallest.num_sats]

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
        if self.complete_up_to < self.smallest.num_sats - 1:
            return SMALLEST_SO_FAR
        return FEWER_UNDECIDED if self.undecided_with_fewer_satellites else THE_SMALLEST

    @property
    def may_improve(self) -> bool:
        """Whether a smaller design than `smallest` may exist among those searched for: because the search is
        not that far, or because a smaller layout could not be decided. Only if it is False may anybody say
        that fewer satellites are not enough."""
        return self.answer_is not in (THE_SMALLEST, NONE_FOUND)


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
        undecided = [layout for height in self.heights for _, layout in height.undecided]
        return [layout for layout in undecided if layout.num_sats < fewest]

    @property
    def answer_is(self) -> str:
        """What `smallest` is, among all orbit heights of the configuration: `THE_SMALLEST` or another of the
        constants above."""
        if self.smallest is None and not self.is_finished:
            return NONE_SO_FAR
        if self.smallest is None:
            return NONE_FOUND_SOME_UNDECIDED if self.undecided_with_fewer_satellites else NONE_FOUND
        fewer = self.smallest.num_sats - 1
        has_every_height = len(self.heights) == len(set(self.config.orbit_height_values_km()))
        if not has_every_height or any(height.complete_up_to < fewer for height in self.heights):
            return SMALLEST_SO_FAR
        return FEWER_UNDECIDED if self.undecided_with_fewer_satellites else THE_SMALLEST
