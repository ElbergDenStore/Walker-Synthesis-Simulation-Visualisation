"""Numbers and results in words, for everybody.

The words of the field are in plotting/plain_words.py, which the pictures use too. The templates call
all of this `words`.
"""

import math
from collections.abc import Collection, Mapping, Sequence
from typing import Any

from walkersim.angle_text import full_angle, latitude_text
from walkersim.plotting import plain_words
from walkersim.plotting.plain_words import ARRANGEMENTS, TERMS
from walkersim.plotting.stated_search import StatedDesign, smallest_of


def latitude_in_words(latitude_deg: float) -> str:
    """Return for example "34.8° south", "the equator" or "the North Pole"."""
    # A round number as it is; an edge such as 54°35', which has no short decimal number, in minutes.
    size = full_angle(abs(latitude_deg))
    size = f"{size}°" if len(size.partition(".")[2]) <= 2 else latitude_text(abs(latitude_deg))
    names = {0: "the equator", 90: "the North Pole", -90: "the South Pole"}
    side = "north" if latitude_deg > 0 else "south"
    return names.get(latitude_deg, f"{size} {side}")


def latitude_on_map(latitude_deg: float) -> str:
    """Return for example "34.8° S". static/start.js writes the same while a visitor drags."""
    side = "N" if latitude_deg > 0 else "S" if latitude_deg < 0 else ""
    return f"{abs(round(latitude_deg, 1)):g}° {side}".strip()


def longitude_in_words(longitude_deg: float) -> str:
    """Return for example "85.6° east"."""
    return f"{abs(longitude_deg):g}° {'east' if longitude_deg >= 0 else 'west'}"


def band_in_words(latitude_range_deg: tuple[float, float]) -> str:
    """Return for example "from 59.8° north to 83.6° north", or "on the equator" if it is a single line."""
    south, north = map(latitude_in_words, latitude_range_deg)
    if south == north:
        return f"{'on' if latitude_range_deg[0] == 0 else 'at'} {south}"
    return f"from {south} to {north}"


def heights_in_words(heights_km: list[float]) -> str:
    """Return for example "1000 km" or "500 to 1200 km"."""
    lowest, highest = min(heights_km), max(heights_km)
    return f"{lowest:g} km" if lowest == highest else f"{lowest:g} to {highest:g} km"


def planes_in_words(design: StatedDesign) -> str:
    """Return for example "4 orbital planes of 14 satellites, inclination 76.91°"."""
    return plain_words.planes_in_words(design.num_planes, design.sats_per_plane, design.inclination_deg)


def planes_of_miss(miss: Mapping[str, Any]) -> str:
    """Return the same for a design in the file nearest_miss.json."""
    inclination = full_angle(miss["inclination_deg"])
    return plain_words.planes_in_words(miss["num_planes"], miss["sats_per_plane"], inclination)


def gap_in_words(needed: int) -> str:
    """Return what a constellation has that is not enough: "a coverage gap", and what that means if more than
    one satellite is needed."""
    if needed == 1:
        return f"a {TERMS.coverage_gap}"
    return (
        f"a {TERMS.coverage_gap}, a place and moment with fewer than {needed} satellites {TERMS.in_view},"
    )


def about(number: float) -> str:
    """Return a number with two digits that count: 471.9 is "470"."""
    size = 10 ** max(math.floor(math.log10(max(number, 1))) - 1, 0)
    return f"{max(round(number / size) * size, 1):,}"


def comparison_in_words(
    smallest: StatedDesign,
    designs: Sequence[StatedDesign],
    kinds_searched: Collection[str],
    most_planes: int,
) -> str:
    """Return which kind of constellation the answer is, and what the other needs at the same height.

    `most_planes` is how many orbital planes the search allowed.
    """
    own = ARRANGEMENTS[smallest.kind]
    if len(kinds_searched) == 1:
        return f"Only {own}s were tried."
    kind = "star" if smallest.kind == "delta" else "delta"
    other = ARRANGEMENTS[kind]
    if smallest.num_planes == 1:
        found = f"One {TERMS.orbital_plane} is enough here, which is the simplest {own}"
    else:
        found = f"This is a {own}"
    at_this_height = [one for one in designs if one.orbit_height_km == smallest.orbit_height_km]
    best = smallest_of(one for one in at_this_height if one.kind == kind)
    if best is None:
        return f"{found}. No {other} was enough, even with the most satellites that were tried."
    if best.num_sats == smallest.num_sats:
        return f"{found}. A {other} takes as many satellites here."
    limit = f", with at most {most_planes} {TERMS.plane}s" if best.num_planes == most_planes else ""
    return f"{found}. A {other} would need {best.num_sats} satellites{limit}."


def not_quite(best_elevation_deg: float, min_elevation_deg: float) -> str:
    """Return how high a satellite stands that is too low, with as many digits as it takes to see how much is
    missing: 29.998° where 30° is the limit, 19.78° where 20° is."""
    if best_elevation_deg < 0:
        return "still below the horizon"
    missing_deg = min_elevation_deg - best_elevation_deg
    num_decimals = max(1 - math.floor(math.log10(missing_deg)), 1)  # two digits of what is missing
    return f"at an {TERMS.elevation} of only {full_angle(round(best_elevation_deg, num_decimals))}°"


def duration_in_words(duration_s: float) -> str:
    """Return a time that is only roughly known: "a few seconds", "about 5 minutes"."""
    if duration_s < 10:
        return "a few seconds"
    if duration_s < 50:
        return "less than a minute"
    minutes = round(duration_s / 60)
    if minutes < 90:
        return "about a minute" if minutes == 1 else f"about {minutes} minutes"
    return f"about {duration_s / 3600:.0f} hours"


def clock_in_words(duration_s: float) -> str:
    """Return a measured time: "42 seconds", "3 min 5 s" or "6 hours"."""
    minutes, seconds = divmod(round(duration_s), 60)
    if minutes == 0:
        return f"{seconds} second{'' if seconds == 1 else 's'}"
    hours, minutes = divmod(minutes, 60)
    if hours == 0:
        return f"{minutes} min {seconds} s" if seconds else f"{minutes} minute{'' if minutes == 1 else 's'}"
    if minutes or seconds:
        return f"{hours} h {minutes} min"
    return f"{hours} hour{'' if hours == 1 else 's'}"
