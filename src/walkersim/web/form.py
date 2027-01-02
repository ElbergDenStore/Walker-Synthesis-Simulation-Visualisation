"""The questions of the first page, and the configuration that the answers make.

The page asks what a person knows: where, how free the view of the sky is, how many satellites must be there
at once, how high they fly. The rest has a default that gives a good answer within seconds. What there is to
choose from is in choices.py.

There is one form for two questions, "How many satellites does it take?" and "How good can N satellites be?".
They share every answer but two: the first takes the minimum elevation as given and looks for the number of
satellites, the second does the opposite.

The form and the text under "Advanced" are two views of one search: `configuration_from` goes from the answers
to the text, `answers_from` the other way.
"""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from typing import Any

from walkersim.config import BestElevationConfig, EvenlySpaced, SmallestSearchConfig
from walkersim.config.smallest_search import EVERY_INCLINATION_deg, ZoneSearchConfig
from walkersim.plotting.plain_words import TERMS
from walkersim.web.choices import (
    ARRANGEMENT_CHOICES,
    CHOICES,
    CIRCLES,
    ELEVATION,
    HEIGHT_CHOICES,
    IN_VIEW_CHOICES,
    NUMBERS,
    OWN,
    PLANES_CHOICES,
    SATELLITES,
    SGP4,
    VIEW_CHOICES,
)
from walkersim.web.latitude_bands import band_to_search, band_to_show
from walkersim.web.limits import Refusal, checked_number, mistakes_refused
from walkersim.web.places import all_places


@dataclass(frozen=True)
class Answers:
    """The answers on the first page. The defaults are the example that the page opens with."""

    question: str = SATELLITES
    """The key of a `QuestionChoice`."""
    places: tuple[str, ...] = ("Greenland",)
    """Names in the list of places, in its order. Without any, the band is the visitor's own."""
    south_deg: float = 59.8
    north_deg: float = 83.6
    """The band on the map: as the visitor set it, or what the places need (latitude_bands.py)."""
    view: str = "normal"
    """The key of a `ViewChoice`, or `OWN` for the angle below."""
    min_elevation_deg: float = 20.0
    """These two count for `SATELLITES` only, and the next one for `ELEVATION` only."""
    num_sats: int = 60
    """How many satellites there are at most."""
    in_view: str = "one"
    """The key of an `InViewChoice`, or `OWN` for the number below."""
    min_satellites_in_view: int = 1
    height: str = "high"
    """The key of a `HeightChoice`, or `OWN` for the three numbers below."""
    lowest_km: float = 1000.0
    highest_km: float = 1000.0
    num_heights: int = 1
    orbits: str = CIRCLES
    """The key of an `OrbitsChoice`. It counts for `SATELLITES` only."""
    arrangement: str = "both"
    """The key of an `ArrangementChoice`."""
    planes: str = "any"
    """The key of a `PlanesChoice`, or `OWN` for the number below."""
    most_planes: int = 12
    """The largest number of orbital planes. It counts only with a choice that has one."""
    lowest_inclination_deg: float = EVERY_INCLINATION_deg[0]
    """The inclinations that a Walker Delta may have. A Walker Star here is polar."""
    highest_inclination_deg: float = EVERY_INCLINATION_deg[1]


