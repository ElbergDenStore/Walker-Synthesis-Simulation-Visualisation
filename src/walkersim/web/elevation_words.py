"""What a search for the highest elevation has found, in words: for its result, and while it runs.

The numbers are those of the files that the search writes (`synthesis/best_elevation/result_files.py`). It
settles the constellations in the order of their number of orbital planes, so whatever comes later has more
planes and a higher elevation. The second side of an answer, that nothing guarantees a certain elevation, is
always the search's own number. The templates call all of this `found`.
"""

from walkersim.config import BestElevationConfig
from walkersim.plotting.plain_words import ARRANGEMENTS, TERMS, satellites_in_words
from walkersim.synthesis.best_elevation.result_files import BestElevationResult, HeightResult, KindResult
from walkersim.synthesis.best_elevation.search import RatedDesign, one_step_above
from walkersim.web.search_words import planes

TOO_CLOSE = "What lies between is too close to call."


def degrees(elevation_deg: float) -> str:
    """Return an elevation with the two decimals to which it is known: "20.40°"."""
    return f"{elevation_deg:.2f}°"


def in_the_sky(config: BestElevationConfig) -> str:
    """Return what the satellites guarantee, up to the number of degrees: "one of them always stands"."""
    needed = config.min_satellites_in_view
    return "one always stands" if needed == 1 else f"{needed} always stand"


def nothing_reaches(height: HeightResult, config: BestElevationConfig) -> str:
    """Return the second side of the answer: which elevation no constellation reaches. Only for a finished
    search."""
    limit_deg = height.none_reaches_deg()
    where = "" if config.max_num_planes is None else f" in up to {planes(config.max_num_planes)}"
    said = (
        f"With at most {config.num_sats}, no {TERMS.constellation} of the kinds searched{where} guarantees "
        f"{degrees(limit_deg)}."
    )
    return f"{said}{_doubt(height.best, limit_deg)}"


def _doubt(rated: RatedDesign, none_reaches_deg: float) -> str:
    is_tight = none_reaches_deg <= one_step_above(rated.min_elevation_deg)
    return "" if is_tight else f" {TOO_CLOSE}"


def with_all(height: HeightResult, config: BestElevationConfig) -> str:
    """Return what exactly the number of satellites asked for do, if the best constellation has fewer."""
    best = height.best
    if not height.is_finished or best.design.num_sats == config.num_sats:
        return ""
    fewer = f"The best one needs only {best.design.num_sats} of your {config.num_sats} satellites."
    if height.uses_all is None:
        return f"{fewer} Exactly {config.num_sats} cannot be arranged to keep enough of them in the sky."
    limit_deg = height.none_that_uses_all_reaches_deg
    compared = "do less well" if limit_deg <= best.min_elevation_deg else "do no better"
    all_of_them = height.uses_all.design
    return (
        f"{fewer} Exactly {config.num_sats} {compared}: they guarantee "
        f"{degrees(height.uses_all.min_elevation_deg)}, in {planes(all_of_them.num_planes)} of "
        f"{all_of_them.sats_per_plane}, and none of that many guarantees {degrees(limit_deg)}."
        f"{_doubt(height.uses_all, limit_deg)}"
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
    if other.answer.best is None:
        return f"{found}. No {name} always keeps enough satellites above the horizon."
    return f"{found}. The best {name} guarantees {degrees(other.answer.best.min_elevation_deg)}."


def fewer_planes(height: HeightResult, config: BestElevationConfig) -> list[str]:
    """Return what is proven of the numbers of orbital planes in the table and of fewer, where it is not one
    step above what the table says; a sentence each."""
    said, settled = [], height.planes_settled
    fewer = height.designs[0].design.num_planes - 1
    if fewer and (settled is None or fewer <= settled):
        limit_deg = height.none_reaches_deg(fewer)
        what = "a satellite" if config.min_satellites_in_view == 1 else "enough satellites"
        where = "above the horizon" if limit_deg == 0 else f"at {degrees(limit_deg)}"
        with_fewer = planes(1) if fewer == 1 else f"{planes(fewer)} or fewer"
        said.append(f"With {with_fewer}, nothing always keeps {what} {where}.")
    for rated in height.designs[:-1]:
        num_planes = rated.design.num_planes
        if settled is not None and num_planes > settled:
            break
        limit_deg = height.none_reaches_deg(num_planes)
        if doubt := _doubt(rated, limit_deg):
            said.append(f"With up to {planes(num_planes)}, nothing guarantees {degrees(limit_deg)}.{doubt}")
    return said


def what_is_open(height: HeightResult, is_over: bool) -> list[str]:
    """Return how far the search has come at an orbit height, a sentence for each kind of constellation:
    while it runs, or with `is_over` because it was stopped."""
    return [_how_far(kind, is_over) for kind in height.kinds]


def _how_far(kind: KindResult, is_over: bool) -> str:
    name, settled = ARRANGEMENTS[kind.kind], kind.answer.planes_settled
    if kind.is_finished:
        return f"No {name} guarantees {degrees(kind.answer.none_reaches_deg())}."
    if settled == 0:
        return f"{name}s: {'not searched' if is_over else 'not begun yet'}."
    limit_deg = kind.answer.none_reaches_deg(settled)
    known = (
        f"No {name} with up to {planes(settled)} "
        f"{'is enough' if limit_deg == 0 else f'guarantees {degrees(limit_deg)}'}."
    )
    return f"{known} {'More were not searched to the end.' if is_over else 'More are being searched.'}"


def too_few(height: HeightResult, config: BestElevationConfig) -> str:
    """Return why there is no elevation to tell at an orbit height that was searched to its end."""
    bounds = [kind.fewest_at_horizon for kind in height.kinds]
    if bounds == [None] * len(bounds):
        return (
            f"No number of satellites is enough: no {TERMS.orbit} that was searched comes near enough to "
            f"every {TERMS.latitude}."
        )
    needed = config.min_satellites_in_view
    said = (
        f"{satellites_in_words(config.num_sats)} cannot keep "
        f"{'a satellite' if needed == 1 else f'{needed} satellites'} above the horizon at every place and at "
        "all times."
    )
    fewest = min(bound for bound in bounds if bound is not None)
    if fewest > config.num_sats:
        return f"{said} That takes at least {fewest}."
    if (limit_deg := height.none_reaches_deg()) > 0:
        return (
            f"Nothing was found, and nothing guarantees {degrees(limit_deg)}. Whether less is possible is too "
            "close to call."
        )
    return f"{said} Every {TERMS.constellation} of that many or fewer was looked at."


def height_of(rated: RatedDesign, search: BestElevationResult) -> HeightResult:
    """Return the result of the orbit height of a design."""
    (height,) = [one for one in search.heights if one.orbit_height_km == rated.design.orbit_height_km]
    return height


def heights_open(search: BestElevationResult) -> str:
    """Return how many orbit heights a search that was stopped had finished."""
    num_all = len(set(search.config.orbit_height_values_km()))
    return f"{search.num_heights_finished} of {num_all} {TERMS.orbit_height}s were searched to their end."
