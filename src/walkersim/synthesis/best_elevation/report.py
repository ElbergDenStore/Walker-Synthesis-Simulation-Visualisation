"""What `walkersim synthesize best-elevation` prints: the question, the answer, and what fewer planes cost."""

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config.smallest_search import BestElevationConfig
from walkersim.synthesis.best_elevation.result_files import BestElevationResult, HeightResult
from walkersim.synthesis.best_elevation.search import RatedDesign, one_step_above
from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.smallest.report import NAMES, family_in_words

HEADS = (
    "Elevation  Satellites  Planes x each  Kind   Phasing  Inclination  Planes apart",
    "(degrees)                                               (degrees)     (degrees)",
)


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
    """Return both sides of the answer at one orbit height: what the best design does, and that none does
    more."""
    at_height = f"{height.orbit_height_km:g} km"
    if height.best is None:
        return f"{at_height}: {_no_answer(config, height)}"
    best = height.best
    lines = [
        f"{at_height}: {_elevation(best)} degrees, with {count_text(best.design.num_sats, 'satellite')}. "
        f"Every place always has {_in_view(config)} at least that high.",
        f"  {_in_words(best)}.",
    ]
    if not height.is_finished:
        return "\n".join([*lines, *_what_is_open(height)])
    lines.append(
        f"  No constellation of those searched reaches {height.none_reaches_deg():.2f} degrees."
        f"{_doubt(best, height.none_reaches_deg())}"
    )
    if best.design.num_sats < config.num_sats:
        lines.append(f"  {_with_all(config, height)}")
    return "\n".join(lines)


def _what_is_open(height: HeightResult) -> list[str]:
    """Return how far the search of each kind has come, if it was stopped."""
    lines = ["  The search was stopped, so a higher elevation may be possible:"]
    for kind in height.kinds:
        settled, name = kind.answer.planes_settled, NAMES[kind.kind]
        if kind.is_finished:
            lines.append(f"  - no {name} reaches {kind.answer.none_reaches_deg():.2f} degrees;")
        elif settled == 0:
            lines.append(f"  - {name}s were not searched;")
        else:
            limit_deg = kind.answer.none_reaches_deg(settled)
            reaches = "stays above the horizon"
            if limit_deg > 0:
                reaches = f"reaches {limit_deg:.2f} degrees"
            lines.append(
                f"  - no {name} with up to {count_text(settled, 'plane')} {reaches}, and more planes were "
                "not settled;"
            )
    return [*lines[:-1], f"{lines[-1][:-1]}."]


def _doubt(rated: RatedDesign, none_reaches_deg: float) -> str:
    """Return a sentence if the two sides of an answer are more than one step apart."""
    is_tight = none_reaches_deg <= one_step_above(rated.min_elevation_deg)
    return "" if is_tight else " What lies between could not be decided."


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
    """Return what exactly the number of satellites asked for does, which is no more."""
    if height.uses_all is None:
        return (
            f"Exactly {config.num_sats} satellites cannot be arranged to keep {_in_view(config)} above the "
            "horizon everywhere."
        )
    none_reaches_deg = height.none_that_uses_all_reaches_deg
    compared = "less" if none_reaches_deg <= height.best.min_elevation_deg else "no better"
    return (
        f"Exactly {config.num_sats} satellites do {compared}: {_elevation(height.uses_all)} degrees. None of "
        f"that many reaches {none_reaches_deg:.2f}.{_doubt(height.uses_all, none_reaches_deg)}\n"
        f"  {_in_words(height.uses_all)}."
    )


def _no_answer(config: BestElevationConfig, height: HeightResult) -> str:
    """Return why there is no elevation to tell."""
    if not height.is_finished:
        return "\n".join(["no design was found.", *_what_is_open(height)])
    bounds = [kind.fewest_at_horizon for kind in height.kinds]
    if bounds == [None] * len(bounds):
        return "no number of satellites is enough: no orbit searched comes near enough to every latitude."
    text = (
        f"{count_text(config.num_sats, 'satellite')} cannot keep {_in_view(config)} above the horizon "
        "at every place and all times."
    )
    fewest = min(bound for bound in bounds if bound is not None)
    if fewest > config.num_sats:
        return f"{text} That takes at least {fewest}, if not more."
    if height.none_reaches_deg() > 0:
        limit_deg = height.none_reaches_deg()
        return f"no design was found. None reaches {limit_deg:.2f} degrees; lower ones could not be decided."
    return text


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
    settled = height.planes_settled
    if fewer and (settled is None or fewer <= settled):
        planes = "1 plane" if fewer == 1 else f"{fewer} planes or fewer"
        limit_deg = height.none_reaches_deg(fewer)
        where = "above the horizon" if limit_deg == 0 else f"at {limit_deg:.2f} degrees"
        lines += ["", f"With {planes}, none keeps {_in_view(config)} {where} everywhere."]
    for rated in height.designs:
        if settled is not None and rated.design.num_planes > settled:
            continue
        none_reaches_deg = height.none_reaches_deg(rated.design.num_planes)
        if none_reaches_deg > one_step_above(rated.min_elevation_deg):
            lines.append(
                f"With up to {count_text(rated.design.num_planes, 'plane')}, none reaches "
                f"{none_reaches_deg:.2f} degrees. What lies between could not be decided."
            )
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
    config = search.config
    sentences = [
        "Every line is proven, for circular two-body orbits, all places of the region and all time: the "
        "design keeps\nthis elevation with exactly the angles printed, and none searched with as few planes "
        "keeps 0.01 degrees more,\nunless it says so above.",
        "Real orbits rise and fall by some km, which can take 0.1 to 0.3 degrees off. Fewer satellites may "
        "reach almost\nthe same: walkersim synthesize numerical finds the fewest for an elevation.",
    ]
    if not search.is_finished:
        sentences.append(
            "The search was stopped. Of numbers of planes that were not settled, only the first of the two "
            "is proven.\nThe same command goes on from here."
        )
    if config.max_num_planes is not None:
        limit = count_text(config.max_num_planes, "plane")
        sentences.append(f"With more than the {limit} that you allowed, a higher elevation may be possible.")
    return "\n".join(sentences)