def read_answers(fields: Mapping[str, str]) -> Answers:
    """Return the answers in the fields of the form, or raise a `Refusal` that says which one to change.

    A field that is missing has its default. Places decide the band, whatever its edges say.
    """
    defaults = asdict(Answers())
    values = {name: fields.get(name, default) for name, default in defaults.items()}
    # The page hides what belongs to the other question.
    of_satellites = ("view", "min_elevation_deg", "orbits")
    for name in of_satellites if values["question"] == ELEVATION else ("num_sats",):
        values[name] = defaults[name]
    # What was chosen from a list goes first: a number that is hidden on the page may be anything.
    if "places" in fields:
        values["places"] = places_in(fields["places"])
    if values["places"]:
        values["south_deg"], values["north_deg"] = band_to_show(values["places"])
    for choice in VIEW_CHOICES:
        if choice.key == values["view"]:
            values["min_elevation_deg"] = choice.angle_deg
    for choice in IN_VIEW_CHOICES:
        if choice.key == values["in_view"]:
            values["min_satellites_in_view"] = choice.number
    for choice in HEIGHT_CHOICES:
        if choice.key == values["height"]:
            lowest_km, highest_km, num_heights = choice.heights_km
            values |= {"lowest_km": lowest_km, "highest_km": highest_km, "num_heights": num_heights}
    for choice in PLANES_CHOICES:
        if choice.key == values["planes"]:
            values["most_planes"] = choice.most_planes or defaults["most_planes"]
    for name, (called, lowest, highest) in NUMBERS.items():
        is_whole = isinstance(defaults[name], int)
        values[name] = checked_number(values[name], called, lowest, highest, is_whole=is_whole)
    answers = _with_a_fitting_number_of_heights(Answers(**values))
    _check(answers)
    return answers


def places_in(field: str) -> tuple[str, ...]:
    """Return the places that a field names, one on each line, in the order of the list."""
    names = {name.strip() for name in field.splitlines()} - {""}
    if unknown := sorted(names - all_places().keys()):
        raise Refusal(f"There is no place called “{unknown[0]}” in the list. Choose one that is in it.")
    return tuple(name for name in all_places() if name in names)


def _with_a_fitting_number_of_heights(answers: Answers) -> Answers:
    """Two equal heights are one, and a range has at least its two ends, whatever the third field says."""
    if answers.lowest_km == answers.highest_km:
        return replace(answers, num_heights=1)
    return replace(answers, num_heights=max(answers.num_heights, 2))


def answers_as_sent(fields: Mapping[str, str]) -> Answers:
    """Return the answers to show again beside a refusal: every one that can be read by itself, whether they
    fit together or not. In place of one that cannot, the example's."""
    answers = Answers(places=())
    for name in asdict(answers):
        try:
            answers = _with_answer(answers, name, fields.get(name, ""))
        except Refusal:
            continue
    if answers.places:
        south_deg, north_deg = band_to_show(answers.places)
        answers = replace(answers, south_deg=south_deg, north_deg=north_deg)
    return answers


def _with_answer(answers: Answers, name: str, sent: str) -> Answers:
    """Return the answers with one of them as it was sent, or raise a `Refusal` if that is none."""
    if name in NUMBERS:
        is_whole = isinstance(getattr(answers, name), int)
        return replace(answers, **{name: checked_number(sent, *NUMBERS[name], is_whole=is_whole)})
    if name == "places":
        return replace(answers, places=places_in(sent))
    if sent not in CHOICES[name][1]:
        raise Refusal(f"There is no such {name}.")
    return replace(answers, **{name: sent})


def _check(answers: Answers) -> None:
    """Refuse answers that make no search together. The loader checks everything again."""
    if answers.south_deg > answers.north_deg:
        raise Refusal(
            "The southern edge must be south of the northern edge. South of the equator the numbers are "
            "negative: the South Pole is -90."
        )
    for name, (called, keys) in CHOICES.items():
        if getattr(answers, name) not in keys:
            raise Refusal(f"Choose one of the {called}.")
    if answers.lowest_km > answers.highest_km:
        raise Refusal(f"The lowest {TERMS.orbit_height} must not be above the greatest.")
    if answers.orbits == SGP4 and answers.min_satellites_in_view > 1:
        raise Refusal(
            f"The test with {TERMS.sgp4} only looks for places without any satellite. Choose “At least one” "
            f"satellite {TERMS.in_view}, or perfect circles."
        )
    if answers.lowest_inclination_deg > answers.highest_inclination_deg:
        raise Refusal(f"The smallest {TERMS.inclination} must not be above the largest.")


def configuration_from(answers: Answers) -> ZoneSearchConfig:
    """Return the search that the answers describe, or raise a `Refusal` if there can be no such search, for
    example because its planes never come near the place."""
    try:
        with mistakes_refused():
            return _configuration_from(answers)
    except Refusal as refusal:
        if "inclination_deg" in str(refusal):  # the package speaks to somebody who wrote a configuration
            raise Refusal(
                f"With so small an {TERMS.inclination}, the satellites stay near the equator and never come "
                f"high enough over your {TERMS.latitude_band}. Allow a larger {TERMS.inclination}."
            ) from refusal
        raise


