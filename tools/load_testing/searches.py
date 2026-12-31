"""What the visitors of a load test ask for: the choices of the first page, most often those that it opens with.

The weights are a guess of what people will choose, not a measurement: the website has had no visitors yet. As
on a real day, some visitors ask the same question, and then share one job.
"""

import random
from dataclasses import asdict

from walkersim.web.form import Answers

PLACES = {
    "Greenland": 40,
    "The whole Earth": 10,
    "Denmark": 8,
    "Norway": 5,
    "Germany": 5,
    "United States of America": 5,
    "India": 5,
    "Europe without Russia": 4,
    "Brazil": 4,
    "Australia": 4,
    "Japan": 4,
    "Kenya": 3,
    "The Arctic, from the polar circle": 3,
}
VIEWS = {"normal": 60, "open": 20, "blocked": 20}
HEIGHTS = {"high": 50, "low": 15, "middle": 10, "higher": 10, "compare": 15}
ARRANGEMENTS = {"delta": 86, "star": 8, "both": 6}


def random_answers(chance: random.Random) -> dict[str, str]:
    """Return the fields of the first page's form, as a visitor leaves them."""
    chosen = {
        "place": _one_of(PLACES, chance),
        "view": _one_of(VIEWS, chance),
        "height": _one_of(HEIGHTS, chance),
        "arrangement": _one_of(ARRANGEMENTS, chance),
    }
    return {name: str(value) for name, value in (asdict(Answers()) | chosen).items()}


def _one_of(weights: dict[str, int], chance: random.Random) -> str:
    return chance.choices(list(weights), list(weights.values()))[0]
