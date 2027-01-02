"""What a search has found and what it has not settled, in words: for its result, and while it runs.

What is proven is decided in `synthesis/smallest/search_result.py`; here it is only said. The numbers are
those of the files that the search writes (`synthesis/smallest/result_files.py`). It settles the sizes in
their order, so the first constellation of each kind that is enough is the smallest of its kind, unless a
smaller one is too close to call, and whatever comes later has more satellites and fewer orbital planes. The
templates call all of this `found`.
"""

import math
from collections.abc import Sequence

from walkersim.angle_text import full_angle
from walkersim.config import SmallestSearchConfig
from walkersim.config.smallest_search import ZoneSearchConfig
from walkersim.plotting.plain_words import ARRANGEMENTS, TERMS, satellites_in_words
from walkersim.synthesis.smallest.search_result import (
    FEWER_UNDECIDED,
    NONE_FOUND_SOME_UNDECIDED,
    SMALLEST_SO_FAR,
    THE_SMALLEST,
    HeightResult,
    KindResult,
    SmallestSearchResult,
)
from walkersim.synthesis.smallest.those_searched import has_limits, joined, one_searched
from walkersim.synthesis.smallest.those_searched import only_these as only_these_in_degrees

__all__ = ["FEWER_UNDECIDED", "NONE_FOUND_SOME_UNDECIDED", "SMALLEST_SO_FAR", "THE_SMALLEST", "has_limits"]
"""What a search says of its answer (`answer_is`), which the templates compare, and whether it has limits."""


def comparison(height: HeightResult) -> str:
    """Return which kind of constellation the smallest one is, and what the other kind needs."""
    smallest = height.smallest
    own = ARRANGEMENTS[smallest.kind]
    others = [kind for kind in height.kinds if kind.kind != smallest.kind]
    if not others:
        return f"Only {own}s were searched."
    (other,) = others
    found = f"This is a {own}"
    if smallest.num_planes == 1:
        found = f"One {TERMS.orbital_plane} is enough here, which is the simplest {own}"
    if not other.designs:
        return f"{found}. {_not_found(other)}"
    smallest_other = other.designs[0]
    searched = "of those searched" if other.is_proven_fewest(smallest_other) else "that was found"
    return (
        f"{found}. The smallest {ARRANGEMENTS[other.kind]} {searched} has "
        f"{satellites_in_words(smallest_other.num_sats)}."
    )


def _not_found(kind: KindResult) -> str:
    """Return what is known of a kind without a design."""
    name = ARRANGEMENTS[kind.kind]
    if not kind.has_begun:
        return f"{name}s have not been searched."
    if kind.undecided_before_smallest:
        return f"No {name} was found that is enough, but some are too close to call."
    if not kind.is_finished:
        return f"{_none_up_to(name, kind.searched_to)} Larger ones were not searched."
    if kind.never_covers:
        return f"No {name} of those searched is enough, however many satellites it has."
    return _none_up_to(name, kind.searched_to)


def _none_up_to(name: str, num_sats: int) -> str:
    return f"No {name} of those searched with up to {num_sats} satellites is enough."


def about_the_choice(height: HeightResult) -> str:
    """Return what may be said of every line of the table of satellites against orbital planes."""
    if height.every_line_is_fewest:
        fewest = f"the fewest satellites, of those searched, for its number of {TERMS.orbital_plane}s"
        return f"Each line is {TERMS.proven} to be {fewest}."
    return f"Each line is {TERMS.proven} to be enough, but not every one to be the fewest satellites."


def fewer_planes(height: HeightResult) -> list[str]:
    """Return what is known of fewer orbital planes than those of the last design, a sentence each. Only for
    a finished height."""
    said, fewer = [], height.fewer_planes
    if fewer.never_cover:
        each = "it holds" if fewer.never_cover == (1,) else "each holds"
        none = f"With {listed_planes(fewer.never_cover)}, none of those searched is enough"
        said.append(f"{none}, however many satellites {each}.")
    if fewer.undecided:
        said.append(f"With {listed_planes(fewer.undecided)}, it is too close to call.")
    if fewer.not_enough:
        said.append(
            f"With {listed_planes(fewer.not_enough)}, none of those searched with up to "
            f"{height.complete_up_to} satellites is enough. Larger ones were not all searched."
        )
    return said


