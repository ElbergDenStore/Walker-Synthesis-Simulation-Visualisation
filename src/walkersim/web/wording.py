"""Numbers in words, for people who do not work with satellites."""

import tomllib
from functools import lru_cache

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config import SimulationConfig, SynthesisConfig
from walkersim.config.toml_files import config_from_table
from walkersim.plotting.stated_search import StatedDesign
from walkersim.web.job_types import Job


@lru_cache(maxsize=256)
def configuration_of(text: str) -> SynthesisConfig | SimulationConfig:
    """Return the configuration of a job, which was checked when it was asked for."""
    return config_from_table(tomllib.loads(text))


def latitude_in_words(latitude_deg: float) -> str:
    """Return for example "34.8° south", "the equator" or "the North Pole"."""
    # A round number as it is; an edge such as 54°35', which has no short decimal number, in minutes.
    size = full_angle(abs(latitude_deg))
    size = f"{size}°" if len(size.partition(".")[2]) <= 2 else latitude_text(abs(latitude_deg))
    names = {0: "the equator", 90: "the North Pole", -90: "the South Pole"}
    side = "north" if latitude_deg > 0 else "south"
    return names.get(latitude_deg, f"{size} {side}")


def band_in_words(latitude_range_deg: tuple[float, float]) -> str:
    """Return for example "from 59.8° north to 83.6° north"."""
    south, north = map(latitude_in_words, latitude_range_deg)
    return f"from {south} to {north}"


def heights_in_words(heights_km: list[float]) -> str:
    """Return for example "1000 km" or "500 to 1200 km"."""
    lowest, highest = min(heights_km), max(heights_km)
    return f"{lowest:g} km" if lowest == highest else f"{lowest:g} to {highest:g} km"


def rings_in_words(design: StatedDesign) -> str:
    """Return for example "4 rings of 14 satellites, tilted 76.91° against the equator"."""
    rings = "1 ring" if design.num_planes == 1 else f"{design.num_planes} rings"
    satellites = "1 satellite" if design.sats_per_plane == 1 else f"{design.sats_per_plane} satellites"
    if float(design.inclination_deg) == 90:
        return f"{rings} of {satellites}, passing over the poles"
    if float(design.inclination_deg) == 0:
        return f"{rings} of {satellites}, above the equator"
    return f"{rings} of {satellites}, tilted {design.inclination_deg}° against the equator"


def duration_in_words(duration_s: float) -> str:
    """Return a time that is only roughly known: "less than a minute", "about 5 minutes"."""
    if duration_s < 50:
        return "less than a minute"
    minutes = round(duration_s / 60)
    if minutes < 90:
        return "about a minute" if minutes == 1 else f"about {minutes} minutes"
    return f"about {duration_s / 3600:.0f} hours"


def clock_in_words(duration_s: float) -> str:
    """Return a measured time: "42 seconds" or "3 min 5 s"."""
    minutes, seconds = divmod(int(duration_s), 60)
    return f"{minutes} min {seconds} s" if minutes else f"{seconds} second{'' if seconds == 1 else 's'}"


def title_of(job: Job) -> str:
    """Return what a job is about, in a few words."""
    request = job.request
    try:
        config = configuration_of(request.configuration)
    except (ValueError, ArithmeticError, TypeError):  # accepted by an older version of the program
        return request.place or f"A {request.kind} that cannot be read any more"
    where = request.place or f"Latitudes {band_in_words(config.latitude_range_deg)}"
    if request.kind == "search":
        rings = ", rings over the poles" if config.kind == "star" else ""
        return f"{where}, {heights_in_words(config.orbit_height_values_km())} up{rings}"
    if request.kind == "simulation":
        orbit = config.constellation
        return f"{where}: a simulation of {orbit.num_sats} satellites at {orbit.orbit_height_m / 1e3:g} km"
    num_sats = request.design.num_planes * request.design.sats_per_plane
    return f"{where}: the worst place for {num_sats} satellites at {request.design.orbit_height_km:g} km"
