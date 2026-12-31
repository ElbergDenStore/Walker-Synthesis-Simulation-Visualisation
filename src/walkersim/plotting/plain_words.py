"""The words of the figures for people who do not work with satellites.

Some figure commands have the option `--plain`: the same picture, with the titles and legends below in place
of the names and symbols of the trade. The website shows these to everybody (docs/server.md). What a figure
looks like is decided in one place, whatever its words are; only its text comes from here.
"""

from walkersim.angle_text import full_angle
from walkersim.config import SimulationConfig

ARRANGEMENTS = {"delta": "Tilted rings", "star": "Rings over the poles"}
"""The two ways to arrange the rings: a Walker Delta and a Walker Star."""

LEGEND = {
    "Orbit": "Path of the satellites",
    "Footprint": "Reach of a satellite",
    "Region Limit": "Edge of the strip",
    "Covered": "Has a satellite",
    "Not Covered": "Has no satellite",
}
"""Of the 3D view, by the names that engineers read. What is not here has the same name for everybody."""


def rings_in_words(kind: str, num_planes: int, sats_per_plane: int, inclination: str) -> str:
    """Return for example "4 rings of 14 satellites, tilted 76.91°". `inclination` is in degrees, as text."""
    if float(inclination) == 0:  # all rings are the same one then
        return f"one ring of {num_planes * sats_per_plane} satellites above the equator"
    rings = "1 ring" if num_planes == 1 else f"{num_planes} rings"
    satellites = "1 satellite" if sats_per_plane == 1 else f"{sats_per_plane} satellites"
    if kind == "star" and float(inclination) == 90:
        return f"{rings} of {satellites} over the poles"
    return f"{rings} of {satellites}, tilted {inclination}°"


def constellation_in_words(config: SimulationConfig) -> str:
    """Return for example "4 rings of 14 satellites, tilted 76.91°, 1000 km up"."""
    orbit = config.constellation
    rings = rings_in_words(
        orbit.kind, orbit.num_planes, orbit.sats_per_plane, full_angle(orbit.inclination_deg)
    )
    return f"{rings[0].upper()}{rings[1:]}, {orbit.orbit_height_m / 1e3:g} km up"
