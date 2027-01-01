"""Results of the search for the smallest constellation, built by hand in a line or two, for the tests of what
is proven:

    kind("delta", (45, 9), (52, 4), to=90, undecided=[(44, 4)])

is a finished search of Walker Deltas up to 90 satellites that found 45 in 9 planes and 52 in 4, and could not
decide about a layout of 44 in 4."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from walkersim.config import SmallestSearchConfig
from walkersim.synthesis.smallest.found_design import FoundDesign, UndecidedLayout
from walkersim.synthesis.smallest.kind_result import KindResult, not_searched_yet
from walkersim.synthesis.smallest.search_result import HeightResult, SmallestSearchResult

QUESTION = SmallestSearchConfig(
    kind="both", orbit_heights_km=(1000.0,), latitude_range_deg=(50.0, 60.0), min_elevation_deg=20.0
)


def kind(
    name: str,
    *designs: tuple[int, int],
    to: int,
    undecided: Sequence[tuple[int, int]] = (),
    never: Sequence[int] = (),
    is_finished: bool = True,
    at_any_size: bool = False,
    margin_deg: float = 0.5,
) -> KindResult:
    """Return what is known of one kind at 1000 km. Designs and undecided layouts are given as satellites and
    planes. It is searched up to `to` satellites, or completely `at_any_size`."""
    found = tuple(
        FoundDesign(1000.0, name, sats, planes, sats // planes, 0, 80.0, None, margin_deg)
        if name == "delta"
        else FoundDesign(1000.0, name, sats, planes, sats // planes, planes / 2, 90.0, 20.0, margin_deg)
        for sats, planes in designs
    )
    return replace(
        not_searched_yet(name),
        designs=found,
        searched_to=to,
        undecided_layouts=tuple(UndecidedLayout(planes, sats // planes, 0) for sats, planes in undecided),
        planes_that_never_cover=tuple(never),
        is_finished=is_finished,
        is_complete_at_any_size=at_any_size,
    )


def height(*kinds: KindResult, height_km: float = 1000.0) -> HeightResult:
    """Return the result of an orbit height, which its designs take over."""
    moved = (
        replace(one, designs=tuple(replace(design, orbit_height_km=height_km) for design in one.designs))
        for one in kinds
    )
    return HeightResult(height_km, tuple(moved), True, {})


def search(*heights: HeightResult, **settings: object) -> SmallestSearchResult:
    """Return a search of these orbit heights, with other `settings` of its configuration."""
    asked = tuple(one.orbit_height_km for one in heights)
    return SmallestSearchResult(
        Path(), replace(QUESTION, **{"orbit_heights_km": asked} | settings), tuple(heights)
    )
