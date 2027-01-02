"""What a job is called in lists and above its result.

A title names the places, the minimum elevation or the number of satellites, whichever is given, how many
must be in view if it is more than one, the orbit height, and whatever else differs from the first page as it
opens. So two results with different answers have different titles.
"""

from walkersim.angle_text import full_angle
from walkersim.config import BestElevationConfig, SynthesisConfig
from walkersim.config.smallest_search import ZoneSearchConfig
from walkersim.plotting import plain_words
from walkersim.plotting.plain_words import TERMS
from walkersim.web.configuration_text import AnyConfig, configuration_of, satellites_needed
from walkersim.web.job_commands import DESIGN_OF_SEARCH
from walkersim.web.job_types import Job, JobRequest
from walkersim.web.latitude_bands import MOST_NAMES, names_in_words, served_in_words
from walkersim.web.wording import heights_in_words, length_in_words


def title_of(job: Job) -> str:
    """Return what a job is about, for example "Norway, minimum elevation 20°, orbit height 1000 km"."""
    request = job.request
    try:
        config = configuration_of(request.configuration)
    except (ValueError, ArithmeticError, TypeError):  # accepted by an older version of the program
        return names_in_words(request.places, MOST_NAMES) or f"A {request.kind} that cannot be read any more"
    given = (
        f"at most {plain_words.satellites_in_words(config.num_sats)}"
        if isinstance(config, BestElevationConfig)
        else f"{TERMS.minimum_elevation} {full_angle(config.min_elevation_deg)}°"
    )
    where = f"{_place_of(request, config)}, {given}"
    if (needed := satellites_needed(request)) > 1:
        where += f", {plain_words.at_least_in_view(needed)}"
    if request.kind in DESIGN_OF_SEARCH:
        heights_km = config.orbit_height_values_km()
        called = TERMS.orbit_height if len(set(heights_km)) == 1 else f"{TERMS.orbit_height}s"
        heights = f"{called} {heights_in_words(heights_km)}"
        return ", ".join([where, heights, *_what_else_differs(request, config)])
    if request.kind == "simulation":
        constellation = plain_words.constellation_in_words(config)
        moved = f", moved with {TERMS.sgp4}" if config.propagator == "sgp4" else ""
        return f"{where}: {length_in_words(config.duration_s)} with {constellation}{moved}"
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


def _place_of(request: JobRequest, config: AnyConfig) -> str:
    """Return the places, or the band if there are none. Where a title cannot name all places it has both, so
    that two long lists are told apart."""
    band = served_in_words(request.places, config.latitude_range_deg)
    if not request.places:
        return band[0].upper() + band[1:]
    names = names_in_words(request.places, MOST_NAMES)
    return names if names == names_in_words(request.places) else f"{names}, {band}"


def _what_else_differs(request: JobRequest, config: SynthesisConfig | ZoneSearchConfig) -> list[str]:
    """Return how a search differs from one that was asked for with the first questions only."""
    differences = [] if config.kind == "both" else [f"{plain_words.ARRANGEMENTS[config.kind]}s only"]
    if isinstance(config, SynthesisConfig):
        return [*differences, "grid search from a text"]
    if (most := config.max_num_planes) is not None:
        differences.append(f"up to {most} {TERMS.plane}{'' if most == 1 else 's'}")
    if getattr(config, "test_with_sgp4", False):
        differences.append(f"also with {TERMS.sgp4}")
    if config.has_inclination_limit:
        first, last = map(full_angle, config.inclination_range_deg)
        differences.append(f"{TERMS.inclination} {first}°" + ("" if first == last else f" to {last}°"))
    return differences