def whether_fewer(search: SmallestSearchResult) -> str:
    """Return why a search that is over cannot say that fewer satellites are not enough. Empty if it can, or
    if it was stopped before it came to all smaller ones, which `what_is_open` says."""
    if search.answer_is not in (FEWER_UNDECIDED, SMALLEST_SO_FAR):
        return ""
    fewest = search.smallest.num_sats
    enough = f"{satellites_in_words(fewest)} {'is' if fewest == 1 else 'are'} enough."
    if search.answer_is == SMALLEST_SO_FAR:
        not_all = f"Not every smaller {TERMS.constellation} was searched, so fewer may be enough too."
        return f"{enough} {not_all}" if search.is_finished else ""
    num_smaller = len(search.undecided_with_fewer_satellites)
    which = f"{num_smaller} smaller {TERMS.constellation}{'' if num_smaller == 1 else 's'}"
    return (
        f"{enough} Whether fewer are could not be decided for {which}, too close to call. All others of "
        "those searched with fewer satellites are not enough."
    )


def listed_planes(numbers: Sequence[int]) -> str:
    """Return the numbers of planes in a sorted list, and no other: "1 to 6, 8 or 10 orbital planes". Three or
    more in a row are written as a range."""
    parts, first = [], 0
    while first < len(numbers):
        last = first
        while last + 1 < len(numbers) and numbers[last + 1] == numbers[last] + 1:
            last += 1
        run = numbers[first : last + 1]
        parts += [f"{run[0]} to {run[-1]}"] if len(run) > 2 else map(str, run)
        first = last + 1
    return f"{joined(parts, 'or')} {TERMS.orbital_plane}{'' if list(numbers) == [1] else 's'}"


def planes(num_planes: int) -> str:
    """Return for example "9 orbital planes"."""
    return f"{num_planes} {TERMS.orbital_plane}{'' if num_planes == 1 else 's'}"


def what_is_open(height: HeightResult, is_over: bool) -> list[str]:
    """Return what is not settled at an orbit height, a sentence for each kind of constellation whose search
    is not finished: while it runs, or with `is_over` because it was stopped."""
    said = []
    for kind in height.kinds:
        if kind.is_finished:
            continue
        which, size = f"{ARRANGEMENTS[kind.kind]}s", f"with up to {kind.searched_to} satellites"
        if kind.designs:
            which += f" in fewer than {planes(kind.designs[-1].num_planes)}"
        if not kind.has_begun:
            said.append(f"{which}: {'not searched' if is_over else 'not begun yet'}.")
        elif kind.undecided_in_fewer_planes:
            said.append(f"{which}: {size}, none was found that is enough, but some are too close to call.")
        else:
            so_far = " so far" if kind.designs and not is_over else ""
            said.append(f"{which}: none of those searched {size} is enough{so_far}.")
    return said


def only_these(config: ZoneSearchConfig) -> str:
    """Return a sentence with the limits of a search, for the beginning of a list of what it has settled.
    Empty if it has none."""
    return only_these_in_degrees(config, degrees="°")


def fewer_are_not_enough(config: SmallestSearchConfig) -> str:
    """Return the sentence "Fewer are not enough", or the same of those searched only, with every limit, if
    the search had one. Only where it is proven (`THE_SMALLEST`)."""
    if not has_limits(config):
        return "Fewer are not enough"
    return f"No {one_searched(config, 'fewer satellites', degrees='°')} is enough"


def smallest_for(search: SmallestSearchResult) -> str:
    """Return the answer as a sentence that leads to the other question."""
    number, elevation = satellites_in_words(search.smallest.num_sats), _asked(search.config)
    found = f"You have found {number} for {elevation}."
    if search.answer_is == THE_SMALLEST:
        found = f"The smallest {one_searched(search.config, degrees='°')} has {number} for {elevation}."
    return f"{found} With clearly more, they can stand higher in the sky."


