"""What `walkersim synthesize best-elevation` prints: the question, the answer, and what fewer planes cost."""

import math

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config.smallest_search import BestElevationConfig
from walkersim.synthesis.best_elevation.search import RatedDesign
from walkersim.synthesis.best_elevation.search_result import (
    FINISHED,
    NO_ORBIT_COMES_NEAR,
    NOT_BEGUN,
    ONLY_BEGUN,
    SOME_UNDECIDED,
    STOPPED,
    BestElevationResult,
    HeightResult,
    KindResult,
)
from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.smallest.lower_orbits import (
    NOT_A_LIMIT,
    LOWER_BY_m,
    elevation_lost_deg,
    rounded_loss,
)
from walkersim.synthesis.smallest.meaning import beyond_the_limits
from walkersim.synthesis.smallest.report import family_in_words
from walkersim.synthesis.smallest.those_searched import NAMES, has_limits, one_searched, only_these

HEADS = (
    "Elevation  Satellites  Planes x each  Kind   Phasing  Inclination  Planes apart",
    "(degrees)                                               (degrees)     (degrees)",
)

BETWEEN_IS_OPEN = (
    "What lies between is open: some constellations are too close to call there, and those that came after "
    "them were not asked about it."
)
"""Said where the two sides of an answer are more than a step apart; the website says it too. `search.py`,
"Undecided questions", has the reason."""


def question(config: BestElevationConfig) -> str:
    """Return what is asked, and among which constellations the answer is the best."""
    south, north = (latitude_text(latitude_deg) for latitude_deg in config.latitude_range_deg)
    return (
        f"How high above the horizon can {count_text(config.num_sats, 'satellite')} always keep "
        f"{_needed(config)}, at every place\nfrom {south} to {north}?\n"
        f"Searched, with at most {count_text(config.num_sats, 'satellite')}:\n"
        f"  {family_in_words(config)}."
    )


def _needed(config: BestElevationConfig) -> str:
    number = config.min_satellites_in_view
    return "one of them" if number == 1 else f"at least {number} of them"


def answer(config: BestElevationConfig, height: HeightResult) -> str:
    """Return both sides of the answer at one orbit height: what the best design does, and that none of those
    searched does more."""
    at_height = f"{height.orbit_height_km:g} km"
    if height.best is None:
        return f"{at_height}: {_no_answer(config, height)}"
    best = height.best
    lines = [
        f"{at_height}: {_elevation(best)} degrees, with {count_text(best.design.num_sats, 'satellite')}. "
        f"Every place always has {_in_view(config)} at least that high.",
        f"  {_in_words(best)}.",
    ]
    if not height.is_answered:
        opening = "  The search was stopped, so a higher elevation may be possible."
        return "\n".join([*lines, opening, *_what_is_open(config, height)])
    doubt = "" if height.has_proven_best else f" {BETWEEN_IS_OPEN}"
    lines.append(f"  No {one_searched(config)} reaches {height.none_reaches_deg():.2f} degrees.{doubt}")
    if best.design.num_sats < config.num_sats:
        lines.append(f"  {_with_all(config, height)}")
    return "\n".join(lines)


def _what_is_open(config: BestElevationConfig, height: HeightResult) -> list[str]:
    """Return how far the search of each kind has come, if it was stopped."""
    *others, last = [f"  - {_how_far(config, kind)}" for kind in height.kinds]
    opening = [f"  {only_these(config)}"] if has_limits(config) else []
    return [*opening, *(f"{line};" for line in others), f"{last}."]


def _how_far(config: BestElevationConfig, kind: KindResult) -> str:
    name = NAMES[kind.kind]
    if kind.how_far == NOT_BEGUN:
        return f"{name}s were not searched"
    if kind.how_far == ONLY_BEGUN:
        return f"{name}s were only begun"
    if kind.how_far == FINISHED:
        return f"no {name} of those searched {_does_not(config, kind)}"
    settled = kind.answer.planes_settled
    return (
        f"no {name} of those searched with up to {count_text(settled, 'plane')} "
        f"{_does_not(config, kind, settled)}, and more planes were not settled"
    )


def _does_not(config: BestElevationConfig, kind: KindResult, num_planes: float = math.inf) -> str:
    """Return what none of a kind with up to so many planes does: an elevation, or nothing at all."""
    if kind.none_covers(num_planes):
        return f"keeps {_in_view(config)} above the horizon"
    return f"reaches {kind.answer.none_reaches_deg(num_planes):.2f} degrees"


def _elevation(rated: RatedDesign) -> str:
    return f"{rated.min_elevation_deg:.2f}"


def _in_view(config: BestElevationConfig) -> str:
    number = config.min_satellites_in_view
    return "a satellite" if number == 1 else f"{number} satellites"


def _in_words(rated: RatedDesign) -> str:
    design = rated.design
    return (
        f"{NAMES[design.kind]} {design.walker_notation}: {count_text(design.num_planes, 'plane')} of "
        f"{design.sats_per_plane}, at {design.angles_in_words}"
    )


def _with_all(config: BestElevationConfig, height: HeightResult) -> str:
    """Return what exactly the number of satellites asked for does, if the best design has fewer."""
    exactly = f"exactly {count_text(config.num_sats, 'satellite')}"
    if not height.is_finished:
        return f"The search was stopped before it was known what {exactly} can do."
    none_reaches_deg = height.none_with_all_reaches_deg
    if height.none_with_all_covers:
        return f"No {one_searched(config, exactly)} keeps {_in_view(config)} above the horizon everywhere."
    if height.uses_all is None:
        return (
            f"With {exactly}, none was found that keeps {_in_view(config)} above the horizon everywhere, but "
            f"that could not be decided for all.\n"
            f"  No {one_searched(config, exactly)} reaches {none_reaches_deg:.2f} degrees."
        )
    doubt = "" if height.has_proven_best_of_all_satellites else f" {BETWEEN_IS_OPEN}"
    best = f"the best {'that was found' if doubt else 'of those searched'}"
    return (
        f"With {exactly}, {best} reaches {_elevation(height.uses_all)} degrees, "
        f"{compared_with_best(height)}.\n"
        f"  {_in_words(height.uses_all)}.\n"
        f"  No {one_searched(config, exactly)} reaches {none_reaches_deg:.2f} degrees.{doubt}"
    )


