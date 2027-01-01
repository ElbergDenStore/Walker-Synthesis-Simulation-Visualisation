"""What `walkersim synthesize best-elevation` prints: the question, the answer, and what fewer planes cost."""

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config.smallest_search import BestElevationConfig
from walkersim.synthesis.best_elevation.result_files import BestElevationResult, HeightResult
from walkersim.synthesis.best_elevation.search import RatedDesign, one_step_above
from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.smallest.lower_orbits import LOWER_BY_m, elevation_lost_deg
from walkersim.synthesis.smallest.report import NAMES, beyond_the_limits, family_in_words
from walkersim.synthesis.smallest.those_searched import has_limits, one_searched, only_these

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
        f"  {family_in_words(config.at_elevation(0.0))}."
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
    none_reaches_deg = height.none_reaches_deg()
    lines.append(
        f"  No {one_searched(config)} reaches {none_reaches_deg:.2f} degrees.{_doubt(best, none_reaches_deg)}"
    )
    if best.design.num_sats < config.num_sats:
        lines.append(f"  {_with_all(config, height)}")
    return "\n".join(lines)


def _what_is_open(config: BestElevationConfig, height: HeightResult) -> list[str]:
    """Return how far the search of each kind has come, if it was stopped."""
    lines = []
    for kind in height.kinds:
        settled, name = kind.answer.planes_settled, NAMES[kind.kind]
        if kind.is_finished:
            lines.append(
                f"  - no {name} of those searched reaches {kind.answer.none_reaches_deg():.2f} degrees;"
            )
        elif settled == 0:
            lines.append(f"  - {name}s were not searched;")
        else:
            limit_deg = kind.answer.none_reaches_deg(settled)
            reaches = "stays above the horizon"
            if limit_deg > 0:
                reaches = f"reaches {limit_deg:.2f} degrees"
            lines.append(
                f"  - no {name} of those searched with up to {count_text(settled, 'plane')} {reaches}, and "
                "more planes were not settled;"
            )
    opening = [f"  {only_these(config)}"] if has_limits(config) else []
    return [*opening, *lines[:-1], f"{lines[-1][:-1]}."]


def _doubt(rated: RatedDesign, none_reaches_deg: float) -> str:
    """Return a sentence if the two sides of an answer are more than one step apart."""
    is_tight = none_reaches_deg <= one_step_above(rated.min_elevation_deg)
    return "" if is_tight else f" {BETWEEN_IS_OPEN}"


def _elevation(rated: RatedDesign) -> str:
    return f"{rated.min_elevation_deg:.2f}"


def _in_view(config: BestElevationConfig) -> str:
    number = config.min_satellites_in_view
    return "a satellite" if number == 1 else f"{number} satellites"


def _in_words(rated: RatedDesign) -> str:
    design = rated.design
    return (
        f"{NAMES[design.kind]} {design.walker_notation}: {count_text(design.num_planes, 'plane')} of "
        f"{design.sats_per_plane}, at {design.angles}"
    )


def _with_all(config: BestElevationConfig, height: HeightResult) -> str:
    """Return what exactly the number of satellites asked for does, if the best design has fewer."""
    exactly = f"exactly {count_text(config.num_sats, 'satellite')}"
    if not height.is_finished:
        return f"The search was stopped before it was known what {exactly} can do."
    none_reaches_deg = height.none_that_uses_all_reaches_deg
    if height.uses_all is None and none_reaches_deg == 0:
        return f"No {one_searched(config, exactly)} keeps {_in_view(config)} above the horizon everywhere."
    if height.uses_all is None:
        return (
            f"With {exactly}, none was found that keeps {_in_view(config)} above the horizon everywhere, but "
            f"that could not be decided for all.\n"
            f"  No {one_searched(config, exactly)} reaches {none_reaches_deg:.2f} degrees."
        )
    return (
        f"With {exactly}, the best of those searched reaches {_elevation(height.uses_all)} degrees, "
        f"{compared_with_best(height)}.\n"
        f"  {_in_words(height.uses_all)}.\n"
        f"  No {one_searched(config, exactly)} reaches {none_reaches_deg:.2f} degrees."
        f"{_doubt(height.uses_all, none_reaches_deg)}"
    )


def compared_with_best(height: HeightResult) -> str:
    """Return how the best design with all satellites compares with the best one with at most so many."""
    best_deg, all_deg = height.best.min_elevation_deg, height.uses_all.min_elevation_deg
    return (
        "which is less" if all_deg < best_deg else "which is as much" if all_deg == best_deg else "even more"
    )


def _no_answer(config: BestElevationConfig, height: HeightResult) -> str:
    """Return why there is no elevation to tell."""
    if not height.is_answered:
        opening = "no design was found before the search was stopped."
        return "\n".join([opening, *_what_is_open(config, height)])
    bounds = [kind.fewest_at_horizon for kind in height.kinds]
    if bounds == [None] * len(bounds):
        return (
            f"no number of satellites is enough. No {one_searched(config)} has orbits that come near "
            "enough to every latitude."
        )
    at_most = f"at most {count_text(config.num_sats, 'satellite')}"
    subject = f"No {one_searched(config, at_most)}"
    if (limit_deg := height.none_reaches_deg()) > 0:
        return (
            f"no design was found, and some could not be decided. {subject} reaches {limit_deg:.2f} degrees."
        )
    text = f"{subject} keeps {_in_view(config)} above the horizon at every place and all times."
    fewest = min(bound for bound in bounds if bound is not None)
    return f"{text} That takes at least {fewest}, if not more." if fewest > config.num_sats else text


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
    fewer = height.designs[0].design.num_planes - 1
    if fewer and height.is_settled(fewer):
        planes = "1 plane" if fewer == 1 else f"{fewer} planes or fewer"
        limit_deg = height.none_reaches_deg(fewer)
        said = f"With {planes}, none of those searched "
        if limit_deg == 0:
            said += f"keeps {_in_view(config)} above the horizon everywhere."
        else:
            said += f"reaches {limit_deg:.2f} degrees. Whether one does less could not be decided."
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
    lost_deg = elevation_lost_deg(best.design.orbit_height_km * 1e3, best.min_elevation_deg)
    sentences = [
        "Every line is proven, for circular two-body orbits, all places of the region and all time: the "
        "design keeps\nthis elevation with exactly the angles printed, and none searched with as few planes "
        "keeps 0.01 degrees more,\nunless it says so above.",
        f"Real orbits rise and fall by some km. If all satellites flew {LOWER_BY_m / 1e3:g} km lower, the "
        f"{_elevation(best)} degrees from {best.design.orbit_height_km:g} km\nwould be about {lost_deg:.2f} "
        "less. Fewer satellites may reach almost the same: walkersim synthesize numerical\nfinds the fewest "
        "for an elevation.",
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
