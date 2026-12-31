"""What a job is called in lists and above its result.

A title names the places, the minimum elevation, the number of satellites that must be in view if it is more
than one, the orbit height, and whatever else differs from the
first page as it opens. So two results with different answers have different titles.
"""

from walkersim.angle_text import full_angle
from walkersim.config import SimulationConfig, SynthesisConfig
from walkersim.plotting import plain_words
from walkersim.plotting.plain_words import TERMS
from walkersim.web.configuration_text import configuration_of, satellites_needed
from walkersim.web.form import Answers, answers_from
from walkersim.web.job_types import Job, JobRequest
from walkersim.web.latitude_bands import MOST_NAMES, names_in_words, served_in_words
from walkersim.web.wording import heights_in_words


def title_of(job: Job) -> str:
    """Return what a job is about, for example "Norway, minimum elevation 20°, orbit height 1000 km"."""
    request = job.request
    try:
        config = configuration_of(request.configuration)
    except (ValueError, ArithmeticError, TypeError):  # accepted by an older version of the program
        return names_in_words(request.places, MOST_NAMES) or f"A {request.kind} that cannot be read any more"
    where = f"{_place_of(request, config)}, {TERMS.minimum_elevation} {full_angle(config.min_elevation_deg)}°"
    if (needed := satellites_needed(request)) > 1:
        where += f", {plain_words.at_least_in_view(needed)}"
    if request.kind == "search":
        heights_km = config.orbit_height_values_km()
        called = TERMS.orbit_height if len(set(heights_km)) == 1 else f"{TERMS.orbit_height}s"
        heights = f"{called} {heights_in_words(heights_km)}"
        return ", ".join([where, heights, *_what_else_differs(request, config)])
    if request.kind == "simulation":
        return f"{where}: {plain_words.constellation_in_words(config)} followed"
    if request.kind == "figures":
        return f"{where}: {plain_words.constellation_in_words(config)}, figures for engineers"
    num_sats = request.design.num_planes * request.design.sats_per_plane
    height = f"{TERMS.orbit_height} {request.design.orbit_height_km:g} km"
    if request.kind == "nearest_miss":
        return f"{where}, {height}: why not fewer than {num_sats} satellites?"
    planes = plain_words.planes_in_words(
        request.design.num_planes, request.design.sats_per_plane, full_angle(request.design.inclination_deg)
    )
    return f"{where}, {height}: the worst place for {planes}"


def _place_of(request: JobRequest, config: SynthesisConfig | SimulationConfig) -> str:
    """Return the places, or the band if there are none. Where a title cannot name all places it has both, so
    that two long lists are told apart."""
    band = served_in_words(request.places, config.latitude_range_deg)
    if not request.places:
        return band[0].upper() + band[1:]
    names = names_in_words(request.places, MOST_NAMES)
    return names if names == names_in_words(request.places) else f"{names}, {band}"


def _what_else_differs(request: JobRequest, config: SynthesisConfig) -> list[str]:
    """Return how a search differs from one that was asked for with the first questions only."""
    differences = [] if request.second_configuration else [f"{plain_words.ARRANGEMENTS[config.kind]}s only"]
    answers = answers_from(config, request.places)
    if answers is None:
        return [*differences, "from a text"]
    usual = Answers()
    if answers.most_rings != usual.most_rings:
        differences.append(f"up to {answers.most_rings} {TERMS.plane}s")
    if answers.most_per_ring != usual.most_per_ring:
        differences.append(f"up to {answers.most_per_ring} in a {TERMS.plane}")
    if _inclinations_in_words(answers) != _inclinations_in_words(usual):
        differences.append(_inclinations_in_words(answers))
    return differences


def _inclinations_in_words(answers: Answers) -> str:
    first, last = full_angle(answers.first_tilt_deg), full_angle(answers.last_tilt_deg)
    if answers.num_tilts == 1:
        return f"{TERMS.inclination} {first}°"
    return f"{answers.num_tilts} {TERMS.inclination}s from {first}° to {last}°"