def _asked(config: ZoneSearchConfig) -> str:
    return f"{full_angle(config.min_elevation_deg)}°"


def far_fewer_planes(height: HeightResult) -> str:
    """Return that a few more satellites save most of the orbital planes, where they do; empty if not."""
    smallest, other = height.smallest, height.with_far_fewer_planes
    if other is None:
        return ""
    return (
        f"With {satellites_in_words(other.num_sats - smallest.num_sats)} more, {other.num_sats} in all, "
        f"{planes(other.num_planes)} are enough instead of {smallest.num_planes}."
    )


def sizes_tried(height: HeightResult) -> str:
    """Return up to which size nothing is enough, at an orbit height where nothing was found."""
    at_height = f"From {height.orbit_height_km:g} km"
    if height.never_covers:
        return f"{at_height}, more satellites do not help."
    return f"{at_height}, up to {height.complete_up_to} satellites were tried."


def num_undecided(height: HeightResult) -> int:
    """Return how many layouts with fewer satellites than the smallest design are too close to call."""
    return len(height.undecided_with_fewer_satellites)


def at_height(height: HeightResult, search: SmallestSearchResult) -> str:
    """Return " from 1200 km", or nothing if the search has a single orbit height."""
    is_only_one = len(set(search.config.orbit_height_values_km())) == 1
    return "" if is_only_one else f" from {height.orbit_height_km:g} km"


def heights_open(search: SmallestSearchResult) -> str:
    """Return how many orbit heights a search that was stopped had finished."""
    num_all = len(set(search.config.orbit_height_values_km()))
    return f"{search.num_heights_finished} of {num_all} {TERMS.orbit_height}s were searched to their end."


def every_one(config: SmallestSearchConfig, fewer_than: int | None = None) -> str:
    """Return the subject of a sentence about all that were searched, or all with fewer satellites: for
    example "constellation of those searched, with fewer than 45 satellites and at most 6 orbital planes,"."""
    return one_searched(config, f"fewer than {fewer_than} satellites" if fewer_than else "", degrees="°")


def searched(search: SmallestSearchResult) -> list[str]:
    """Return what a search went through, a sentence for each kind, with the size up to which no constellation
    was left out: the one that `fewer_planes` names."""
    if not search.is_finished:
        return family(search.config, "as many satellites as the time allowed")
    if all(math.isinf(height.complete_up_to) for height in search.heights):
        return family(search.config)
    if len(search.heights) == 1:
        return family(search.config, _up_to(search.heights[0]))
    at_each = [f"{height.orbit_height_km:g} km: {_up_to(height)}" for height in search.heights]
    return [*family(search.config, "as many satellites as follows"), f"From {'; from '.join(at_each)}."]


def _up_to(height: HeightResult) -> str:
    if math.isinf(height.complete_up_to):
        return "any number of satellites"
    return f"up to {height.complete_up_to} satellites in all"


def family(config: ZoneSearchConfig, sizes: str = "any number of satellites in each") -> list[str]:
    """Return the constellations among which a search finds the best, a sentence for each kind. `sizes` is how
    many satellites they have."""
    most = config.max_num_planes
    number = f"any number of {TERMS.orbital_plane}s" if most is None else f"up to {planes(most)}"
    families = {
        "delta": f"Every {TERMS.walker_delta} with {number}, {sizes}, every "
        f"{TERMS.phasing} and every {TERMS.inclination} {_inclinations(config)}.",
        "star": f"Every polar {TERMS.walker_star} with {number}, {sizes} and any "
        f"distance between the {TERMS.plane}s.",
    }
    return [families[kind] for kind in config.kinds]


def _inclinations(config: ZoneSearchConfig) -> str:
    first, last = map(full_angle, config.inclination_range_deg)
    return f"of {first}°" if first == last else f"from {first}° to {last}°"
