"""What `walkersim synthesize numerical` prints: what is searched, the designs, and what is proven of them."""

import math
from collections.abc import Sequence

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.synthesis.evaluation import margin_text
from walkersim.synthesis.search_log import count_text, duration_text
from walkersim.synthesis.smallest.found_design import FoundDesign, UndecidedLayout
from walkersim.synthesis.smallest.result_files import (
    SMALLEST_SO_FAR,
    THE_SMALLEST,
    HeightResult,
    KindResult,
    SmallestSearchResult,
)
from walkersim.synthesis.smallest.search import LARGEST_SIZE_IN_TRADE

NAMES = {"delta": "Walker Delta", "star": "Walker Star"}
ABOUT_THE_MARGIN = """\
The margin is the angle by which every footprint could shrink. Real orbits rise and fall by some km,
which uses up to about 0.1 degrees of it. A larger margin was looked for, not ruled out."""
LAYOUTS_NAMED = 5
"""Of a longer list of undecided layouts, only the number of the others is printed."""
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
        text = f"{height_km:g} km: no {name} covers ({_end_of_vain_search(result)})."
    if come_next:
        others = " and ".join(f"{NAMES[kind]}s" for kind in come_next)
        text += f" {others} come next" + (", and may need fewer." if result.designs else ".")
    return text


def _whether_fewer_are(result: KindResult) -> str:
    smallest = result.designs[0]
    undecided = [layout for layout in result.undecided_layouts if layout.num_sats < smallest.num_sats]
    if not undecided:
        return "; no smaller one of those searched covers."
    return f". Whether fewer are could not be decided: {_listed_layouts(result.kind, undecided)}."


def _listed_layouts(kind: str, layouts: Sequence[UndecidedLayout]) -> str:
    """Return for example "57 satellites in 3 planes (Walker Delta)", without naming each phasing."""
    numbers = list(dict.fromkeys((layout.num_sats, layout.num_planes) for layout in layouts))
    said = [f"{num_sats} satellites in {count_text(planes, 'plane')}" for num_sats, planes in numbers]
    more = [f"{len(said) - LAYOUTS_NAMED} more"] if len(said) > LAYOUTS_NAMED else []
    return f"{_joined([*said[:LAYOUTS_NAMED], *more], 'and')} ({NAMES[kind]})"


def _joined(parts: Sequence[str], last_word: str) -> str:
    return f" {last_word} ".join(filter(None, [", ".join(parts[:-1]), parts[-1]]))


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
        return "\n".join(_too_close_to_call(height))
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
        is_fewest = not any(layout.num_planes < height.designs[-1].num_planes for layout in undecided)
        lines[-1] += f"   fewest planes{'' if is_fewest else ' found'}"
    lines += ["", _claim_of_the_choice(height), *_too_close_to_call(height), *_what_was_not_found(height)]
    return "\n".join(lines)


def _claim_of_the_choice(height: HeightResult) -> str:
    """Return what every line of the table is, and up to which size no line is missing."""
    if height.answer_is == SMALLEST_SO_FAR:
        return "Every line covers, but none is proven to be the fewest: one kind was not searched as far."
    limit = "at any number of" if math.isinf(height.complete_up_to) else f"up to {height.complete_up_to}"
    doubt = " Both hold but for these exceptions:" if height.undecided else ""
    return (
        "Each line is the fewest satellites, of all constellations searched, for its number of planes or "
        f"fewer.\nThe choice is complete {limit} satellites.{doubt}"
    )


def _too_close_to_call(height: HeightResult) -> list[str]:
    """Return the undecided layouts that would change the choice if they cover, a line for each kind."""
    lines = []
    for kind in height.kinds:
        layouts = [layout for one, layout in height.undecided if one == kind.kind]
        if layouts:
            lines.append(f"Too close to call: {_listed_layouts(kind.kind, layouts)}.")
        given_up = sorted({one.num_planes for one in layouts} & set(kind.undecided_planes))
        if given_up:
            lines.append(f"Larger {NAMES[kind.kind]}s in {_listed(given_up)} were then not searched.")
    return lines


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
    """Return what is known of still fewer planes, and of each kind for itself."""
    lines = []
    fewer = range(1, height.designs[-1].num_planes)
    undecided = {layout.num_planes for _, layout in height.undecided}
    never = [planes for planes in fewer if all(kind.never_covers_with(planes) for kind in height.kinds)]
    not_enough = [planes for planes in fewer if planes not in never and planes not in undecided]
    if never:
        hold = "it holds" if never == [1] else "they hold"
        lines.append(f"With {_listed(never)} nothing covers, however many satellites {hold}.")
    if not_enough:
        lines.append(
            f"With {_listed(not_enough)} nothing up to {height.complete_up_to} satellites covers. More were "
            "not tried."
        )
    if len(height.kinds) > 1:
        lines += [f"{NAMES[kind.kind]} alone: {_smallest_of_kind(kind)}." for kind in height.kinds]
    return lines


