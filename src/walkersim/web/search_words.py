"""What a search has found and what it has not settled, in words: for its result, and while it runs.

The numbers are those of the files that the search writes (`synthesis/smallest/result_files.py`). It settles
the sizes in their order, so the first constellation of each kind that is enough is the smallest of its kind,
and whatever comes later has more satellites and fewer orbital planes. The templates call all of this `found`.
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
from walkersim.synthesis.smallest.those_searched import has_limits, one_searched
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
    if not kind.is_finished and kind.searched_to == 0:
        return f"{name}s have not been searched."
    if not kind.is_finished:
        return f"{_none_up_to(name, kind.searched_to)} Larger ones were not searched."
    if kind.undecided_layouts:
        return f"No {name} was found that is enough, but some are too close to call."
    if kind.lower_bound is None or kind.searched_to == 0:
        return f"No {name} of those searched is enough, however many satellites it has."
    return _none_up_to(name, kind.searched_to)


def _none_up_to(name: str, num_sats: int) -> str:
    return f"No {name} of those searched with up to {num_sats} satellites is enough."


def about_the_choice(height: HeightResult) -> str:
    """Return what may be said of every line of the table of satellites against orbital planes."""
    if height.is_finished and not height.undecided and height.answer_is != SMALLEST_SO_FAR:
        fewest = f"the fewest satellites, of those searched, for its number of {TERMS.orbital_plane}s"
        return f"Each line is {TERMS.proven} to be {fewest}."
    return f"Each line is {TERMS.proven} to be enough, but not every one to be the fewest satellites."


def fewer_planes(height: HeightResult) -> list[str]:
    """Return what is known of fewer orbital planes than those of the last design, a sentence each. Only for
    a finished height."""
    said = []
    fewer = range(1, height.designs[-1].num_planes)
    undecided_planes = {layout.num_planes for _, layout in height.undecided}
    never = [one for one in fewer if all(kind.never_covers_with(one) for kind in height.kinds)]
    undecided = [one for one in fewer if one not in never and one in undecided_planes]
    if never:
        each = "it holds" if never == [1] else "each holds"
        said.append(
            f"With {_up_to(never)}, none of those searched is enough, however many satellites {each}."
        )
    if undecided:
        said.append(f"With {_up_to(undecided)}, it is too close to call.")
    rest = [one for one in fewer if one not in never and one not in undecided]
    if rest and height.complete_up_to >= height.smallest.num_sats:
        said.append(
            f"With {_up_to(rest)}, none of those searched with up to {height.complete_up_to} satellites is "
            "enough. More were not searched."
        )
    return said


def whether_fewer(search: SmallestSearchResult) -> str:
    """Return why a search that is over cannot say that fewer satellites are not enough. Empty if it can, or
    if it was stopped, which `what_is_open` says."""
    if search.answer_is not in (FEWER_UNDECIDED, SMALLEST_SO_FAR):
        return ""
    fewest = search.smallest.num_sats
    enough = f"{satellites_in_words(fewest)} {'is' if fewest == 1 else 'are'} enough."
    if search.answer_is == SMALLEST_SO_FAR:
        not_all = f"Not every smaller {TERMS.constellation} was searched, so fewer may be enough too."
        return f"{enough} {not_all}" if search.is_finished else ""
    undecided = [layout for height in search.heights for _, layout in height.undecided]
    num_smaller = sum(layout.num_sats < fewest for layout in undecided)
    which = f"{num_smaller} smaller {TERMS.constellation}{'' if num_smaller == 1 else 's'}"
    return (
        f"{enough} Whether fewer are could not be decided for {which}, too close to call. All others of "
        "those searched with fewer satellites are not enough."
    )


def _up_to(numbers: Sequence[int]) -> str:
    """Return for example "1 orbital plane", "1 or 2 orbital planes" or "4 to 6 orbital planes"."""
    if len(numbers) == 1:
        return planes(numbers[0])
    between = " or " if len(numbers) == 2 else " to "
    return f"{numbers[0]}{between}{planes(numbers[-1])}"


def planes(num_planes: int) -> str:
    """Return for example "9 orbital planes"."""
    return f"{num_planes} {TERMS.orbital_plane}{'' if num_planes == 1 else 's'}"


def what_is_open(height: HeightResult, is_over: bool) -> list[str]:
    """Return what is not settled at an orbit height, a sentence for each kind of constellation: while it is
    searched, or with `is_over` because the search was stopped."""
    said = []
    for kind in height.kinds:
        if kind.is_finished:
            continue
        name = ARRANGEMENTS[kind.kind]
        if kind.designs:
            last = kind.designs[-1]
            said.append(
                f"{name}s in fewer than {planes(last.num_planes)}: none of those searched with up to "
                f"{kind.searched_to} satellites is enough{'' if is_over else ' so far'}."
            )
        elif kind.searched_to == 0:
            said.append(f"{name}s: {'not searched' if is_over else 'not begun yet'}.")
        else:
            said.append(
                f"{name}s: none of those searched with up to {kind.searched_to} satellites is enough."
            )
    return said


def only_these(config: ZoneSearchConfig) -> str:
    """Return a sentence with the limits of a search, for the beginning of a list of what it has settled.
    Empty if it has none."""
    return only_these_in_degrees(config, degrees="°")


def fewer_are_not_enough(config: SmallestSearchConfig) -> str:
    """Return that sentence, with the limits of the search if it has any."""
    if not has_limits(config):
        return "Fewer are not enough"
    return f"No {one_searched(config, 'fewer satellites', degrees='°')} is enough"


def sizes_tried(height: HeightResult) -> str:
    """Return up to which size nothing is enough, at an orbit height where nothing was found."""
    at_height = f"From {height.orbit_height_km:g} km"
    if math.isinf(height.complete_up_to):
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


def family(config: ZoneSearchConfig) -> list[str]:
    """Return the constellations among which a search finds the best, a sentence for each kind."""
    most = config.max_num_planes
    number = f"any number of {TERMS.orbital_plane}s" if most is None else f"up to {planes(most)}"
    families = {
        "delta": f"Every {TERMS.walker_delta} with {number}, any number of satellites in each, every "
        f"{TERMS.phasing} and every {TERMS.inclination} {_inclinations(config)}.",
        "star": f"Every polar {TERMS.walker_star} with {number}, any number of satellites in each and any "
        f"distance between the {TERMS.plane}s.",
    }
    return [families[kind] for kind in config.kinds]


def _inclinations(config: ZoneSearchConfig) -> str:
    first, last = map(full_angle, config.inclination_range_deg)
    return f"of {first}°" if first == last else f"from {first}° to {last}°"
