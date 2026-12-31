"""Numbers in words, for people who do not work with satellites.

The names of the arrangements are in plotting/plain_words.py, which the pictures use too. The templates call
all of this `words`.
"""

import math
from collections.abc import Collection, Mapping, Sequence
from typing import Any

from walkersim.angle_text import full_angle, latitude_text
from walkersim.plotting import plain_words
from walkersim.plotting.stated_search import StatedDesign, smallest_of
from walkersim.web.configuration_text import configuration_of
from walkersim.web.job_types import Job


def latitude_in_words(latitude_deg: float) -> str:
    """Return for example "34.8° south", "the equator" or "the North Pole"."""
    # A round number as it is; an edge such as 54°35', which has no short decimal number, in minutes.
    size = full_angle(abs(latitude_deg))
    size = f"{size}°" if len(size.partition(".")[2]) <= 2 else latitude_text(abs(latitude_deg))
    names = {0: "the equator", 90: "the North Pole", -90: "the South Pole"}
    side = "north" if latitude_deg > 0 else "south"
    return names.get(latitude_deg, f"{size} {side}")


def longitude_in_words(longitude_deg: float) -> str:
    """Return for example "85.6° east"."""
    return f"{abs(longitude_deg):g}° {'east' if longitude_deg >= 0 else 'west'}"


def strip_in_words(latitude_range_deg: tuple[float, float]) -> str:
    """Return for example "from 59.8° north to 83.6° north", or "on the equator" if it is a single line."""
    south, north = map(latitude_in_words, latitude_range_deg)
    if south == north:
        return f"{'on' if latitude_range_deg[0] == 0 else 'at'} {south}"
    return f"from {south} to {north}"


def heights_in_words(heights_km: list[float]) -> str:
    """Return for example "1000 km" or "500 to 1200 km"."""
    lowest, highest = min(heights_km), max(heights_km)
    return f"{lowest:g} km" if lowest == highest else f"{lowest:g} to {highest:g} km"


def rings_in_words(design: StatedDesign) -> str:
    """Return for example "4 rings of 14 satellites, tilted 76.91°"."""
    return plain_words.rings_in_words(
        design.kind, design.num_planes, design.sats_per_plane, design.inclination_deg
    )


def rings_of_miss(miss: Mapping[str, Any]) -> str:
    """Return the same for a design in the file nearest_miss.json."""
    inclination = full_angle(miss["inclination_deg"])
    return plain_words.rings_in_words(miss["kind"], miss["num_planes"], miss["sats_per_plane"], inclination)


def about(number: float) -> str:
    """Return a number with two digits that count: 471.9 is "470"."""
    size = 10 ** max(math.floor(math.log10(max(number, 1))) - 1, 0)
    return f"{max(round(number / size) * size, 1):,}"


def comparison_in_words(
    smallest: StatedDesign, designs: Sequence[StatedDesign], kinds_searched: Collection[str]
) -> str:
    """Return what the other arrangement of the rings needs at the same height, as one sentence."""
    other = "star" if smallest.kind == "delta" else "delta"
    name = plain_words.ARRANGEMENTS[other]
    if other not in kinds_searched:
        return f"{name} were not tried."
    at_this_height = [one for one in designs if one.orbit_height_km == smallest.orbit_height_km]
    best = smallest_of(one for one in at_this_height if one.kind == other)
    if best is None:
        return f"{name} are not enough at this height, even with the most satellites that were tried."
    if best.num_sats == smallest.num_sats:
        return f"{name} would need just as many."
    return f"{name} would need {best.num_sats}."


def not_quite(best_elevation_deg: float) -> str:
    """Return how high a satellite stands that is too low, rounded down: 19.98° is not 20°."""
    if best_elevation_deg < 0:
        return "still below the horizon"
    return f"only {math.floor(best_elevation_deg * 10) / 10:g}° above the horizon"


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


def title_of(job: Job) -> str:
    """Return what a job is about, in a few words."""
    request = job.request
    try:
        config = configuration_of(request.configuration)
    except (ValueError, ArithmeticError, TypeError):  # accepted by an older version of the program
        return request.place or f"A {request.kind} that cannot be read any more"
    strip = strip_in_words(config.latitude_range_deg)
    where = request.place or f"{strip[0].upper()}{strip[1:]}"
    if request.kind == "search":
        only = (
            "" if request.second_configuration else f", {plain_words.ARRANGEMENTS[config.kind].lower()} only"
        )
        return f"{where}, {heights_in_words(config.orbit_height_values_km())} up{only}"
    if request.kind == "simulation":
        orbit = config.constellation
        return f"{where}: {orbit.num_sats} satellites followed, {orbit.orbit_height_m / 1e3:g} km up"
    num_sats = request.design.num_planes * request.design.sats_per_plane
    if request.kind == "nearest_miss":
        return f"{where}: why not fewer than {num_sats} satellites?"
    return f"{where}: the worst place for {num_sats} satellites, {request.design.orbit_height_km:g} km up"
