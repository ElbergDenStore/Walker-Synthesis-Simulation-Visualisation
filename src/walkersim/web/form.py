"""The questions of the first page, in plain words, and the configuration that the answers make.

The page asks what a person knows: where, how free the view of the sky is, how high the satellites fly. The rest
has a default that gives a good answer within a minute or two. The form and the text under "Advanced" are two
views of one search: `configurations_of` goes from the answers to the text, `answers_from` the other way.
"""

import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace

from walkersim.config import EvenlySpaced, SynthesisConfig
from walkersim.config.plausible import ORBIT_HEIGHT
from walkersim.web.limits import Refusal
from walkersim.web.places import all_places


@dataclass(frozen=True)
class ViewChoice:
    """How high above the horizon a satellite must stand, as a person on the ground would say it."""

    key: str
    """What the form sends."""
    name: str
    explanation: str
    angle_deg: float

    @property
    def satellite_in_picture(self) -> tuple[float, float]:
        """Where a satellite at this angle is drawn: 100 to the right of the person and up, y pointing down."""
        angle_rad = math.radians(self.angle_deg)
        return 100 * math.cos(angle_rad), -100 * math.sin(angle_rad)


VIEW_CHOICES = (
    ViewChoice("open", "Open view", "At sea, on a plain or on a hilltop.", 10.0),
    ViewChoice("normal", "Normal view", "In the countryside, with some trees and houses around.", 20.0),
    ViewChoice("blocked", "Blocked view", "In a town, a forest or a valley.", 30.0),
)


@dataclass(frozen=True)
class HeightChoice:
    """A height at which the satellites can fly."""

    key: str
    """What the form sends."""
    name: str
    explanation: str
    heights_km: tuple[float, float, int]
    """Lowest, highest and how many."""


HEIGHT_CHOICES = (
    HeightChoice("low", "550 km", "Low, like most Starlink satellites.", (550, 550, 1)),
    HeightChoice("middle", "800 km", "Close to where the Iridium satellites fly.", (800, 800, 1)),
    HeightChoice("high", "1000 km", "A good first try.", (1000, 1000, 1)),
    HeightChoice("higher", "1200 km", "High, like the OneWeb satellites.", (1200, 1200, 1)),
    HeightChoice("compare", "Compare", "Eight heights from 500 to 1200 km. Takes longer.", (500, 1200, 8)),
)
OWN = "own"
"""The key of the choice that has fields of its own to fill in."""


@dataclass(frozen=True)
class Answers:
    """The answers on the first page. The defaults are the example that the page opens with."""

    place: str = "Greenland"
    """A name in the list of places, or empty for a band of the visitor's own."""
    south_deg: float = 59.8
    north_deg: float = 83.6
    view: str = "normal"
    """The key of a `ViewChoice`, or `OWN` for the angle below."""
    min_elevation_deg: float = 20.0
    height: str = "high"
    """The key of a `HeightChoice`, or `OWN` for the three numbers below."""
    lowest_km: float = 1000.0
    highest_km: float = 1000.0
    num_heights: int = 1
    arrangement: str = "delta"
    """`delta`, `star` or `both`."""
    most_rings: int = 12
    most_per_ring: int = 60
    first_tilt_deg: float = 0.0
    last_tilt_deg: float = 90.0
    num_tilts: int = 91


NAMES = {
    "south_deg": "The southern edge",
    "north_deg": "The northern edge",
    "min_elevation_deg": "The angle above the horizon",
    "lowest_km": "The lowest height",
    "highest_km": "The greatest height",
    "num_heights": "The number of heights",
    "most_rings": "The largest number of rings",
    "most_per_ring": "The largest number of satellites in a ring",
    "first_tilt_deg": "The smallest tilt",
    "last_tilt_deg": "The largest tilt",
    "num_tilts": "The number of tilts",
}
"""What a message calls each number."""


def read_answers(fields: Mapping[str, str]) -> Answers:
    """Return the answers in the fields of the form, or raise a `Refusal` that says which one to change.

    A field that is missing has its default. A place in the list decides the band, whatever the two edges say.
    """
    defaults = asdict(Answers())
    values = {name: fields.get(name, default) for name, default in defaults.items()}
    for name in NAMES:
        values[name] = _number(name, values[name], type(defaults[name]))

    place = all_places().get(str(values["place"]))
    if place is not None:
        values |= {"south_deg": place.south_deg, "north_deg": place.north_deg}
    else:
        values["place"] = ""
    for choice in VIEW_CHOICES:
        if choice.key == values["view"]:
            values["min_elevation_deg"] = choice.angle_deg
    for choice in HEIGHT_CHOICES:
        if choice.key == values["height"]:
            lowest_km, highest_km, num_heights = choice.heights_km
            values |= {"lowest_km": lowest_km, "highest_km": highest_km, "num_heights": num_heights}
    answers = Answers(**values)
    _check(answers)
    return answers


def _number(name: str, value: object, number_type: type) -> float | int:
    """Return what was typed as a number. A decimal comma is accepted."""
    try:
        number = float(str(value).strip().replace(",", "."))
    except ValueError:
        number = math.nan
    if not math.isfinite(number):
        raise Refusal(f"{NAMES[name]} must be a number.")
    if number_type is int and not number.is_integer():
        raise Refusal(f"{NAMES[name]} must be a whole number.")
    return number_type(number)


