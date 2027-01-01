"""What `walkersim synthesize numerical` prints below its table: what is proven, what it holds for, and what
may lie outside of what was searched."""

from walkersim.config.smallest_search import SmallestSearchConfig, ZoneSearchConfig
from walkersim.synthesis.evaluation import margin_text
from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.lower_orbits import (
    NOT_A_LIMIT,
    LOWER_BY_m,
    margin_lost_deg,
    rounded_loss,
)
from walkersim.synthesis.smallest.open_questions import what_is_open, why_smaller_ones_may_cover
from walkersim.synthesis.smallest.report import NO_ROOM, satellites_needed
from walkersim.synthesis.smallest.search_result import (
    FEWER_UNDECIDED,
    NONE_FOUND_SOME_UNDECIDED,
    NONE_SO_FAR,
    THE_SMALLEST,
    HeightResult,
    SmallestSearchResult,
)
from walkersim.synthesis.smallest.those_searched import joined, one_searched


def meaning(search: SmallestSearchResult) -> str:
    """Return what is proven, and what may lie outside of what was searched."""
    config, found = search.config, [height for height in search.heights if height.designs]
    if not found:
        if search.answer_is == NONE_SO_FAR:
            return "\n".join(["No constellation was found that covers the region.", *what_is_open(search)])
        if search.answer_is == NONE_FOUND_SOME_UNDECIDED:
            return "Nothing was found that covers the region, but not everything could be decided."
        return "\n".join(
            [f"No {one_searched(config)} covers the region.", *map(_sizes_tried, search.heights)]
        )
    sentences = [
        "Every design covers with exactly the angles printed: every place in the region always has "
        f"{satellites_needed(config)}.\nThis is proven for circular two-body orbits of equal height, with "
        "every satellite working.",
        _about_the_margin(search),
        *what_is_open(search),
        *_whether_fewer_cover(search),
    ]
    at_limit = [height for height in found if is_at_plane_limit(config, height.smallest)]
    if at_limit:
        more = "more, or with inclinations that you left out" if config.has_inclination_limit else "more"
        which = "The"
        if len(search.heights) > 1:
            which = f"At {joined([f'{height.orbit_height_km:g}' for height in at_limit], 'and')} km, the"
        sentences.append(
            f"{which} smallest design uses all {config.max_num_planes} planes that you allowed. With {more}, "
            "fewer satellites may be enough."
        )
    elif config.max_num_planes is not None or config.has_inclination_limit:
        sentences.append(f"{beyond_the_limits(config)}, fewer satellites may be enough.")
    return "\n".join(sentences)


def _whether_fewer_cover(search: SmallestSearchResult) -> list[str]:
    """Return what is proven of fewer satellites than the smallest design of all orbit heights has."""
    fewer = f"of those searched with fewer than {count_text(search.smallest.num_sats, 'satellite')}"
    if len(search.heights) > 1:
        fewer += ", at any of the orbit heights,"
    in_doubt = why_smaller_ones_may_cover(search)
    if search.answer_is == THE_SMALLEST:
        return [f"Every design {fewer} has a gap."]
    if search.answer_is == FEWER_UNDECIDED:
        return [*in_doubt, f"Every other design {fewer} has a gap."]
    return in_doubt


def _sizes_tried(height: HeightResult) -> str:
    """Return up to which size that holds, at an orbit height where nothing covers."""
    at_height = f"At {height.orbit_height_km:g} km"
    if height.never_covers:
        return f"{at_height} that holds for any number of satellites."
    return f"{at_height} that holds for up to {height.complete_up_to} satellites. More were not tried."


def _about_the_margin(search: SmallestSearchResult) -> str:
    """Return what real orbits cost of the margin, and what to do if the smallest design or another one has
    too little."""
    config, smallest = search.config, search.smallest
    lost_deg = margin_lost_deg(smallest.orbit_height_km * 1e3, config.min_elevation_deg)
    said = (
        "The margin is the angle by which every footprint could shrink. Real orbits rise and fall by some "
        f"km.\nIf all satellites flew {LOWER_BY_m / 1e3:g} km lower, that would use up about "
        f"{rounded_loss(lost_deg, 2):.2f} degrees of it at {smallest.orbit_height_km:g} km.\n"
        f"{NOT_A_LIMIT} A larger margin was looked for, not ruled out."
    )
    if not search.without_room:
        return said
    too_little = f"Those marked with {NO_ROOM} would then leave gaps."
    if not search.has_room:
        too_little = (
            f"The smallest design has a margin of only {margin_text(smallest.margin_deg)} degrees, so it "
            "would then leave gaps."
        )
    return (
        f"{said}\n{too_little}\nAsk for a minimum elevation of {search.elevation_with_room_deg:g} "
        f"degrees instead: that answer would still keep {config.min_elevation_deg:g}."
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
