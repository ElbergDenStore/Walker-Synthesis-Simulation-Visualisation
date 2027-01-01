"""What `walkersim synthesize numerical` prints: what is searched, and the designs with what is proven of each
line. `meaning.py` has the sentences below the table."""

import math
from collections.abc import Sequence

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config.smallest_search import SmallestSearchConfig, ZoneSearchConfig
from walkersim.synthesis.evaluation import margin_text
from walkersim.synthesis.search_log import count_text, duration_text
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.lower_orbits import LOWER_BY_m
from walkersim.synthesis.smallest.open_questions import (
    listed_layouts,
    listed_planes,
    too_close_to_call,
)
from walkersim.synthesis.smallest.search_result import (
    NONE_FOUND,
    NONE_FOUND_SOME_UNDECIDED,
    SMALLEST_SO_FAR,
    THE_SMALLEST,
    HeightResult,
    KindResult,
    SmallestSearchResult,
)
from walkersim.synthesis.smallest.those_searched import NAMES

HEADS = (
    "Satellites  Planes x each  Kind   Phasing  Inclination  Planes apart     Margin",
    "                                             (degrees)     (degrees)  (degrees)",
)


NO_ROOM = "*"
"""What marks the margin of a design that has no room for real orbits."""


def question(config: SmallestSearchConfig) -> str:
    """Return what is asked, and among which constellations the answer is the smallest."""
    south, north = (latitude_text(latitude_deg) for latitude_deg in config.latitude_range_deg)
    heights = count_text(len(set(config.orbit_height_values_km())), "orbit height")
    return (
        f"The fewest satellites that keep {satellites_needed(config)} above every place from {south} to "
        f"{north} at all times,\nat an elevation of {config.min_elevation_deg:g} degrees or more, at "
        f"{heights}.\n"
        f"Searched:\n  {family_in_words(config)}."
    )


def satellites_needed(config: SmallestSearchConfig) -> str:
    """Return how many satellites every place always has: "a satellite"."""
    number = config.min_satellites_in_view
    return "a satellite" if number == 1 else f"at least {number} satellites"


def family_in_words(config: ZoneSearchConfig) -> str:
    """Return the constellations among which a search finds the best, for the command."""
    planes = "any number of planes"
    if config.max_num_planes is not None:
        planes = f"up to {count_text(config.max_num_planes, 'plane')}, as you asked"
    lowest, highest = (full_angle(angle_deg) for angle_deg in config.inclination_range_deg)
    inclinations = f"every inclination from {lowest} to {highest} degrees" + (
        ", as you asked" if config.has_inclination_limit else ""
    )
    families = {
        "delta": f"every Walker Delta with {planes}, every phasing and {inclinations}",
        "star": f"every polar Walker Star with {planes}, neighbouring planes shifted by\n"
        "  half a satellite spacing, and every distance between planes",
    }
    return ";\n  ".join(families[kind] for kind in config.kinds)


def first_answer(height_km: float, result: KindResult, come_next: Sequence[str] = ()) -> str:
    """Return the line that is printed as soon as the number of satellites of one kind is known.

    It is the final number of that kind, unless a smaller layout is undecided. The kinds that `come_next` may
    need fewer, and the line says so.
    """
    name = NAMES[result.kind]
    if result.designs:
        smallest = result.designs[0]
        text = (
            f"{height_km:g} km: {smallest.num_sats} satellites are enough as a {name}, in "
            f"{count_text(smallest.num_planes, 'plane')}{_whether_fewer_are(result)} "
            f"Found in {duration_text(result.search_time_s)}."
        )
    elif undecided_layouts := result.undecided_before_smallest:
        undecided = count_text(len(undecided_layouts), "layout")
        text = (
            f"{height_km:g} km: no {name} was found that covers ({_end_of_vain_search(result)}), but "
            f"{undecided} could not be decided."
        )
    else:
        text = f"{height_km:g} km: no {name} of those searched covers ({_end_of_vain_search(result)})."
    if come_next:
        others = " and ".join(f"{NAMES[kind]}s" for kind in come_next)
        text += f" {others} come next" + (", and may need fewer." if result.designs else ".")
    return text