def _check(answers: Answers) -> None:
    """Refuse answers that make no search, in the words of the form. The loader checks everything again."""
    if not -90 <= answers.south_deg <= answers.north_deg <= 90:
        raise Refusal(
            "The southern edge must be south of the northern edge, and both between -90 (the South Pole) and "
            "90 (the North Pole)."
        )
    if answers.view not in {OWN, *(choice.key for choice in VIEW_CHOICES)}:
        raise Refusal("Choose one of the views of the sky.")
    if not 0 <= answers.min_elevation_deg <= 80:
        raise Refusal("The angle above the horizon must be between 0 and 80 degrees.")
    if answers.height not in {OWN, *(choice.key for choice in HEIGHT_CHOICES)}:
        raise Refusal("Choose one of the heights.")
    if ORBIT_HEIGHT.mistake(answers.lowest_km, "km") or ORBIT_HEIGHT.mistake(answers.highest_km, "km"):
        raise Refusal(f"The satellites can fly {ORBIT_HEIGHT.lowest} to {ORBIT_HEIGHT.highest} high.")
    if answers.lowest_km > answers.highest_km:
        raise Refusal("The lowest height must not be above the greatest height.")
    if answers.num_heights == 1 and answers.lowest_km != answers.highest_km:
        raise Refusal("To search one height only, give the same number as the lowest and the greatest.")
    if answers.arrangement not in ("delta", "star", "both"):
        raise Refusal("Choose one of the arrangements of the rings.")
    if not 0 <= answers.first_tilt_deg <= answers.last_tilt_deg <= 180:
        raise Refusal("The tilts must be between 0 and 180 degrees, the smallest first.")
    if answers.num_tilts == 1 and answers.first_tilt_deg != answers.last_tilt_deg:
        raise Refusal("To search one tilt only, give the same number as the smallest and the largest.")
    for name in ("num_heights", "most_per_ring", "num_tilts"):
        if getattr(answers, name) < 1:
            raise Refusal(f"{NAMES[name]} must be 1 or more.")
    if answers.most_rings < 2:
        raise Refusal(f"{NAMES['most_rings']} must be 2 or more.")


def configurations_of(answers: Answers) -> list[SynthesisConfig]:
    """Return the search that the answers describe, or the two searches of `both`, the Delta first."""
    heights = EvenlySpaced(
        first=float(answers.lowest_km), last=float(answers.highest_km), count=answers.num_heights
    )
    tilts = EvenlySpaced(first=answers.first_tilt_deg, last=answers.last_tilt_deg, count=answers.num_tilts)
    delta = SynthesisConfig(
        kind="delta",
        verification="exact",
        orbit_heights_km=heights,
        latitude_range_deg=(answers.south_deg, answers.north_deg),
        min_elevation_deg=answers.min_elevation_deg,
        num_planes_range=(1, answers.most_rings),
        sats_per_plane_range=(1, answers.most_per_ring),
        inclination_deg=tilts,
        target_num_candidates=1,
    )
    # The rings of a Star pass over the poles, and it takes two of them to have a distance between them.
    star = replace(
        delta,
        kind="star",
        num_planes_range=(2, answers.most_rings),
        inclination_deg=EvenlySpaced(first=90.0, last=90.0, count=1),
    )
    return {"delta": [delta], "star": [star], "both": [delta, star]}[answers.arrangement]


def answers_from(config: SynthesisConfig, place: str = "") -> Answers | None:
    """Return the answers that lead to this search, or None if the form cannot express it."""
    heights_km = config.orbit_height_values_km()
    lowest_km, highest_km, num_heights = min(heights_km), max(heights_km), len(heights_km)
    views = [choice.key for choice in VIEW_CHOICES if choice.angle_deg == config.min_elevation_deg]
    named = [
        choice.key for choice in HEIGHT_CHOICES if choice.heights_km == (lowest_km, highest_km, num_heights)
    ]
    answers = Answers(
        place=_place_with_band(config.latitude_range_deg, place),
        south_deg=config.latitude_range_deg[0],
        north_deg=config.latitude_range_deg[1],
        view=views[0] if views else OWN,
        min_elevation_deg=config.min_elevation_deg,
        height=named[0] if named else OWN,
        lowest_km=lowest_km,
        highest_km=highest_km,
        num_heights=num_heights,
        arrangement=config.kind,
        most_rings=config.num_planes_range[1],
        most_per_ring=config.sats_per_plane_range[1],
    )
    if config.kind == "delta":
        tilts = config.inclination_deg
        answers = replace(
            answers, first_tilt_deg=tilts.first, last_tilt_deg=tilts.last, num_tilts=tilts.count
        )
    try:
        (same,) = configurations_of(answers)
    except (ValueError, ArithmeticError):
        return None
    return answers if _is_same_search(same, config) else None


def _place_with_band(latitude_range_deg: tuple[float, float], place: str) -> str:
    """Return `place` if it is in the list and has this band, otherwise nothing."""
    chosen = all_places().get(place)
    is_it = chosen is not None and (chosen.south_deg, chosen.north_deg) == latitude_range_deg
    return place if is_it else ""


def _is_same_search(first: SynthesisConfig, second: SynthesisConfig) -> bool:
    """Compare two searches, whether their heights are written as a list or as a range."""
    first, second = (
        replace(config, orbit_heights_km=tuple(config.orbit_height_values_km())) for config in (first, second)
    )
    return first == second
