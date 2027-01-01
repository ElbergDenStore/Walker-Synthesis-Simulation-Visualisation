"""What a search for the highest elevation has found, in words: for its result, and while it runs.

What is proven is decided in `synthesis/best_elevation/search_result.py`; here it is only said. The numbers
are those of the files that the search writes (`synthesis/best_elevation/result_files.py`). It settles the
constellations in the order of their number of orbital planes, so whatever comes later has more planes and a
higher elevation. The second side of an answer, that nothing guarantees a certain elevation, is always the
search's own number. The templates call all of this `found`.
"""

import math

from walkersim.config import BestElevationConfig
from walkersim.plotting.plain_words import ARRANGEMENTS, TERMS, satellites_in_words
from walkersim.synthesis.best_elevation.report import BETWEEN_IS_OPEN, compared_with_best
from walkersim.synthesis.best_elevation.search import RatedDesign
from walkersim.synthesis.best_elevation.search_result import (
    FINISHED,
    NO_ORBIT_COMES_NEAR,
    NOT_BEGUN,
    ONLY_BEGUN,
    SOME_UNDECIDED,
    BestElevationResult,
    HeightResult,
    KindResult,
)
from walkersim.synthesis.smallest.lower_orbits import (
    NOT_A_LIMIT,
    LOWER_BY_m,
    elevation_lost_deg,
    rounded_loss,
)
from walkersim.synthesis.smallest.those_searched import has_limits, one_searched
from walkersim.web.search_words import only_these, planes

__all__ = ["only_these", "planes"]
"""Words of both questions, which the templates of this one use too."""


def degrees(elevation_deg: float) -> str:
    """Return an elevation with the two decimals to which it is known: "20.40°"."""
    return f"{elevation_deg:.2f}°"


def in_the_sky(config: BestElevationConfig) -> str:
    """Return what the satellites guarantee, up to the number of degrees: "one always stands"."""
    needed = config.min_satellites_in_view
    return "one always stands" if needed == 1 else f"{needed} always stand"


def nothing_reaches(height: HeightResult, config: BestElevationConfig) -> str:
    """Return the second side of the answer: which elevation none of those searched guarantees. Only for a
    search that `is_answered`."""
    none = _none(config, f"at most {satellites_in_words(config.num_sats)}")
    doubt = "" if height.has_proven_best else f" {BETWEEN_IS_OPEN}"
    return f"{none} guarantees {degrees(height.none_reaches_deg())}.{doubt}"


def _none(config: BestElevationConfig, satellites: str) -> str:
    """Return the beginning of a sentence about what none does, with every limit of the search."""
    return f"No {one_searched(config, satellites, degrees='°')}"


def _keeps_enough(config: BestElevationConfig) -> str:
    needed = config.min_satellites_in_view
    return f"always keeps {'a satellite' if needed == 1 else satellites_in_words(needed)} above the horizon"


def with_all(height: HeightResult, config: BestElevationConfig) -> str:
    """Return what exactly the number of satellites asked for do, if the best constellation has fewer."""
    best = height.best
    if not height.is_finished or best.design.num_sats == config.num_sats:
        return ""
    exactly = f"exactly {satellites_in_words(config.num_sats)}"
    limit_deg = height.none_with_all_reaches_deg
    fewer = f"The best one needs only {best.design.num_sats} of your {config.num_sats} satellites."
    if height.none_with_all_covers:
        return f"{fewer} {_none(config, exactly)} {_keeps_enough(config)}."
    if height.uses_all is None:
        return (
            f"{fewer} With {exactly}, none was found that {_keeps_enough(config)}, but some are too close to "
            f"call. {_none(config, exactly)} guarantees {degrees(limit_deg)}."
        )
    all_of_them = height.uses_all.design
    doubt = "" if height.has_proven_best_of_all_satellites else f" {BETWEEN_IS_OPEN}"
    return (
        f"{fewer} With {exactly}, the best {'that was found' if doubt else 'of those searched'} guarantees "
        f"{degrees(height.uses_all.min_elevation_deg)}, {compared_with_best(height)}, in "
        f"{planes(all_of_them.num_planes)} of {all_of_them.sats_per_plane}. {_none(config, exactly)} "
        f"guarantees {degrees(limit_deg)}.{doubt}"
    )


def comparison(height: HeightResult) -> str:
    """Return which kind of constellation the best one is, and how high the other kind keeps a satellite."""
    best = height.best
    own = ARRANGEMENTS[best.design.kind]
    others = [kind for kind in height.kinds if kind.kind != best.design.kind]
    if not others:
        return f"Only {own}s were searched."
    (other,) = others
    name, found = ARRANGEMENTS[other.kind], f"This is a {own}"
    if best.design.num_planes == 1:
        found = f"One {TERMS.orbital_plane} does best here, which is the simplest {own}"
    if not other.is_finished:
        return f"{found}. Not every {name} was searched."
    if other.none_covers():
        return f"{found}. No {name} of those searched always keeps enough satellites above the horizon."
    if other.answer.best is None:
        return f"{found}. No {name} was found that always keeps enough satellites above the horizon."
    guaranteed = degrees(other.answer.best.min_elevation_deg)
    searched = "of those searched" if other.answer.has_proven_best else "that was found"
    return f"{found}. The best {name} {searched} guarantees {guaranteed}."