def _smallest_of_kind(kind: KindResult) -> str:
    if not kind.designs:
        doubt = ", as far as could be decided" if kind.undecided_layouts else ""
        return f"none covers ({_end_of_vain_search(kind)}{doubt})"
    smallest = kind.designs[0]
    doubt = "" if kind.is_proven_fewest(smallest) else ", or fewer: a smaller layout is undecided"
    return f"{smallest.num_sats} satellites{doubt}"


def _listed(planes: Sequence[int]) -> str:
    numbers = [str(number) for number in planes]
    return f"{_joined(numbers, 'or')} {'plane' if numbers == ['1'] else 'planes'}"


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
    found = [height for height in heights if height.designs]
    is_all_proven = not any(height.undecided or height.answer_is == SMALLEST_SO_FAR for height in heights)
    lines += [
        "",
        "Each number is the fewest satellites, of all constellations searched, for its number of planes or "
        f"fewer{'' if is_all_proven else ', but for the exceptions below'}.",
    ]
    if all(height.complete_up_to >= LARGEST_SIZE_IN_TRADE * height.smallest.num_sats for height in found):
        lines.append("Still fewer planes do not cover, with up to twice the fewest satellites.")
    for height in heights:
        lines += [f"At {height.orbit_height_km:g} km: {line}" for line in _too_close_to_call(height)]
    return "\n".join(lines)


def meaning(search: SmallestSearchResult) -> str:
    """Return what is proven, and what may lie outside of what was searched."""
    config, found = search.config, [height for height in search.heights if height.designs]
    if not found:
        if any(kind.undecided_layouts for height in search.heights for kind in height.kinds):
            return "Nothing was found that covers the region, but not everything could be decided."
        return "Nothing that was searched covers the region."
    in_doubt = [line for height in found for line in _why_smaller_ones_may_cover(height)]
    smaller = "Every smaller design of those searched has a gap."
    if in_doubt:
        smaller = "\n".join([*in_doubt, "All other smaller designs of those searched have a gap."])
    sentences = [
        "Every design covers with exactly the angles printed: every place in the region always has "
        f"{_satellites_needed(config)}.\nThis is proven for circular two-body orbits.\n{smaller}",
        ABOUT_THE_MARGIN,
    ]
    if any(is_at_plane_limit(config, height.smallest) for height in found):
        sentences.append(
            f"The smallest design uses all {config.max_num_planes} planes that you allowed. With more, fewer "
            "satellites may be enough."
        )
    elif config.max_num_planes is not None:
        limit = count_text(config.max_num_planes, "plane")
        sentences.append(f"With more than the {limit} that you allowed, fewer satellites may be enough.")
    return "\n".join(sentences)


def _why_smaller_ones_may_cover(height: HeightResult) -> list[str]:
    """Return a line for each reason why the smallest design at an orbit height may not be the smallest."""
    smallest, at_height = height.smallest, f"At {height.orbit_height_km:g} km"
    lines = [
        f"{at_height}, {NAMES[kind.kind]}s were searched only up to {kind.complete_up_to} satellites, so "
        f"fewer than {smallest.num_sats} may be enough."
        for kind in height.kinds
        if kind.complete_up_to is not None and kind.complete_up_to < smallest.num_sats - 1
    ]
    num_undecided = sum(layout.num_sats < smallest.num_sats for _, layout in height.undecided)
    if num_undecided:
        lines.append(
            f"{at_height}, {smallest.num_sats} satellites are enough. Whether fewer are could not be decided "
            f"for {count_text(num_undecided, 'layout')}."
        )
    return lines


def is_at_plane_limit(config: SmallestSearchConfig, smallest: FoundDesign | None) -> bool:
    """Return whether the smallest design has as many planes as a person allowed."""
    return smallest is not None and smallest.num_planes == config.max_num_planes