def _whether_fewer_are(result: KindResult) -> str:
    undecided = result.undecided_below(result.designs[0].num_sats)
    if not undecided:
        return "; no smaller one of those searched covers."
    return f". Whether fewer are could not be decided: {listed_layouts(result.kind, undecided)}."


def _end_of_vain_search(result: KindResult) -> str:
    if result.lower_bound is None:
        return "no such orbit comes near enough to every latitude"
    if result.never_covers:
        return "however many satellites each plane holds"
    return f"with up to {result.searched_to} satellites"


def tables(search: SmallestSearchResult) -> str:
    """Return the designs: of one orbit height in full, of several a line each."""
    without_room = search.without_room
    if len(search.heights) == 1:
        return _trade_table(search.heights[0], without_room)
    return _table_of_heights(search.heights, without_room)


def _trade_table(height: HeightResult, without_room: Sequence[FoundDesign]) -> str:
    """Return the designs that no other beats in both satellites and planes. Those `without_room` for real
    orbits are marked."""
    if not height.designs:
        return "\n".join(too_close_to_call(height))
    designs = [f"  {_columns(design)}{_mark(design, without_room)}" for design in height.designs]
    designs[0] += f"  fewest satellites{'' if height.answer_is == THE_SMALLEST else ' found'}"
    if len(designs) > 1:
        designs[-1] += f"  fewest planes{'' if height.fewer_planes_never_cover else ' found'}"
    lines = [
        f"The choice at {height.orbit_height_km:g} km: fewer satellites or fewer planes.",
        "",
        *(f"  {heads}" for heads in HEADS),
        *(design.rstrip() for design in designs),
        *_about_the_mark(without_room),
        "",
        _claim_of_the_choice(height),
        *too_close_to_call(height),
        *_what_was_not_found(height),
    ]
    return "\n".join(lines).rstrip()


def _mark(design: FoundDesign, without_room: Sequence[FoundDesign]) -> str:
    return NO_ROOM if design in without_room else " "


def _about_the_mark(without_room: Sequence[FoundDesign]) -> list[str]:
    """Return what the mark says, where a design has it. `meaning.py` says more."""
    if not without_room:
        return []
    return [f"  {NO_ROOM} If all its satellites flew {LOWER_BY_m / 1e3:g} km lower, it would leave gaps."]


def _claim_of_the_choice(height: HeightResult) -> str:
    """Return what every line of the table is, and up to which size no line is missing."""
    if not height.is_finished:
        return "Every line covers. Whether it is the fewest for its number of planes is open."
    if height.answer_is == SMALLEST_SO_FAR:
        return "Every line covers, but none is proven to be the fewest: one kind was not searched as far."
    limit = "at any number of" if math.isinf(height.complete_up_to) else f"up to {height.complete_up_to}"
    doubt = "" if height.every_line_is_fewest else " Both hold but for these exceptions:"
    return (
        "Each line is the fewest satellites, of all constellations searched, for its number of planes or "
        f"fewer.\nThe choice is complete {limit} satellites.{doubt}"
    )


def _columns(design: FoundDesign) -> str:
    is_star = design.kind == "star"
    spacing = "-"
    if is_star and design.num_planes > 1:
        spacing = full_angle(design.plane_spacing_deg)
    return (
        f"{design.num_sats:>10}  {f'{design.num_planes} x {design.sats_per_plane}':>13}  "
        f"{design.kind.capitalize():5}  {'half' if is_star else f'{design.phasing:g}':>7}  "
        f"{full_angle(design.inclination_deg):>11}  {spacing:>12}  {margin_text(design.margin_deg):>9}"
    )