def _configuration_from(answers: Answers) -> ZoneSearchConfig:
    lowest_km, highest_km = float(answers.lowest_km), float(answers.highest_km)
    (kinds,) = [choice.kinds for choice in ARRANGEMENT_CHOICES if choice.key == answers.arrangement]
    inclinations_deg = (answers.lowest_inclination_deg, answers.highest_inclination_deg)
    heights = EvenlySpaced(first=lowest_km, last=highest_km, count=answers.num_heights)
    of_both_questions = {
        "kind": "both" if len(kinds) == 2 else kinds[0],
        "orbit_heights_km": heights if answers.num_heights > 1 else (lowest_km,),
        "latitude_range_deg": band_to_search(answers.places) or (answers.south_deg, answers.north_deg),
        "min_satellites_in_view": answers.min_satellites_in_view,
        "max_num_planes": None if answers.planes == "any" else answers.most_planes,
        "inclination_range_deg": inclinations_deg if "delta" in kinds else EVERY_INCLINATION_deg,
    }
    if answers.question == ELEVATION:
        return BestElevationConfig(num_sats=answers.num_sats, **of_both_questions)
    return SmallestSearchConfig(
        min_elevation_deg=answers.min_elevation_deg,
        test_with_sgp4=answers.orbits == SGP4,
        **of_both_questions,
    )


def answers_from(config: ZoneSearchConfig, places: tuple[str, ...] = ()) -> Answers | None:
    """Return the answers that lead to this search, or None if the form cannot express it, for example because
    its heights are not evenly spaced.

    `places` are among them if this is the band that they need.
    """
    heights_km = config.orbit_height_values_km()
    lowest_km, highest_km, num_heights = min(heights_km), max(heights_km), len(heights_km)
    is_for_places = band_to_search(places) == config.latitude_range_deg
    south_deg, north_deg = band_to_show(places) if is_for_places else config.latitude_range_deg
    if isinstance(config, BestElevationConfig):
        asked = {"question": ELEVATION, "num_sats": config.num_sats}
    else:
        view = _key_of(VIEW_CHOICES, "angle_deg", config.min_elevation_deg)
        asked = {"question": SATELLITES, "view": view, "min_elevation_deg": config.min_elevation_deg}
        asked["orbits"] = SGP4 if config.test_with_sgp4 else CIRCLES
    answers = Answers(
        **asked,
        places=places if is_for_places else (),
        south_deg=south_deg,
        north_deg=north_deg,
        in_view=_key_of(IN_VIEW_CHOICES, "number", config.min_satellites_in_view),
        min_satellites_in_view=config.min_satellites_in_view,
        height=_key_of(HEIGHT_CHOICES, "heights_km", (lowest_km, highest_km, num_heights)),
        lowest_km=lowest_km,
        highest_km=highest_km,
        num_heights=num_heights,
        arrangement=config.kind,
        planes=_key_of(PLANES_CHOICES, "most_planes", config.max_num_planes),
        most_planes=config.max_num_planes or Answers().most_planes,
        lowest_inclination_deg=config.inclination_range_deg[0],
        highest_inclination_deg=config.inclination_range_deg[1],
    )
    try:
        return answers if _is_same_search(configuration_from(answers), config) else None
    except Refusal:
        return None


def _key_of(choices: Sequence[Any], name: str, value: object) -> str:
    """Return the key of the choice that stands for a value, or `OWN` if there is none."""
    return next((choice.key for choice in choices if getattr(choice, name) == value), OWN)


def _is_same_search(first: ZoneSearchConfig, second: ZoneSearchConfig) -> bool:
    """Compare two searches, whether their heights are written as a list or as a range."""
    first, second = (
        replace(config, orbit_heights_km=tuple(config.orbit_height_values_km())) for config in (first, second)
    )
    return first == second
