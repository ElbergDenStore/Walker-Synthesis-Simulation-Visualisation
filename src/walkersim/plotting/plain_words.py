"""The words of the field that the website and its pictures use, each in one place.

Whoever learns "inclination" here can read anything else about satellites, so visitors meet the same words as
engineers, in short sentences. A word is changed in `Terms`, and every page and picture follows. The website
explains each of them in "Orbital mechanics 101" (web/orbital_mechanics.py), and a test fails if one is not.

Some figure commands have the option `--plain`: the same picture, with a title and a legend in these words
and without the symbols and settings that only engineers need. The website shows these to everybody
(docs/server.md). What a figure looks like is decided in one place, whatever its words are.
"""

from dataclasses import dataclass

from walkersim.angle_text import full_angle
from walkersim.config import SimulationConfig


@dataclass(frozen=True)
class Terms:
    """The words. The field is what the code calls a thing, the text what a visitor reads. The plural of each
    is made with an s."""

    orbit: str = "orbit"
    real_orbit: str = "real orbit"
    """One that the irregular Earth pulls off the perfect circle of a design."""
    frozen_orbit: str = "frozen orbit"
    orbit_height: str = "orbit height"
    orbital_plane: str = "orbital plane"
    """The circle of satellites that fly one behind the other. Never "shell", which is all of them."""
    plane: str = "plane"
    """The same, after it was named in full."""
    inclination: str = "inclination"
    elevation: str = "elevation"
    minimum_elevation: str = "minimum elevation"
    guaranteed_elevation: str = "guaranteed elevation"
    """What is found if the number of satellites is given: the largest minimum elevation that they meet."""
    in_view: str = "in view"
    """Of a satellite that stands at the minimum elevation or higher: "at least 2 satellites in view"."""
    footprint: str = "footprint"
    coverage: str = "coverage"
    coverage_gap: str = "coverage gap"
    constellation: str = "constellation"
    shell: str = "shell"
    """All satellites with one orbit height and one inclination: one whole Walker constellation."""
    walker_delta: str = "Walker Delta"
    walker_star: str = "Walker Star"
    phasing: str = "phasing"
    latitude: str = "latitude"
    latitude_band: str = "latitude band"
    band: str = "band"
    """The same, after it was named in full."""
    zonal_coverage: str = "zonal coverage"
    ground_track: str = "ground track"
    mirror_band: str = "mirror band"
    proven: str = "proven"
    sgp4: str = "SGP4"
    """The usual model of real satellites. What it finds is tested, never proven."""


TERMS = Terms()

ARRANGEMENTS = {"delta": TERMS.walker_delta, "star": TERMS.walker_star}
"""What each kind of constellation is called, by its name in a configuration."""

LEGEND = {
    "Orbit": TERMS.orbit.capitalize(),
    "Footprint": TERMS.footprint.capitalize(),
    "Region Limit": f"Edge of the {TERMS.latitude_band}",
    "Not Covered": "Not covered",
}
"""Of the 3D view, by the names that engineers read. What is not here has the same name for everybody."""


def satellites_in_words(number: int) -> str:
    """Return "1 satellite" or for example "2 satellites"."""
    return f"{number} satellite{'' if number == 1 else 's'}"


def at_least_in_view(number: int) -> str:
    """Return what a search asks for, for example "at least 2 satellites in view"."""
    return f"at least {satellites_in_words(number)} {TERMS.in_view}"


def rank_in_words(number: int) -> str:
    """Return which satellite, counted from the highest, decides whether a place has `number` in view:
    "highest", "second highest", "11th highest"."""
    named = {1: "highest", 2: "second highest", 3: "third highest"}
    return named.get(number, f"{number}th highest")


def users_in_legend(min_satellites_in_view: int, is_plain: bool) -> dict[str, str]:
    """Return what the 3D view calls the users who have enough satellites and those who do not, by the names
    `Covered` and `Not Covered`."""
    if min_satellites_in_view == 1:
        return {name: LEGEND.get(name, name) if is_plain else name for name in ("Covered", "Not Covered")}
    needed = min_satellites_in_view
    if is_plain:
        return {
            "Covered": f"{needed} or more satellites {TERMS.in_view}",
            "Not Covered": f"Fewer than {needed} {TERMS.in_view}",
        }
    return {"Covered": f"{needed} or More in View", "Not Covered": f"Fewer Than {needed} in View"}


def planes_in_words(num_planes: int, sats_per_plane: int, inclination: str) -> str:
    """Return for example "4 orbital planes of 14 satellites, inclination 76.91°". `inclination` is in
    degrees, as text."""
    planes = f"{num_planes} {TERMS.orbital_plane}{'' if num_planes == 1 else 's'}"
    satellites = satellites_in_words(sats_per_plane)
    if float(inclination) == 0:  # all planes are the same one then
        planes, satellites = f"1 {TERMS.orbital_plane}", satellites_in_words(num_planes * sats_per_plane)
    return f"{planes} of {satellites}, {TERMS.inclination} {inclination}°"


def constellation_in_words(config: SimulationConfig) -> str:
    """Return for example "4 orbital planes of 14 satellites, inclination 76.91°, orbit height 1000 km"."""
    design = config.constellation
    planes = planes_in_words(design.num_planes, design.sats_per_plane, full_angle(design.inclination_deg))
    return f"{planes}, {TERMS.orbit_height} {design.orbit_height_m / 1e3:g} km"