def _what_was_not_found(height: HeightResult) -> list[str]:
    """Return what is known of still fewer planes, and of each kind for itself. `too_close_to_call` names
    those that are undecided, and of a search that was stopped, `what_is_open` says it all."""
    if not height.is_finished:
        return []
    lines, fewer = [], height.fewer_planes
    if fewer.never_cover:
        hold = "it holds" if fewer.never_cover == (1,) else "they hold"
        lines.append(
            f"With {listed_planes(fewer.never_cover)} none of those searched covers, however many satellites "
            f"{hold}."
        )
    if fewer.not_enough:
        lines.append(
            f"With {listed_planes(fewer.not_enough)} none of those searched with up to "
            f"{height.complete_up_to} satellites covers. Larger ones were not all searched."
        )
    if len(height.kinds) > 1:
        lines += [f"{NAMES[kind.kind]} alone: {_smallest_of_kind(kind)}." for kind in height.kinds]
    return lines


def _smallest_of_kind(kind: KindResult) -> str:
    if not kind.designs:
        doubt = ", as far as could be decided" if kind.undecided_before_smallest else ""
        return f"none of those searched covers ({_end_of_vain_search(kind)}{doubt})"
    smallest = kind.designs[0]
    doubt = "" if kind.is_proven_fewest(smallest) else ", or fewer: a smaller layout is undecided"
    return f"{smallest.num_sats} satellites{doubt}"


def _table_of_heights(heights: Sequence[HeightResult], without_room: Sequence[FoundDesign]) -> str:
    """Return a line per orbit height: the smallest design, and the numbers of the others. Those
    `without_room` for real orbits are marked."""
    lines = [
        "Fewest satellites at each orbit height, and what fewer planes cost (satellites in planes):",
        "",
        f"   Height  {HEADS[0]}  Fewer planes",
        f"     (km)  {HEADS[1]}",
    ]
    for height in heights:
        if not height.designs:
            lines.append(f"  {height.orbit_height_km:>7g}  {'none':>10}")
            continue
        smallest, *others = height.designs
        fewer_planes = ", ".join(
            f"{design.num_sats} in {design.num_planes}{_mark(design, without_room).strip()}"
            for design in others
        )
        line = f"  {height.orbit_height_km:>7g}  {_columns(smallest)}{_mark(smallest, without_room)}"
        lines.append(f"{line} {fewer_planes}".rstrip())
    lines += _about_the_mark(without_room)
    exceptions = [
        f"At {height.orbit_height_km:g} km: {line}" for height in heights for line in _exceptions(height)
    ]
    found = [height for height in heights if height.designs]
    if not found or not all(height.is_finished for height in heights):
        return "\n".join([*lines, "", *exceptions]).rstrip()
    but_for = "" if all(height.every_line_is_fewest for height in found) else ", but for the exceptions below"
    lines += [
        "",
        "Each number is the fewest satellites, of all constellations searched, for its number of planes or "
        f"fewer{but_for}.",
    ]
    if all(height.is_whole_trade for height in found):
        lines.append(
            "With still fewer planes, none of those searched with up to twice the fewest satellites covers"
            f"{but_for}."
        )
    return "\n".join([*lines, *exceptions])


def _exceptions(height: HeightResult) -> list[str]:
    """Return why a line of the table may not be the fewest, and how far was searched where it says "none"."""
    undecided = too_close_to_call(height)
    if height.answer_is == NONE_FOUND_SOME_UNDECIDED:
        return ["none was found, but not everything could be decided.", *undecided]
    if height.never_covers:
        return ["none of those searched covers, however many satellites it has."]
    if height.answer_is == NONE_FOUND:
        return [f"none of those searched with up to {height.complete_up_to} satellites covers."]
    if height.is_finished and height.answer_is == SMALLEST_SO_FAR:
        return ["not proven to be the fewest: one kind was not searched as far.", *undecided]
    return undecided
