"""What `walkersim synthesize numerical` prints: what is searched, the designs, and what is proven of them."""

from collections.abc import Sequence

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.synthesis.evaluation import margin_text
from walkersim.synthesis.search_log import count_text, duration_text
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.result_files import HeightResult, KindResult, SmallestSearchResult

NAMES = {"delta": "Walker Delta", "star": "Walker Star"}
ABOUT_THE_MARGIN = """\
The margin is the angle by which every footprint could shrink. Real orbits rise and fall by some km,
which uses up to about 0.1 degrees of it. A larger margin was looked for, not ruled out."""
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


def first_answer(height_km: float, result: KindResult) -> str:
    """Return the line that is printed as soon as the number of satellites is known."""
    name = NAMES[result.kind]
    if not result.designs:
        return f"{height_km:g} km: no {name} covers ({_end_of_vain_search(result)})."
    smallest = result.designs[0]
    return (
        f"{height_km:g} km: {smallest.num_sats} satellites are enough as a {name}, in "
        f"{count_text(smallest.num_planes, 'plane')}. Found in {duration_text(result.search_time_s)}."
    )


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
        return ""
    lines = [
        f"The choice at {height.orbit_height_km:g} km: fewer satellites or fewer planes.",
        "",
        *(f"  {heads}" for heads in HEADS),
    ]
    lines += [f"  {_columns(design)}" for design in height.designs]
    lines[4] += "   fewest satellites"
    if len(height.designs) > 1:
        lines[-1] += "   fewest planes"
    lines += ["", *_what_was_not_found(height)]
    return "\n".join(lines).rstrip()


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
    `_what_is_open` says it."""
    if not height.is_finished:
        return []
    lines = []
    fewer = range(1, height.designs[-1].num_planes)
    undecided = [planes for planes in fewer if any(planes in kind.undecided_planes for kind in height.kinds)]
    never = [
        planes for planes in fewer if all(planes in kind.planes_that_never_cover for kind in height.kinds)
    ]
    not_enough = [planes for planes in fewer if planes not in [*never, *undecided]]
    if never:
        hold = "it holds" if never == [1] else "they hold"
        lines.append(f"With {_listed(never)} nothing covers, however many satellites {hold}.")
    if not_enough:
        size = min(
            kind.searched_to
            for kind in height.kinds
            if not set(not_enough) <= set(kind.planes_that_never_cover)
        )
        lines.append(
            f"With {_listed(not_enough)} nothing up to {size} satellites covers. More were not tried."
        )
    if undecided:
        lines.append(f"With {_listed(undecided)} it could not be decided.")
    if len(height.kinds) > 1:
        for kind in height.kinds:
            smallest = f"{kind.designs[0].num_sats} satellites" if kind.designs else "nothing covers"
            lines.append(f"{NAMES[kind.kind]} alone: {smallest}.")
    return lines


def _listed(planes: Sequence[int]) -> str:
    numbers = [str(number) for number in planes]
    text = " or ".join(filter(None, [", ".join(numbers[:-1]), numbers[-1]]))
    return f"{text} {'plane' if planes == [1] else 'planes'}"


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
    if not all(height.is_finished for height in heights):
        return "\n".join(lines)
    is_undecided = any(kind.undecided_planes for height in heights for kind in height.kinds)
    doubt = ", or it could not be decided" if is_undecided else ""
    lines += ["", f"Still fewer planes do not cover, with up to twice the fewest satellites{doubt}."]
    return "\n".join(lines)


def meaning(search: SmallestSearchResult) -> str:
    """Return what is proven, and what may lie outside of what was searched."""
    config, found = search.config, [height for height in search.heights if height.designs]
    if not found:
        nothing = "Nothing that was searched covers the region."
        return "\n".join([nothing, *_what_is_open(search)])
    num_undecided = sum(kind.num_undecided for height in search.heights for kind in height.kinds)
    smaller = "Every smaller design of those searched has a gap."
    if not search.is_finished:
        smaller = "\n".join(_what_is_open(search))
    elif num_undecided:
        smaller = (
            f"Smaller designs may exist: {count_text(num_undecided, 'layout')} could not be decided. "
            "All other smaller ones have a gap."
        )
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


def _what_is_open(search: SmallestSearchResult) -> list[str]:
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


def is_at_plane_limit(config: SmallestSearchConfig, smallest: FoundDesign | None) -> bool:
    """Return whether the smallest design has as many planes as a person allowed."""
    return smallest is not None and smallest.num_planes == config.max_num_planes
