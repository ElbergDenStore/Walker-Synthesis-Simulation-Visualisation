"""What `walkersim synthesize numerical` prints: what is searched, the designs, and what is proven of them."""

import math
from collections.abc import Sequence

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config.smallest_search import SmallestSearchConfig, ZoneSearchConfig
from walkersim.synthesis.evaluation import margin_text
from walkersim.synthesis.search_log import count_text, duration_text
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.lower_orbits import LOWER_BY_m, margin_lost_deg
from walkersim.synthesis.smallest.open_questions import (
    NAMES,
    listed_layouts,
    listed_planes,
    too_close_to_call,
    what_is_open,
    why_smaller_ones_may_cover,
)
from walkersim.synthesis.smallest.search import LARGEST_SIZE_IN_TRADE
from walkersim.synthesis.smallest.search_result import (
    SMALLEST_SO_FAR,
    THE_SMALLEST,
    HeightResult,
    KindResult,
    SmallestSearchResult,
)
from walkersim.synthesis.smallest.those_searched import joined, one_searched

HEADS = (
    "Satellites  Planes x each  Kind   Phasing  Inclination  Planes apart     Margin",
    "                                             (degrees)     (degrees)  (degrees)",
)


def question(config: SmallestSearchConfig) -> str:
    """Return what is asked, and among which constellations the answer is the smallest."""
    south, north = (latitude_text(latitude_deg) for latitude_deg in config.latitude_range_deg)
    heights = count_text(len(set(config.orbit_height_values_km())), "orbit height")
    return (
        f"The fewest satellites that keep {_satellites_needed(config)} above every place from {south} to "
        f"{north} at all times,\nat an elevation of {config.min_elevation_deg:g} degrees or more, at "
        f"{heights}.\n"
        f"Searched:\n  {family_in_words(config)}."
    )


def _satellites_needed(config: SmallestSearchConfig) -> str:
    number = config.min_satellites_in_view
    return "a satellite" if number == 1 else f"at least {number} satellites"


def family_in_words(config: SmallestSearchConfig) -> str:
    """Return the constellations among which the search finds the smallest."""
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
    elif result.undecided_layouts:
        undecided = count_text(len(result.undecided_layouts), "layout")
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
    smallest = result.designs[0]
    undecided = [layout for layout in result.undecided_layouts if layout.num_sats < smallest.num_sats]
    if not undecided:
        return "; no smaller one of those searched covers."
    return f". Whether fewer are could not be decided: {listed_layouts(result.kind, undecided)}."


def _end_of_vain_search(result: KindResult) -> str:
    if result.lower_bound is None:
        return "no such orbit comes near enough to every latitude"
    if result.searched_to == 0:
        return "however many satellites each plane holds"
    return f"with up to {result.searched_to} satellites"


def tables(search: SmallestSearchResult) -> str:
    """Return the designs: of one orbit height in full, of several a line each."""
    if len(search.heights) == 1:
        return _trade_table(search.heights[0])
    return _table_of_heights(search.heights)


def _trade_table(height: HeightResult) -> str:
    """Return the designs that no other beats in both satellites and planes."""
    if not height.designs:
        return "\n".join(too_close_to_call(height))
    lines = [
        f"The choice at {height.orbit_height_km:g} km: fewer satellites or fewer planes.",
        "",
        *(f"  {heads}" for heads in HEADS),
    ]
    lines += [f"  {_columns(design)}" for design in height.designs]
    undecided = [layout for _, layout in height.undecided]
    is_fewest = height.answer_is == THE_SMALLEST
    lines[4] += f"   fewest satellites{'' if is_fewest else ' found'}"
    if len(height.designs) > 1:
        is_fewest = height.is_finished and not any(
            layout.num_planes < height.designs[-1].num_planes for layout in undecided
        )
        lines[-1] += f"   fewest planes{'' if is_fewest else ' found'}"
    lines += ["", _claim_of_the_choice(height), *too_close_to_call(height), *_what_was_not_found(height)]
    return "\n".join(lines).rstrip()


def _claim_of_the_choice(height: HeightResult) -> str:
    """Return what every line of the table is, and up to which size no line is missing."""
    if not height.is_finished:
        return "Every line covers. Whether it is the fewest for its number of planes is open."
    if height.answer_is == SMALLEST_SO_FAR:
        return "Every line covers, but none is proven to be the fewest: one kind was not searched as far."
    limit = "at any number of" if math.isinf(height.complete_up_to) else f"up to {height.complete_up_to}"
    doubt = " Both hold but for these exceptions:" if height.undecided else ""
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
    """Return what is known of still fewer planes, and of each kind for itself. Of a search that was stopped,
    `what_is_open` says it."""
    if not height.is_finished:
        return []
    lines = []
    fewer = range(1, height.designs[-1].num_planes)
    undecided = {layout.num_planes for _, layout in height.undecided}
    never = [planes for planes in fewer if all(kind.never_covers_with(planes) for kind in height.kinds)]
    not_enough = [planes for planes in fewer if planes not in never and planes not in undecided]
    if never:
        hold = "it holds" if never == [1] else "they hold"
        lines.append(
            f"With {listed_planes(never)} none of those searched covers, however many satellites {hold}."
        )
    if not_enough:
        lines.append(
            f"With {listed_planes(not_enough)} none of those searched with up to {height.complete_up_to} "
            "satellites covers. More were not tried."
        )
    if len(height.kinds) > 1:
        lines += [f"{NAMES[kind.kind]} alone: {_smallest_of_kind(kind)}." for kind in height.kinds]
    return lines


