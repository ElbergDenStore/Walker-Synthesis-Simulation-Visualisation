"""The geometry of the little drawings that explain the words of the field (templates/drawings.html).

Most show a globe from the side, with the North Pole up. In a drawing, y points down, and the globe has a
radius of 30.
"""

from functools import lru_cache

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.satellite_view import earth_central_angle_deg

GLOBE_RADIUS = 30.0
ORBIT_RADIUS = 35.0
NUM_POINTS = 25

INCLINATION_DEG = {"delta": 58.0, "star": 90.0}
"""A Walker Delta can have any inclination. This one shows best how its planes cross."""
FIRST_CROSSING_DEG = {"delta": 20.0, "star": 15.0}
"""Where the first plane crosses the equator, so that none is seen edge on."""
SPREAD_DEG = {"delta": 360.0, "star": 180.0}
"""A Walker Delta crosses the equator all the way around the Earth, a Walker Star within half of it: the other
half of each plane is there already."""
NUM_PLANES = 6
SATELLITES_IN_PLANE = 8

HIGHEST_IN_SKY = 50.0
"""The top of the drawing of a person's sky, with room for the satellite."""

EXAMPLE_HEIGHT_m = 1000e3
EXAMPLE_ELEVATION_deg = 20.0
"""The example of the first page. "Orbital mechanics 101" gives its footprint in kilometres."""
EARTH_TURNS_PER_ORBIT_deg = 26.35
"""At the height of the example, while a satellite goes around once."""
TRACK_INCLINATION_deg = 53.0


@lru_cache(maxsize=2)
def plane_paths(kind: str) -> list[tuple[str, str]]:
    """Return the orbits of a constellation, "delta" or "star", each as the `d` of two SVG paths: the half
    behind the globe and the half in front of it."""
    crossings_deg = FIRST_CROSSING_DEG[kind] + SPREAD_DEG[kind] / NUM_PLANES * np.arange(NUM_PLANES)
    return [orbit_paths(crossing_deg, INCLINATION_DEG[kind]) for crossing_deg in crossings_deg]


def orbit_paths(crossing_deg: float, inclination_deg: float) -> tuple[str, str]:
    """Return one orbit in two paths, behind the globe and in front of it."""
    crossing, inclination = np.radians(crossing_deg), np.radians(inclination_deg)
    # It is cut where it passes the edge of the globe: there `_toward_viewer` is 0.
    start = np.arctan2(np.cos(crossing), np.sin(crossing) * np.cos(inclination))
    halves = [start + np.linspace(first, first + np.pi, NUM_POINTS) for first in (0, np.pi)]
    front, behind = sorted(
        halves, key=lambda along: -_toward_viewer(along, crossing, inclination)[NUM_POINTS // 2]
    )
    return tuple(_path(*_seen_from_the_side(along, crossing, inclination)) for along in (behind, front))


def satellites_of(crossing_deg: float, inclination_deg: float) -> dict[str, list[tuple[str, str]]]:
    """Return where the satellites of one plane are in the drawing: those behind the globe and in front."""
    crossing, inclination = np.radians(crossing_deg), np.radians(inclination_deg)
    along = 2 * np.pi * (np.arange(SATELLITES_IN_PLANE) + 0.3) / SATELLITES_IN_PLANE
    is_in_front = _toward_viewer(along, crossing, inclination) > 0
    return {
        "behind": _points(along[~is_in_front], crossing, inclination),
        "in_front": _points(along[is_in_front], crossing, inclination),
    }


def band_path(south_deg: float, north_deg: float) -> str:
    """Return a latitude band on the globe, as the `d` of an SVG path."""
    latitudes = np.radians(np.linspace(south_deg, north_deg, NUM_POINTS))
    x, y = GLOBE_RADIUS * np.cos(latitudes), -GLOBE_RADIUS * np.sin(latitudes)
    return _path(np.append(x, -x[::-1]), np.append(y, y[::-1])) + "Z"


def footprint() -> dict[str, float]:
    """Return the footprint of the example to scale, seen from the side, with 100 for the Earth's radius: the
    satellite above the middle of the footprint, which is at (0, 0), and one end of the footprint."""
    radius = np.radians(float(earth_central_angle_deg(EXAMPLE_HEIGHT_m, EXAMPLE_ELEVATION_deg)))
    return {
        "satellite_y": -100 * EXAMPLE_HEIGHT_m / EARTH_RADIUS_EQUATOR_m,
        "end_x": 100 * np.sin(radius),
        "end_y": 100 * (1 - np.cos(radius)),
    }


@lru_cache(maxsize=1)
def ground_tracks(num_orbits: int = 3) -> list[str]:
    """Return the ground track of the example, one path for each time around the Earth, on a map on which one
    unit is one degree."""
    along = np.linspace(-np.pi / 2, 3 * np.pi / 2, 181)
    inclination = np.radians(TRACK_INCLINATION_deg)
    latitude_deg = np.degrees(np.arcsin(np.sin(along) * np.sin(inclination)))
    from_crossing_deg = np.degrees(np.unwrap(np.arctan2(np.sin(along) * np.cos(inclination), np.cos(along))))
    tracks = []
    for number in range(num_orbits):
        turned_deg = EARTH_TURNS_PER_ORBIT_deg * (number + along / (2 * np.pi))
        longitude_deg = (from_crossing_deg - turned_deg + 180) % 360 - 180
        # A track that leaves the map on one side comes back on the other.
        leaves = np.flatnonzero(np.abs(np.diff(longitude_deg)) > 180) + 1
        tracks.append(
            "".join(
                _path(x, -y)
                for x, y in zip(np.split(longitude_deg, leaves), np.split(latitude_deg, leaves), strict=True)
            )
        )
    return tracks


def _toward_viewer(along: np.ndarray, crossing: float, inclination: float) -> np.ndarray:
    """Return how far points of an orbit are in front of the middle of the globe, in radii of the orbit."""
    return np.cos(along) * np.cos(crossing) - np.sin(along) * np.sin(crossing) * np.cos(inclination)


def _seen_from_the_side(
    along: np.ndarray, crossing: float, inclination: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return where points of an orbit are in the drawing."""
    x = np.cos(along) * np.sin(crossing) + np.sin(along) * np.cos(crossing) * np.cos(inclination)
    return ORBIT_RADIUS * x, -ORBIT_RADIUS * np.sin(along) * np.sin(inclination)


def _points(along: np.ndarray, crossing: float, inclination: float) -> list[tuple[str, str]]:
    x, y = _seen_from_the_side(along, crossing, inclination)
    return [(f"{a:.1f}", f"{b:.1f}") for a, b in zip(x, y, strict=True)]


def _path(x: np.ndarray, y: np.ndarray) -> str:
    return "M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in zip(x, y, strict=True))


def in_sky(elevation_deg: float) -> tuple[float, float]:
    """Return where a satellite at this elevation is drawn in the sky of a person: 100 from them, or nearer if
    it would be above the drawing. y points down."""
    direction = np.array([np.cos(np.radians(elevation_deg)), -np.sin(np.radians(elevation_deg))])
    x, y = direction * min(100, HIGHEST_IN_SKY / max(-direction[1], 1e-9))
    return float(x), float(y)
