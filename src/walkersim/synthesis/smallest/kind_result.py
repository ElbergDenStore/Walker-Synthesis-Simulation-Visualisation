"""What is known of one kind of constellation at one orbit height: its designs, and what is proven of others.

`search_result.py` puts the kinds and the orbit heights together.
"""

import math
from dataclasses import dataclass

from walkersim.synthesis.smallest.found_design import FoundDesign, UndecidedLayout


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
    undecided_layouts: tuple[UndecidedLayout, ...]
    """All for which neither a covering design nor a gap at every choice of angles could be shown: those met
    before the smallest design, and then the one at which each of the `undecided_planes` was given up."""
    num_layouts: int
    """How many were settled at this height; the others had been at a greater one, or are below the bound."""
    search_time_s: float
    is_finished: bool
    """False while it is searched, and if the search was stopped. `designs` and `searched_to` then say what is
    proven so far: the first design is the smallest one all the same, unless a smaller layout is undecided,
    but some with fewer planes may be missing. Without a design, `searched_to` satellites or fewer are not
    enough, but for the undecided."""
    is_complete_at_any_size: bool
    """Whether nothing larger is left to search either, because no fewer planes can ever cover. The
    `undecided_planes` are left out of this."""

    @property
    def has_begun(self) -> bool:
        """Whether anything is settled yet."""
        return self.is_finished or self.searched_to > 0

    @property
    def undecided_before_smallest(self) -> list[UndecidedLayout]:
        """The undecided layouts that the search met before the first of `designs`, so no larger ones than it;
        all of them without a design."""
        if not self.designs:
            return list(self.undecided_layouts)
        return [layout for layout in self.undecided_layouts if layout.num_sats <= self.designs[0].num_sats]

    @property
    def undecided_planes(self) -> set[int]:
        """Numbers of planes, fewer than those of the smallest design, that were given up at an undecided
        layout. Larger layouts with as many planes were not searched."""
        before = self.undecided_before_smallest
        return {layout.num_planes for layout in self.undecided_layouts if layout not in before}

    @property
    def complete_up_to(self) -> float:
        """For any constellation of this kind with up to so many satellites that covers, one of `designs`
        needs no more satellites and no more planes. The undecided are left out of this."""
        return math.inf if self.is_finished and self.is_complete_at_any_size else self.searched_to

    @property
    def never_covers(self) -> bool:
        """Whether it is proven that no constellation of this kind covers, however many satellites it has: no
        orbit comes near enough to every latitude (`lower_bound` is None), or so few planes as are allowed
        always leave a gap."""
        nothing_was_met = not self.designs and not self.undecided_layouts
        return self.lower_bound is None or (nothing_was_met and math.isinf(self.complete_up_to))

    def is_searched_below(self, num_sats: int) -> bool:
        """Return whether every constellation of this kind with fewer satellites was searched. Only for
        numbers up to that of the smallest design: of larger ones, only those with fewer planes are."""
        return self.complete_up_to >= num_sats - 1

    def undecided_below(self, num_sats: float) -> list[UndecidedLayout]:
        """Return the undecided layouts with fewer satellites."""
        return [layout for layout in self.undecided_layouts if layout.num_sats < num_sats]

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
        undecided_layouts=(),
        num_layouts=0,
        search_time_s=0.0,
        is_finished=False,
        is_complete_at_any_size=False,
    )