def about_the_lines(height: HeightResult) -> str:
    """Return what may be said of every line of the table of elevations against orbital planes."""
    if height.every_line_is_best:
        return f"Each line is the best of those searched with as many {TERMS.plane}s or fewer."
    if height.is_settled(height.best.design.num_planes):
        return (
            f"Each line is {TERMS.proven}, but not each to be the best of those searched with as many "
            f"{TERMS.plane}s or fewer: for some it is too close to call."
        )
    beyond = f" with more than {planes(height.planes_settled)}" if height.is_settled(1) else ""
    said = (
        f"Each line is {TERMS.proven}, but not everything{beyond} was searched, so there may be better ones."
    )
    if height.lines_in_doubt:
        said += f" With {planes(height.planes_settled)} or fewer, for some it is too close to call."
    return said


def fewer_planes(height: HeightResult, config: BestElevationConfig) -> list[str]:
    """Return what is proven of the numbers of orbital planes in the table and of fewer, where it is not one
    step above what the table says; a sentence each."""
    said = []
    if (fewer := height.limit_with_fewer_planes) is not None:
        number = f"{planes(fewer.num_planes)}{'' if fewer.num_planes == 1 else ' or fewer'}"
        none = f"With {number}, none of those searched"
        if height.none_covers(fewer.num_planes):
            said.append(f"{none} {_keeps_enough(config)}.")
        else:
            limit = degrees(fewer.elevation_deg)
            said.append(f"{none} guarantees {limit}. Whether one guarantees less is too close to call.")
    said += [
        f"With up to {planes(limit.num_planes)}, none of those searched guarantees "
        f"{degrees(limit.elevation_deg)}. {BETWEEN_IS_OPEN}"
        for limit in height.open_limits
        if limit.num_planes < height.best.design.num_planes  # `nothing_reaches` says it of all
    ]
    return said


def what_is_open(height: HeightResult, is_over: bool) -> list[str]:
    """Return how far the search has come at an orbit height, a sentence for each kind of constellation, also
    for one that is finished: while it runs, or with `is_over` because it was stopped."""
    return [_how_far(kind, is_over) for kind in height.kinds]


def _how_far(kind: KindResult, is_over: bool) -> str:
    name = ARRANGEMENTS[kind.kind]
    if kind.how_far == ONLY_BEGUN:
        return f"{name}s: only begun."
    if kind.how_far == NOT_BEGUN:
        return f"{name}s: {'not searched' if is_over else 'not begun yet'}."
    if kind.how_far == FINISHED:
        return f"No {name} of those searched {_does_not(kind)}."
    settled = kind.answer.planes_settled
    more = "More were not searched to the end." if is_over else "More are being searched."
    return f"No {name} of those searched with up to {planes(settled)} {_does_not(kind, settled)}. {more}"


def _does_not(kind: KindResult, num_planes: float = math.inf) -> str:
    """Return what none of a kind with up to so many planes does: an elevation, or nothing at all."""
    if kind.none_covers(num_planes):
        return "is enough"
    return f"guarantees {degrees(kind.answer.none_reaches_deg(num_planes))}"


def too_few(height: HeightResult, config: BestElevationConfig) -> str:
    """Return why there is no elevation to tell at an orbit height that was searched to its end."""
    if height.why_no_answer == NO_ORBIT_COMES_NEAR:
        return (
            f"No number of satellites is enough. No {one_searched(config, degrees='°')} has {TERMS.orbit}s "
            f"that come near enough to every {TERMS.latitude}."
        )
    none = _none(config, f"at most {satellites_in_words(config.num_sats)}")
    if height.why_no_answer == SOME_UNDECIDED:
        limit = degrees(height.none_reaches_deg())
        return f"Nothing was found, but some are too close to call. {none} guarantees {limit}."
    said = f"{none} {_keeps_enough(config)} at every place."
    fewest = height.fewest_at_horizon
    if fewest <= config.num_sats:
        return said
    needs = f"needs at least {satellites_in_words(fewest)}"
    return f"{said} For that, a {one_searched(config, degrees='°')} {needs}."


def heading_without_answer(search: BestElevationResult) -> str:
    """Return the heading of the page if nothing was found. That so many satellites are not enough is said
    only if no limit was set and everything was decided."""
    config = search.config
    if any(height.why_no_answer == SOME_UNDECIDED for height in search.heights):
        return f"No {TERMS.constellation} was found that is enough"
    if has_limits(config):
        return f"No {TERMS.constellation} of those searched is enough"
    return f"{satellites_in_words(config.num_sats)} {'is' if config.num_sats == 1 else 'are'} not enough"


def if_lower(rated: RatedDesign) -> str:
    """Return how much lower the elevation would be that a design guarantees, if all its satellites flew
    `LOWER_BY_m` lower. That is the size of what real orbits cost, and not a limit of it
    (`synthesis/smallest/lower_orbits.py`)."""
    lost_deg = rounded_loss(
        elevation_lost_deg(rated.design.orbit_height_km * 1e3, rated.min_elevation_deg), 2
    )
    reached = degrees(rated.min_elevation_deg)
    return (
        f"Real {TERMS.orbit}s rise and fall by some kilometres. If all satellites flew "
        f"{LOWER_BY_m / 1e3:g} km lower, the {reached} would be about {degrees(lost_deg)} less. {NOT_A_LIMIT}"
    )


def height_of(rated: RatedDesign, search: BestElevationResult) -> HeightResult:
    """Return the result of the orbit height of a design."""
    (height,) = [one for one in search.heights if one.orbit_height_km == rated.design.orbit_height_km]
    return height


def heights_open(search: BestElevationResult) -> str:
    """Return how many orbit heights a search that was stopped had finished."""
    num_all = len(set(search.config.orbit_height_values_km()))
    return f"{search.num_heights_finished} of {num_all} {TERMS.orbit_height}s were searched to their end."
