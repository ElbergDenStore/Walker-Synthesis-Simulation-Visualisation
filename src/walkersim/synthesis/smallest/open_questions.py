"""What a search has not settled, in words: layouts too close to call, and what was not searched any more."""

from collections.abc import Sequence

from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.smallest.found_design import UndecidedLayout
from walkersim.synthesis.smallest.search_result import HeightResult, SmallestSearchResult

NAMES = {"delta": "Walker Delta", "star": "Walker Star"}
LAYOUTS_NAMED = 5
"""Of a longer list of undecided layouts, only the number of the others is printed."""


def too_close_to_call(height: HeightResult) -> list[str]:
    """Return the undecided layouts that would change the choice if they cover, a line for each kind."""
    lines = []
    for kind in height.kinds:
        layouts = [layout for one, layout in height.undecided if one == kind.kind]
        if layouts:
            lines.append(f"Too close to call: {listed_layouts(kind.kind, layouts)}.")
        given_up = sorted({one.num_planes for one in layouts} & set(kind.undecided_planes))
        if given_up:
            lines.append(f"Larger {NAMES[kind.kind]}s in {listed_planes(given_up)} were then not searched.")
    return lines


def why_smaller_ones_may_cover(height: HeightResult) -> list[str]:
    """Return a line for each reason why the smallest design at an orbit height may not be the smallest."""
    smallest, at_height = height.smallest, f"At {height.orbit_height_km:g} km"
    lines = [
        f"{at_height}, {NAMES[kind.kind]}s were searched only up to {kind.complete_up_to} satellites, so "
        f"fewer than {smallest.num_sats} may be enough."
        for kind in height.kinds
        if kind.is_finished and kind.complete_up_to < smallest.num_sats - 1
    ]
    num_undecided = len(height.undecided_with_fewer_satellites)
    if num_undecided:
        lines.append(
            f"{at_height}, {smallest.num_sats} satellites are enough. Whether fewer are could not be decided "
            f"for {count_text(num_undecided, 'layout')}."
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
            if kind.searched_to == 0:
                lines.append(f"{where}: not searched.")
                continue
            what = "nothing"
            if kind.designs:
                what = f"nothing in fewer than {count_text(kind.designs[-1].num_planes, 'plane')}"
            lines.append(
                f"{where}: {what} with up to {count_text(kind.searched_to, 'satellite')} covers. More were "
                "not tried."
            )
    num_missing = len(set(search.config.orbit_height_values_km())) - len(search.heights)
    if num_missing:
        were = "was" if num_missing == 1 else "were"
        lines.append(f"{count_text(num_missing, 'orbit height')} {were} not searched.")
    return ["The search was stopped before its end.", *lines] if lines else []


def listed_layouts(kind: str, layouts: Sequence[UndecidedLayout]) -> str:
    """Return for example "57 satellites in 3 planes (Walker Delta)", without naming each phasing."""
    numbers = list(dict.fromkeys((layout.num_sats, layout.num_planes) for layout in layouts))
    said = [f"{num_sats} satellites in {count_text(planes, 'plane')}" for num_sats, planes in numbers]
    more = [f"{len(said) - LAYOUTS_NAMED} more"] if len(said) > LAYOUTS_NAMED else []
    return f"{_joined([*said[:LAYOUTS_NAMED], *more], 'and')} ({NAMES[kind]})"


def listed_planes(planes: Sequence[int]) -> str:
    numbers = [str(number) for number in planes]
    return f"{_joined(numbers, 'or')} {'plane' if numbers == ['1'] else 'planes'}"


def _joined(parts: Sequence[str], last_word: str) -> str:
    return f" {last_word} ".join(filter(None, [", ".join(parts[:-1]), parts[-1]]))