def compared_with_best(height: HeightResult) -> str:
    """Return how the best design with all satellites compares with the best one with at most so many.

    It can be the better one only if something was undecided. The search for at most so many then goes on at a
    higher elevation and is not asked about those between, and the search for exactly so many, which begins
    lower, can meet one of them.
    """
    best_deg, all_deg = height.best.min_elevation_deg, height.uses_all.min_elevation_deg
    return (
        "which is less" if all_deg < best_deg else "which is as much" if all_deg == best_deg else "even more"
    )


def _no_answer(config: BestElevationConfig, height: HeightResult) -> str:
    """Return why there is no elevation to tell."""
    if height.why_no_answer == STOPPED:
        opening = "no design was found before the search was stopped."
        return "\n".join([opening, *_what_is_open(config, height)])
    if height.why_no_answer == NO_ORBIT_COMES_NEAR:
        return (
            f"no number of satellites is enough. No {one_searched(config)} has orbits that come near "
            "enough to every latitude."
        )
    at_most = f"at most {count_text(config.num_sats, 'satellite')}"
    subject = f"No {one_searched(config, at_most)}"
    if height.why_no_answer == SOME_UNDECIDED:
        return (
            f"no design was found, and some could not be decided. {subject} reaches "
            f"{height.none_reaches_deg():.2f} degrees."
        )
    text = f"{subject} keeps {_in_view(config)} above the horizon at every place and all times."
    fewest = height.fewest_at_horizon
    if fewest <= config.num_sats:
        return text
    return f"{text} For that, a {one_searched(config)} needs at least {count_text(fewest, 'satellite')}."


def tables(search: BestElevationResult) -> str:
    """Return what fewer planes cost, at one orbit height after the other."""
    return "\n\n".join(_table(search.config, height) for height in search.heights if height.designs)


def _table(config: BestElevationConfig, height: HeightResult) -> str:
    lines = [
        f"What fewer planes cost at {height.orbit_height_km:g} km, with at most "
        f"{count_text(config.num_sats, 'satellite')}:",
        "",
        *(f"  {heads}" for heads in HEADS),
        *(f"  {_columns(rated)}" for rated in reversed(height.designs)),
    ]
    if (fewer := height.limit_with_fewer_planes) is not None:
        planes = "1 plane" if fewer.num_planes == 1 else f"{fewer.num_planes} planes or fewer"
        said = f"With {planes}, none of those searched "
        if height.none_covers(fewer.num_planes):
            said += f"keeps {_in_view(config)} above the horizon everywhere."
        else:
            said += f"reaches {fewer.elevation_deg:.2f} degrees. Whether one does less could not be decided."
        lines += ["", said]
    lines += [
        f"With up to {count_text(limit.num_planes, 'plane')}, none of those searched reaches "
        f"{limit.elevation_deg:.2f} degrees. {BETWEEN_IS_OPEN}"
        for limit in height.open_limits
    ]
    return "\n".join(lines)


def _columns(rated: RatedDesign) -> str:
    design, is_star = rated.design, rated.design.kind == "star"
    has_spacing = is_star and design.num_planes > 1
    spacing = full_angle(design.plane_spacing_deg) if has_spacing else "-"
    return (
        f"{_elevation(rated):>9}  {design.num_sats:>10}  "
        f"{f'{design.num_planes} x {design.sats_per_plane}':>13}  {design.kind.capitalize():5}  "
        f"{'half' if is_star else f'{design.phasing:g}':>7}  {full_angle(design.inclination_deg):>11}  "
        f"{spacing:>12}"
    )


def meaning(search: BestElevationResult) -> str:
    """Return what is proven of the lines of the table, and what it does not say."""
    if search.best is None:
        return ""
    config, best = search.config, search.best
    lost_deg = rounded_loss(elevation_lost_deg(best.design.orbit_height_km * 1e3, best.min_elevation_deg), 2)
    sentences = [
        "Every line is proven, for circular two-body orbits, all places of the region and all time: the "
        "design keeps\nthis elevation with exactly the angles printed, and none searched with as few planes "
        "keeps 0.01 degrees more,\nunless it says so above.",
        f"Real orbits rise and fall by some km. If all satellites flew {LOWER_BY_m / 1e3:g} km lower, the "
        f"{_elevation(best)} degrees from {best.design.orbit_height_km:g} km\nwould be about {lost_deg:.2f} "
        f"less. {NOT_A_LIMIT}\nFewer satellites may reach almost the same: walkersim synthesize numerical "
        "finds the fewest for an\nelevation.",
    ]
    if not search.is_answered:
        sentences.append(
            "The search was stopped. Of numbers of planes that were not settled, only the first of the two "
            "is proven.\nThe same command goes on from here."
        )
    elif not search.is_finished:
        sentences.append(
            "The search was stopped when only the best with exactly "
            f"{count_text(config.num_sats, 'satellite')} was still open.\nThe same command goes on from here."
        )
    if config.max_num_planes is not None or config.has_inclination_limit:
        sentences.append(f"{beyond_the_limits(config)}, a higher elevation may be possible.")
    return "\n".join(sentences)
