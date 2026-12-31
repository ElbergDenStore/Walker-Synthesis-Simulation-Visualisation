"""The questions of the first page, in plain words, and the configuration that the answers make.

The page asks what a person knows: where, how free the view of the sky is, how high the satellites fly. The
rest has a default that gives a good answer within a minute or two. The form and the text under "Advanced"
are two views of one search: `configurations_of` goes from the answers to the text, `answers_from` the other
way.
"""

import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace

from walkersim.config import EvenlySpaced, SynthesisConfig
from walkersim.web.limits import LARGEST_COUNTS, Refusal, checked_number, mistakes_refused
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
        """Where a satellite at this angle is drawn: 100 from the person, with y pointing down."""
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
VIEW_KEYS = (*(choice.key for choice in VIEW_CHOICES), OWN)
HEIGHT_KEYS = (*(choice.key for choice in HEIGHT_CHOICES), OWN)
ARRANGEMENTS = ("delta", "star", "both")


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


NUMBERS = {
    "south_deg": ("The southern edge", -90, 90),
    "north_deg": ("The northern edge", -90, 90),
    "min_elevation_deg": ("The angle above the horizon", 0, 80),
    "lowest_km": ("The lowest height, in km,", 100, 50_000),
    "highest_km": ("The greatest height, in km,", 100, 50_000),
    "num_heights": ("The number of heights", 1, LARGEST_COUNTS["count"]),
    "most_rings": ("The largest number of rings", 2, LARGEST_COUNTS["num_planes"]),
    "most_per_ring": ("The largest number of satellites in a ring", 1, LARGEST_COUNTS["sats_per_plane"]),
    "first_tilt_deg": ("The smallest tilt", 0, 180),
    "last_tilt_deg": ("The largest tilt", 0, 180),
    "num_tilts": ("The number of tilts", 1, LARGEST_COUNTS["count"]),
}
"""What a message calls each number, and the smallest and largest that it can be. How much of it this server
takes is a question for limits.py."""


def read_answers(fields: Mapping[str, str]) -> Answers:
    """Return the answers in the fields of the form, or raise a `Refusal` that says which one to change.

    A field that is missing has its default. A place in the list decides the band, whatever the two edges say.
    """
    defaults = asdict(Answers())
    values = {name: fields.get(name, default) for name, default in defaults.items()}
    # What was chosen from a list goes first: a number that is hidden on the page may be anything.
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
    for name, (called, lowest, highest) in NUMBERS.items():
        is_whole = isinstance(defaults[name], int)
        values[name] = checked_number(values[name], called, lowest, highest, is_whole=is_whole)
    answers = Answers(**values)
    _check(answers)
    return answers


def answers_as_sent(fields: Mapping[str, str]) -> Answers:
    """Return the answers to show again beside a refusal: every one that can be read by itself, whether they
    fit together or not. In place of one that cannot, the example's."""
    answers = Answers(place="")
    for name in asdict(answers):
        try:
            answers = _with_answer(answers, name, fields.get(name, ""))
        except Refusal:
            continue
    place = all_places().get(answers.place)
    if place is not None:
        answers = replace(answers, south_deg=place.south_deg, north_deg=place.north_deg)
    return answers


def _with_answer(answers: Answers, name: str, sent: str) -> Answers:
    """Return the answers with one of them as it was sent, or raise a `Refusal` if that is none."""
    if name in NUMBERS:
        is_whole = isinstance(getattr(answers, name), int)
        return replace(answers, **{name: checked_number(sent, *NUMBERS[name], is_whole=is_whole)})
    choices = {
        "place": all_places(),
        "view": VIEW_KEYS,
        "height": HEIGHT_KEYS,
        "arrangement": ARRANGEMENTS,
    }[name]
    if sent not in choices:
        raise Refusal(f"There is no such {name}.")
    return replace(answers, **{name: sent})


def _check(answers: Answers) -> None:
    """Refuse answers that make no search together. The loader checks everything again."""
    if answers.south_deg > answers.north_deg:
        raise Refusal(
            "The southern edge must be south of the northern edge. South of the equator the numbers are "
            "negative: the South Pole is -90."
        )
    if answers.view not in VIEW_KEYS:
        raise Refusal("Choose one of the views of the sky.")
    if answers.height not in HEIGHT_KEYS:
        raise Refusal("Choose one of the heights.")
    if answers.lowest_km > answers.highest_km:
        raise Refusal("The lowest height must not be above the greatest height.")
    if answers.num_heights == 1 and answers.lowest_km != answers.highest_km:
        raise Refusal("To search one height only, give the same number as the lowest and the greatest.")
    if answers.arrangement not in ARRANGEMENTS:
        raise Refusal("Choose one of the arrangements of the rings.")
    if answers.first_tilt_deg > answers.last_tilt_deg:
        raise Refusal("The smallest tilt must not be above the largest.")
    if answers.num_tilts == 1 and answers.first_tilt_deg != answers.last_tilt_deg:
        raise Refusal("To search one tilt only, give the same number as the smallest and the largest.")


def configurations_of(answers: Answers) -> list[SynthesisConfig]:
    """Return the search that the answers describe, or the two searches of `both`, the Delta first.

    Raises a `Refusal` if there can be no such search, for example because its rings never come near the
    place.
    """
    with mistakes_refused():
        return _configurations_of(answers)


def _configurations_of(answers: Answers) -> list[SynthesisConfig]:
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
    except Refusal:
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
