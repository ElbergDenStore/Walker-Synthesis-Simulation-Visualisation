"""The fewest geostationary satellites that serve a region, in closed form.

A geostationary satellite stands still above one longitude of the equator. At a given latitude it is lower in
the sky the farther away its longitude is. So it serves the places of that latitude within some degrees of
longitude to either side, and these are fewest at the latitude of the region that is farthest from the
equator. Satellites that serve the whole width there serve the region. N of them serve at most N times the
width of one, and placed evenly they do.
"""

import math

import numpy as np
from scipy.optimize import brentq

from walkersim.exact_coverage.ellipse_check import EllipseConstellation
from walkersim.exact_coverage.ellipse_pattern import places_at, sin_elevation_and_range
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_ellipse import RepeatingEllipse
from walkersim.geometry.repeating_track import RepeatingTrack

GEOSTATIONARY = RepeatingEllipse(RepeatingTrack(1), 0.0, 0.0, 0.0)


def elevation_deg(latitude_deg: float, longitudes_away_deg: float) -> float:
    """Return how high a geostationary satellite stands that is so many degrees of longitude away."""
    satellite_m = np.array([GEOSTATIONARY.semi_major_axis_m, 0.0, 0.0])
    place = places_at(np.radians([latitude_deg]), np.radians([longitudes_away_deg]))
    sine, _ = sin_elevation_and_range(satellite_m - place.positions_m[:, 0], place.up[:, 0])
    return math.degrees(math.asin(sine))


def half_width_deg(latitude_deg: float, min_elevation_deg: float) -> float | None:
    """Return up to how many degrees of longitude away a satellite serves a place, None if nowhere."""

    def above(longitudes_away_deg: float) -> float:
        return elevation_deg(latitude_deg, longitudes_away_deg) - min_elevation_deg

    return None if above(0.0) < 0 else float(brentq(above, 0.0, 180.0))


def fewest_geostationary(region: Region) -> EllipseConstellation | None:
    """Return the smallest constellation, or None if the region reaches too far from the equator. It is proven
    to be the smallest."""
    half_width = half_width_deg(max(region.latitude_range_deg, key=abs), region.min_elevation_deg)
    if half_width is None:
        return None
    west_deg, _ = region.longitude_range_deg
    num_sats = max(1, math.ceil(region.width_deg / (2 * half_width))) if half_width > 0 else 1
    between_deg = region.width_deg / num_sats
    longitudes_deg = tuple(west_deg + (slot + 0.5) * between_deg for slot in range(num_sats))
    return EllipseConstellation(GEOSTATIONARY, longitudes_deg, (0.0,) * num_sats, repeats_after_deg=0.0)
