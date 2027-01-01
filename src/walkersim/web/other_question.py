"""From the answer to one question to the other one about the same region, with everything carried over.

The two questions are the same one, asked from either end: how few satellites keep one above an elevation, and
above which elevation can so many keep one. So all settings but one go from one search to the other, and the
result of each suggests a number for the other. A design that has no room for real orbits suggests a third
search: the same one for a minimum elevation a little higher.
"""

import math
from dataclasses import dataclass, fields

from walkersim.config import BestElevationConfig, SmallestSearchConfig
from walkersim.config.smallest_search import ZoneSearchConfig
from walkersim.plotting.plain_words import TERMS
from walkersim.synthesis.smallest.search_result import SmallestSearchResult
from walkersim.web.about_limit import about_limit
from walkersim.web.choices import NUMBERS
from walkersim.web.configuration_text import as_text
from walkersim.web.limits import (
    TOO_LONG_FORM,
    Refusal,
    check_configuration,
    checked_number,
    mistakes_refused,
)
from walkersim.web.plane_limit import most_satellites
from walkersim.web.settings import ServerSettings

FIRST_ELEVATION_deg = 10.0
"""What to ask about if the satellites at hand guarantee none: the least that is good for much."""


def best_elevation_question(search: ZoneSearchConfig, num_sats: object) -> BestElevationConfig:
    """Return the search for the highest elevation of at most so many satellites, for the region of another
    search. A `Refusal` says what is wrong with the number, which a visitor gives."""
    number = checked_number(num_sats, *NUMBERS["num_sats"], is_whole=True)
    shared = {field.name: getattr(search, field.name) for field in fields(ZoneSearchConfig)}
    with mistakes_refused():
        return BestElevationConfig(num_sats=number, **shared)


def smallest_question(search: ZoneSearchConfig, min_elevation_deg: object) -> SmallestSearchConfig:
    """Return the search for the fewest satellites that keep one above this elevation, in the same way."""
    angle_deg = checked_number(min_elevation_deg, *NUMBERS["min_elevation_deg"])
    shared = {field.name: getattr(search, field.name) for field in fields(ZoneSearchConfig)}
    with mistakes_refused():
        return SmallestSearchConfig(min_elevation_deg=angle_deg, **shared)


def more_satellites(num_sats: int) -> int:
    """Return a round number of satellites about a third larger, for example 60 after 45."""
    step = 10 if num_sats < 150 else 50
    return math.ceil(num_sats * 4 / 3 / step) * step


def higher_elevation(elevation_deg: float) -> float:
    """Return a round elevation at least one degree above another, for example 25 after 20.39."""
    return 5.0 * math.ceil((elevation_deg + 1) / 5)


@dataclass(frozen=True)
class Suggestion:
    """The number with which the result of one question suggests the other one."""

    number: float | int | None
    """None if this website does not take that search."""
    limit: str
    """What this website will not do of that search for lack of time, or why it does not take it at all."""


def more_satellites_after(
    search: SmallestSearchConfig, num_sats: int | None, settings: ServerSettings
) -> Suggestion | None:
    """Return the question how good more satellites would be than the smallest constellation has. None if
    there is no such constellation."""
    if num_sats is None:
        return None
    cannot = f"How good more than {num_sats} satellites would be cannot be asked here."
    try:
        most = most_satellites(best_elevation_question(search, num_sats), settings)
        number = min(more_satellites(num_sats), most)
        if number <= num_sats:
            time = (
                f"For this {TERMS.latitude_band}, this website has the time for up to about {most} satellites"
            )
            return Suggestion(None, f"{cannot} {time}.")
        return _suggested(number, best_elevation_question(search, number), settings)
    except Refusal as refusal:
        return Suggestion(None, f"{cannot} {refusal}")


def higher_elevation_after(
    search: BestElevationConfig, elevation_deg: float | None, settings: ServerSettings
) -> Suggestion:
    """Return the question how many satellites it takes for a higher elevation than the best design
    guarantees; for `FIRST_ELEVATION_deg` if nothing was found."""
    number = FIRST_ELEVATION_deg if elevation_deg is None else higher_elevation(elevation_deg)
    return _smallest_suggested(search, number, settings)


def with_room_after(result: SmallestSearchResult, settings: ServerSettings) -> Suggestion | None:
    """Return the same search for the minimum elevation at which its answer has room for real orbits. None if
    the smallest constellation has room, or if there is none."""
    if result.smallest is None or result.has_room:
        return None
    return _smallest_suggested(result.config, result.elevation_with_room_deg, settings)


def _smallest_suggested(search: ZoneSearchConfig, number: float, settings: ServerSettings) -> Suggestion:
    try:
        return _suggested(number, smallest_question(search, number), settings)
    except Refusal as refusal:
        cannot = f"How many satellites it takes for {number:g}° cannot be asked here."
        return Suggestion(None, f"{cannot} {refusal}")


def _suggested(number: float | int, question: ZoneSearchConfig, settings: ServerSettings) -> Suggestion:
    """Return a question as a suggestion, or raise the `Refusal` with which this website would answer it."""
    checked = check_configuration(as_text(question), settings, TOO_LONG_FORM)
    return Suggestion(number, about_limit(checked, settings))
