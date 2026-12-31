"""From the answer to one question to the other one about the same region, with everything carried over.

The two questions are the same one, asked from either end: how few satellites keep one above an elevation, and
above which elevation can so many keep one. So all settings but one go from one search to the other, and the
result of each suggests a number for the other.
"""

import math
from dataclasses import dataclass, fields

from walkersim.config import BestElevationConfig, SmallestSearchConfig
from walkersim.config.smallest_search import ZoneSearchConfig
from walkersim.web.about_limit import about_limit
from walkersim.web.choices import NUMBERS
from walkersim.web.configuration_text import as_text
from walkersim.web.limits import Refusal, check_configuration, checked_number, mistakes_refused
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


def higher_elevation(elevation_deg: float | None) -> float:
    """Return a round elevation at least one degree above that of an answer, for example 25 after 20.39."""
    if elevation_deg is None:
        return FIRST_ELEVATION_deg
    _, _, highest_deg = NUMBERS["min_elevation_deg"]
    return float(min(5 * math.ceil((elevation_deg + 1) / 5), highest_deg))


@dataclass(frozen=True)
class Suggestion:
    """The number with which the result of one question suggests the other one."""

    number: float | int
    limit: str
    """What this website will not do of that search for lack of time."""


def suggestion_after(
    search: ZoneSearchConfig, answer: float | int | None, settings: ServerSettings
) -> Suggestion | None:
    """Return the other question that fits the answer of a search: more satellites than its smallest
    constellation has, or a higher elevation than its best one guarantees. None if this website would refuse
    it, or if there is no smallest constellation."""
    if isinstance(search, SmallestSearchConfig):
        if answer is None:
            return None
        question = best_elevation_question
        number = min(more_satellites(answer), most_satellites(question(search, answer), settings))
        if number <= answer:
            return None
    else:
        number = higher_elevation(answer)
        question = smallest_question
    try:
        checked = check_configuration(as_text(question(search, number)), settings)
    except Refusal:
        return None
    return Suggestion(number, about_limit(checked, settings))
