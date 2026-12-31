"""What the visitors of a load test ask for: the choices of the first page, mostly those that it opens with.

The shares are a guess of what people will choose, not a measurement: the website has had no visitors yet. As
on a real day, some visitors ask the same question, and then share one job.
"""

import random
from dataclasses import asdict

from walkersim.web.choices import ARRANGEMENT_CHOICES, ELEVATION, HEIGHT_CHOICES, PLANES_CHOICES, VIEW_CHOICES
from walkersim.web.form import Answers
from walkersim.web.places import AREAS, all_places

SHARE_THAT_KEEPS_AN_ANSWER = 0.5
"""Of the visitors, for each question. The others choose any of the answers, this one included."""
SHARE_OF_LARGE_AREAS = 0.4
"""Of the visitors who choose another place."""
SHARE_OF_HEAVIEST = 0.05
"""Ask for the whole Earth from 550 km with a blocked view. Of the single heights, that takes the search
longest."""
SHARE_WITH_TWO_IN_VIEW = 0.1
"""Want at least two satellites in view, whatever else they ask."""
SHARE_OF_OTHER_QUESTION = 0.2
"""Ask how good so many satellites can be, and not how many it takes."""
NUMBERS_OF_SATELLITES = (24, 45, 60, 66, 100, 150)
HEAVIEST = {"places": "The whole Earth", "height": "low", "view": "blocked"}


def random_answers(chance: random.Random) -> dict[str, str]:
    """Return the fields of the first page's form, as a visitor leaves them."""
    keys = {
        "places": _places(is_large_area=chance.random() < SHARE_OF_LARGE_AREAS),
        "view": [choice.key for choice in VIEW_CHOICES],
        "height": [choice.key for choice in HEIGHT_CHOICES],
        "planes": [choice.key for choice in PLANES_CHOICES],
        "arrangement": [choice.key for choice in ARRANGEMENT_CHOICES],
    }
    chosen = {
        name: chance.choice(answers)
        for name, answers in keys.items()
        if chance.random() > SHARE_THAT_KEEPS_AN_ANSWER
    }
    if chance.random() < SHARE_OF_HEAVIEST:
        chosen |= HEAVIEST
    if chance.random() < SHARE_WITH_TWO_IN_VIEW:
        chosen["in_view"] = "two"
    if chance.random() < SHARE_OF_OTHER_QUESTION:
        chosen |= {"question": ELEVATION, "num_sats": chance.choice(NUMBERS_OF_SATELLITES)}
    usual = asdict(Answers()) | {"places": "\n".join(Answers().places)}
    return {name: str(value) for name, value in (usual | chosen).items()}


def _places(is_large_area: bool) -> list[str]:
    return [place.name for place in all_places().values() if (place.group == AREAS) == is_large_area]
