"""Among which constellations an answer was proven, in words.

"No constellation does this" is true only of those that were searched. A person, or the website, can limit
the planes, the inclinations or the kind, and such a limit is often the only reason why nothing was found. So
every sentence of the commands and of the web pages that says what none does takes its subject from here:

    f"No {one_searched(config, 'exactly 97 satellites')} keeps a satellite above the horizon everywhere."

    No constellation of those searched, with exactly 97 satellites and at most 3 orbital planes, keeps ...
"""

from collections.abc import Sequence

from walkersim.angle_text import full_angle
from walkersim.config.smallest_search import ZoneSearchConfig

NAMES = {"delta": "Walker Delta", "star": "Walker Star"}
"""These and the words below are those of the pages (`plotting/plain_words.py`); a test compares them."""


def has_limits(config: ZoneSearchConfig) -> bool:
    """Return whether a search leaves out any of the constellations that it could go through."""
    return config.kind != "both" or config.max_num_planes is not None or config.has_inclination_limit


def one_searched(config: ZoneSearchConfig, satellites: str = "", degrees: str = " degrees") -> str:
    """Return the subject of a sentence about what none does: "constellation of those searched", or with the
    limits "Walker Delta of those searched, with at most 3 orbital planes,".

    `satellites` is a limit that belongs to the sentence, such as "exactly 97 satellites". `degrees` is how
    the unit is written.
    """
    return f"{_kind(config)} of {those_searched(config, satellites, degrees)}"


def those_searched(config: ZoneSearchConfig, satellites: str = "", degrees: str = " degrees") -> str:
    """Return the same without the kind: "those searched, with at most 3 orbital planes,"."""
    limits = [satellites] if satellites else []
    limits += _limits(config, degrees)
    return f"those searched, with {joined(limits)}," if limits else "those searched"


def only_these(config: ZoneSearchConfig, degrees: str = " degrees") -> str:
    """Return a sentence that goes before a list of what is settled so far: "Only Walker Stars with at most 3
    orbital planes are searched." Empty if nothing is left out."""
    if not has_limits(config):
        return ""
    limits = _limits(config, degrees)
    return f"Only {_kind(config)}s{f' with {joined(limits)}' if limits else ''} are searched."


def joined(parts: Sequence[str], last_word: str = "and") -> str:
    """Return for example "a, b and c"."""
    return f" {last_word} ".join(filter(None, [", ".join(parts[:-1]), parts[-1]]))


def _kind(config: ZoneSearchConfig) -> str:
    return NAMES.get(config.kind, "constellation")


def _limits(config: ZoneSearchConfig, degrees: str) -> list[str]:
    limits = []
    if (most := config.max_num_planes) is not None:
        limits.append(f"at most {most} orbital plane{'' if most == 1 else 's'}")
    if config.has_inclination_limit:
        lowest, highest = map(full_angle, config.inclination_range_deg)
        angles = f"{lowest}{degrees}" if lowest == highest else f"{lowest} to {highest}{degrees}"
        of_which = " for Walker Deltas" if config.kind == "both" else ""
        limits.append(f"an inclination of {angles}{of_which}")
    return limits
