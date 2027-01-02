"""What a search has not settled, in words: layouts too close to call, and what was not searched any more."""

from collections.abc import Sequence

from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.smallest.found_design import UndecidedLayout
from walkersim.synthesis.smallest.search_result import HeightResult, SmallestSearchResult
from walkersim.synthesis.smallest.those_searched import NAMES, joined, only_these

LAYOUTS_NAMED = 5
"""Of a longer list of undecided layouts, only the number of the others is printed."""


def too_close_to_call(height: HeightResult) -> list[str]:
    """Return the undecided layouts that would change the choice if they cover, a line for each kind."""
    lines = []
    for kind in height.kinds:
        layouts = [layout for one, layout in height.undecided if one == kind.kind]
        if layouts:
            lines.append(f"Too close to call: {listed_layouts(kind.kind, layouts)}.")
        given_up = sorted({one.num_planes for one in layouts} & kind.undecided_planes)
        if given_up:
            lines.append(f"Larger {NAMES[kind.kind]}s in {listed_planes(given_up)} were then not searched.")
    return lines


def why_smaller_ones_may_cover(search: SmallestSearchResult) -> list[str]:
    """Return a line for each reason why the smallest design of a search may not be the smallest, at every
    orbit height, also where nothing was found. `what_is_open` has what a stop has left."""
    lines, fewest = [], search.smallest.num_sats
    for height in search.heights:
        at_height = f"At {height.orbit_height_km:g} km"
        lines += [
            f"{at_height}, {NAMES[kind.kind]}s were searched only up to {kind.complete_up_to} satellites, so "
            f"fewer than {fewest} may be enough."
            for kind in height.kinds
            if kind.is_finished and not kind.is_searched_below(fewest)
        ]
        if undecided := height.undecided_below(fewest):
            lines.append(
                f"{at_height}, it could not be decided whether fewer than {fewest} are enough, for "
                f"{count_text(len(undecided), 'layout')}."
            )
    return lines


def what_is_open(search: SmallestSearchResult) -> list[str]:
    """Return what a search that was stopped has not settled, a line each; nothing for one that is over."""
    lines = []
    for height in search.heights:
        for kind in height.kinds:
            if kind.is_finished:
                continue
            where = f"{height.orbit_height_km:g} km, {NAMES[kind.kind]}"
            if not kind.has_begun:
                lines.append(f"{where}: not searched.")
                continue
            fewer = (
                f" in fewer than {count_text(kind.designs[-1].num_planes, 'plane')}" if kind.designs else ""
            )
            size = f"with up to {count_text(kind.searched_to, 'satellite')}"
            said = f"none of those searched{fewer} {size} covers."
            if kind.undecided_in_fewer_planes:
                said = f"{size}, none{fewer} was found that covers, but some are too close to call."
            lines.append(f"{where}: {said} More were not tried.")
    num_missing = len(set(search.config.orbit_height_values_km())) - len(search.heights)
    if num_missing:
        were = "was" if num_missing == 1 else "were"
        lines.append(f"{count_text(num_missing, 'orbit height')} {were} not searched.")
    stopped = f"The search was stopped before its end. {only_these(search.config)}".rstrip()
    return [stopped, *lines] if lines else []


def listed_layouts(kind: str, layouts: Sequence[UndecidedLayout]) -> str:
    """Return for example "57 satellites in 3 planes (Walker Delta)", without naming each phasing."""
    numbers = list(dict.fromkeys((layout.num_sats, layout.num_planes) for layout in layouts))
    said = [f"{num_sats} satellites in {count_text(planes, 'plane')}" for num_sats, planes in numbers]
    more = [f"{len(said) - LAYOUTS_NAMED} more"] if len(said) > LAYOUTS_NAMED else []
    return f"{joined([*said[:LAYOUTS_NAMED], *more])} ({NAMES[kind]})"


def listed_planes(planes: Sequence[int]) -> str:
    """Return for example "1, 2 or 4 planes", each number by itself."""
    numbers = [str(number) for number in planes]
    return f"{joined(numbers, 'or')} {'plane' if numbers == ['1'] else 'planes'}"