def _smallest_of_kind(kind: KindResult) -> str:
    if not kind.designs:
        doubt = ", as far as could be decided" if kind.undecided_layouts else ""
        return f"none of those searched covers ({_end_of_vain_search(kind)}{doubt})"
    smallest = kind.designs[0]
    doubt = "" if kind.is_proven_fewest(smallest) else ", or fewer: a smaller layout is undecided"
    return f"{smallest.num_sats} satellites{doubt}"


def _table_of_heights(heights: Sequence[HeightResult]) -> str:
    """Return a line per orbit height: the smallest design, and the numbers of the others."""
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
        others = ", ".join(f"{design.num_sats} in {design.num_planes}" for design in height.designs[1:])
        lines.append(f"  {height.orbit_height_km:>7g}  {_columns(height.designs[0])}  {others}".rstrip())
    exceptions = [
        f"At {height.orbit_height_km:g} km: {line}"
        for height in heights
        for line in too_close_to_call(height)
    ]
    if not all(height.is_finished for height in heights):
        return "\n".join([*lines, "", *exceptions]).rstrip()
    found = [height for height in heights if height.designs]
    is_all_proven = not exceptions and all(height.answer_is != SMALLEST_SO_FAR for height in found)
    lines += [
        "",
        "Each number is the fewest satellites, of all constellations searched, for its number of planes or "
        f"fewer{'' if is_all_proven else ', but for the exceptions below'}.",
    ]
    if all(height.complete_up_to >= LARGEST_SIZE_IN_TRADE * height.smallest.num_sats for height in found):
        lines.append(
            "With still fewer planes, none of those searched with up to twice the fewest satellites covers."
        )
    return "\n".join([*lines, *exceptions])


def meaning(search: SmallestSearchResult) -> str:
    """Return what is proven, and what may lie outside of what was searched."""
    config, found = search.config, [height for height in search.heights if height.designs]
    if not found:
        nothing = f"No {one_searched(config)} covers the region."
        if any(kind.undecided_layouts for height in search.heights for kind in height.kinds):
            nothing = "Nothing was found that covers the region, but not everything could be decided."
        else:
            nothing = "\n".join([nothing, *map(_sizes_tried, search.heights)])
        return "\n".join([nothing, *what_is_open(search)])
    in_doubt = [line for height in found for line in why_smaller_ones_may_cover(height)]
    if in_doubt:
        in_doubt.append("All other smaller designs of those searched have a gap.")
    elif all(height.answer_is == THE_SMALLEST for height in found):
        in_doubt.append("Every smaller design of those searched has a gap.")
    smaller = "\n".join([*what_is_open(search), *in_doubt])
    sentences = [
        "Every design covers with exactly the angles printed: every place in the region always has "
        f"{_satellites_needed(config)}.\nThis is proven for circular two-body orbits.\n{smaller}",
        _about_the_margin(config, search.smallest),
    ]
    if any(is_at_plane_limit(config, height.smallest) for height in found):
        more = "more, or with inclinations that you left out" if config.has_inclination_limit else "more"
        sentences.append(
            f"The smallest design uses all {config.max_num_planes} planes that you allowed. With {more}, "
            "fewer satellites may be enough."
        )
    elif config.max_num_planes is not None or config.has_inclination_limit:
        sentences.append(f"{beyond_the_limits(config)}, fewer satellites may be enough.")
    return "\n".join(sentences)


def _sizes_tried(height: HeightResult) -> str:
    """Return up to which size that holds, at an orbit height where nothing covers."""
    at_height = f"At {height.orbit_height_km:g} km"
    if math.isinf(height.complete_up_to):
        return f"{at_height} that holds for any number of satellites."
    return f"{at_height} that holds for up to {height.complete_up_to} satellites. More were not tried."


def _about_the_margin(config: SmallestSearchConfig, smallest: FoundDesign) -> str:
    height_km = smallest.orbit_height_km
    lost_deg = margin_lost_deg(height_km * 1e3, config.min_elevation_deg)
    return (
        "The margin is the angle by which every footprint could shrink. Real orbits rise and fall by some "
        f"km.\nIf all satellites flew {LOWER_BY_m / 1e3:g} km lower, that would use up about {lost_deg:.2f} "
        f"degrees of it at {height_km:g} km.\nA larger margin was looked for, not ruled out."
    )


def beyond_the_limits(config: ZoneSearchConfig) -> str:
    """Return the beginning of a sentence about what was left out: "With more than the 3 planes that you
    allowed". Only for a search with such a limit."""
    left_out = []
    if config.max_num_planes is not None:
        left_out.append(f"more than the {count_text(config.max_num_planes, 'plane')} that you allowed")
    if config.has_inclination_limit:
        left_out.append("inclinations that you left out")
    return f"With {joined(left_out, 'or')}"


def is_at_plane_limit(config: SmallestSearchConfig, smallest: FoundDesign | None) -> bool:
    """Return whether the smallest design has as many planes as a person allowed."""
    return smallest is not None and smallest.num_planes == config.max_num_planes
