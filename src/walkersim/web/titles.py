"""What a job is called in lists and above its result.

A title names the places, the view of the sky and the height, and whatever else differs from the first page as
it opens. So two results with different answers have different titles.
"""

from walkersim.angle_text import full_angle
from walkersim.config import SimulationConfig, SynthesisConfig
from walkersim.plotting import plain_words
from walkersim.web.choices import VIEW_CHOICES
from walkersim.web.configuration_text import configuration_of
from walkersim.web.form import Answers, answers_from
from walkersim.web.job_types import Job, JobRequest
from walkersim.web.strips import MOST_NAMES, names_in_words, served_in_words
from walkersim.web.wording import heights_in_words


def title_of(job: Job) -> str:
    """Return what a job is about, for example "Norway, normal view (20°), 500 to 1200 km up"."""
    request = job.request
    try:
        config = configuration_of(request.configuration)
    except (ValueError, ArithmeticError, TypeError):  # accepted by an older version of the program
        return names_in_words(request.places, MOST_NAMES) or f"A {request.kind} that cannot be read any more"
    where = f"{_place_of(request, config)}, {view_in_words(config.min_elevation_deg)}"
    if request.kind == "search":
        heights = heights_in_words(config.orbit_height_values_km())
        return ", ".join([where, f"{heights} up", *_what_else_differs(request, config)])
    if request.kind == "simulation":
        return f"{where}: {_rings_of(config)} followed"
    if request.kind == "figures":
        return f"{where}: {_rings_of(config)}, figures for engineers"
    num_sats = request.design.num_planes * request.design.sats_per_plane
    height = f"{request.design.orbit_height_km:g} km up"
    if request.kind == "nearest_miss":
        return f"{where}, {height}: why not fewer than {num_sats} satellites?"
    rings = plain_words.rings_in_words(
        request.design.num_planes, request.design.sats_per_plane, full_angle(request.design.inclination_deg)
    )
    return f"{where}, {height}: the worst place for {rings}"


def _place_of(request: JobRequest, config: SynthesisConfig | SimulationConfig) -> str:
    """Return the places, or the strip if there are none. Where a title cannot name all places it has both, so
    that two long lists are told apart."""
    strip = served_in_words(request.places, config.latitude_range_deg)
    if not request.places:
        return strip[0].upper() + strip[1:]
    names = names_in_words(request.places, MOST_NAMES)
    return names if names == names_in_words(request.places) else f"{names}, {strip}"


def view_in_words(min_elevation_deg: float) -> str:
    """Return for example "normal view (20°)", or "at least 25° up" for an angle without a name."""
    for choice in VIEW_CHOICES:
        if choice.angle_deg == min_elevation_deg:
            return f"{choice.name.lower()} ({min_elevation_deg:g}°)"
    return f"at least {full_angle(min_elevation_deg)}° up"


def _rings_of(config: SimulationConfig) -> str:
    rings = plain_words.constellation_in_words(config)
    return rings[0].lower() + rings[1:]


def _what_else_differs(request: JobRequest, config: SynthesisConfig) -> list[str]:
    """Return how a search differs from one that was asked for with the first questions only."""
    differences = (
        [] if request.second_configuration else [f"{plain_words.ARRANGEMENTS[config.kind].lower()} only"]
    )
    answers = answers_from(config, request.places)
    if answers is None:
        return [*differences, "from a text"]
    usual = Answers()
    if answers.most_rings != usual.most_rings:
        differences.append(f"up to {answers.most_rings} rings")
    if answers.most_per_ring != usual.most_per_ring:
        differences.append(f"up to {answers.most_per_ring} in a ring")
    if _tilts_in_words(answers) != _tilts_in_words(usual):
        differences.append(_tilts_in_words(answers))
    return differences


def _tilts_in_words(answers: Answers) -> str:
    first, last = full_angle(answers.first_tilt_deg), full_angle(answers.last_tilt_deg)
    if answers.num_tilts == 1:
        return f"tilted {first}°"
    return f"{answers.num_tilts} tilts from {first}° to {last}°"
