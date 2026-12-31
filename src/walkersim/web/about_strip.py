"""What the pages say below the map about the strip that a constellation serves.

Every strip is served twice, in the north and as far south of the equator (geometry/northern_image.py). So a
visitor learns what lies in the other one as well, and, with several places, how large their strip is, whether
two searches would be cheaper, and which far-off parts of a country are not in it.
"""

import math
from collections.abc import Sequence
from dataclasses import replace

from walkersim.config import SynthesisConfig
from walkersim.geometry.northern_image import northern_image_deg
from walkersim.web.places import COUNTRIES, Place, all_places
from walkersim.web.search_cost import expected_num_sats
from walkersim.web.strips import (
    MOST_NAMES,
    Strip,
    band_of,
    mirror_image,
    names_in_words,
    places_named,
    served_in_words,
    side_of,
    strip_to_search,
)
from walkersim.web.world_map import share_of_land

ANTARCTICA = (-90.0, -63.2)
"""The mainland, which is on the map but not a place to choose."""
MOST_FAR_PARTS = 2
"""Of the far-off parts of one place, so many are named and the rest counted."""
WIDE_GAP_DEG = 3.0
"""So wide a stretch of latitudes that nobody asked for is worth a sentence, about 330 km."""
CHEAPER_APART = 0.8
"""Two searches are recommended if they are expected to need less than this share of the satellites of one.
The expectation is about 20 % off (docs/server.md)."""
SERVED_AS_WELL = (
    "The same satellites serve the lighter strip too, which is as far on the other side of the equator: half "
    "a turn later, each of them is on the opposite side of the Earth."
)
BOTH_SERVED = (
    "The same satellites serve both strips, which are equally far from the equator: half a turn later, each "
    "of them is on the opposite side of the Earth."
)


def about_strip(names: Sequence[str], strip: Strip, search: SynthesisConfig | None = None) -> list[str]:
    """Return what the first page says about the strip that it shows, a few sentences in each text.

    `names` are the places that need it, if it is not the visitor's own. With the `search` that the answers
    make, it is also said whether two separate ones would need fewer satellites.
    """
    places = places_named(names)
    said = [f"{place.name}: {place.includes}" for place in places if place.includes]
    if len(places) > 1:
        said.append(_about_several(names, search))
    return [*said, *about_other_side(names, strip), *_about_far_parts(places)]


def about_other_side(names: Sequence[str], strip: Strip) -> list[str]:
    """Return why the same strip on the other side of the equator is served, and what lies in it. Nothing if
    the strip is its own mirror image."""
    if strip == mirror_image(strip):
        return []
    if side_of(names) == "both":
        nearest_deg, _ = northern_image_deg(strip)
        return [BOTH_SERVED] if nearest_deg > 0 else []
    if strip[0] < 0 < strip[1]:
        return [SERVED_AS_WELL]
    return [f"{SERVED_AS_WELL} {_what_lies_in(mirror_image(strip))}"]


def _what_lies_in(strip: Strip) -> str:
    """Return which countries of the list, and whether Antarctica, reach into a strip on one side of the
    equator, those first that fill most of its width, and how much of it is land."""
    where = "south" if strip[0] < 0 else "north"
    bands = {
        place.name: band_of(place)
        for place in all_places().values()
        if place.group == COUNTRIES or place.name in _all_far_parts()
    } | {"Antarctica": ANTARCTICA}
    widths_deg = {name: min(band[1], strip[1]) - max(band[0], strip[0]) for name, band in bands.items()}
    inside = sorted((name for name in widths_deg if widths_deg[name] > 0), key=lambda name: -widths_deg[name])
    if not inside:  # small islands may not be in the list
        return f"In the {where} there is almost nothing but sea in it."
    land_pct = 100 * share_of_land(strip)
    land = "Less than 1 %" if land_pct < 1 else f"About {land_pct:.0f} %"
    names = names_in_words(inside, MOST_NAMES)
    return f"In the {where} it takes in all or part of {names}. {land} of it is land."


def _all_far_parts() -> set[str]:
    """Return the names of the islands that are apart from their countries."""
    return {name for place in all_places().values() for name in place.far_parts}


def _about_several(names: Sequence[str], search: SynthesisConfig | None) -> str:
    """Return how large the strip of several places is, and what lies in it that nobody asked for."""
    strip = strip_to_search(names)
    south, north = (math.sin(math.radians(edge_deg)) for edge_deg in strip)
    num_sides = 2 if side_of(names) == "both" else 1
    share_pct = max(round(100 * num_sides * (north - south) / 2), 1)
    said = (
        f"They get one strip together, {served_in_words(names, strip)}. That is {share_pct} % of the Earth."
    )
    groups = _two_groups(names)
    if groups is None:
        return said
    said += " It covers everything in between as well."
    if search is not None and _need_fewer_apart(groups, search):
        nearer, farther = (names_in_words(group, MOST_NAMES) for group in groups)
        said += (
            f" Two separate searches, one for {nearer} and one for {farther}, would probably need fewer "
            "satellites in all."
        )
    return said


def _two_groups(names: Sequence[str]) -> tuple[list[str], list[str]] | None:
    """Return the places on either side of the widest stretch of latitudes where there is none of them, those
    nearer the equator first, or None if there is no wide one."""
    by_distance = sorted(names, key=lambda name: strip_to_search([name]))
    reached = [strip_to_search(by_distance[: number + 1])[1] for number in range(len(by_distance))]
    starts = [strip_to_search([name])[0] for name in by_distance]
    gaps_deg = [start - end for end, start in zip(reached, starts[1:], strict=False)]
    widest_deg = max(gaps_deg, default=0)
    if widest_deg < WIDE_GAP_DEG:
        return None
    split = gaps_deg.index(widest_deg) + 1
    return by_distance[:split], by_distance[split:]


def _need_fewer_apart(groups: Sequence[Sequence[str]], search: SynthesisConfig) -> bool:
    """Return whether a constellation for each group is expected to take clearly fewer satellites than one
    for all, at the best of the heights that are searched."""

    def expected(names: Sequence[str]) -> float:
        config = replace(search, latitude_range_deg=strip_to_search(names))
        return min(expected_num_sats(config, height_km) for height_km in config.orbit_height_values_km())

    return sum(map(expected, groups)) < CHEAPER_APART * expected([name for group in groups for name in group])


def _about_far_parts(places: Sequence[Place]) -> list[str]:
    """Return which far-off parts of the places the strip does not serve, unless they are chosen too."""
    if not places:
        return []
    nearest_deg, farthest_deg = northern_image_deg(*map(band_of, places))
    left_out = []
    for place in places:
        parts = []
        for name in place.far_parts:
            south_deg, north_deg = northern_image_deg(band_of(all_places()[name]))
            if south_deg < nearest_deg or north_deg > farthest_deg:
                parts.append(name)
        if parts:
            left_out.append(f"{names_in_words(parts, MOST_FAR_PARTS)} ({place.name})")
    if not left_out:
        return []
    named = "; ".join(left_out)
    return [f"Far-off parts are not, or not wholly, in the strip: {named}. Add them if you need them."]
