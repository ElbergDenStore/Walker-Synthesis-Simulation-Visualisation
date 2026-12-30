"""Orbital elements of Walker constellations: the readable twin of physics/walker_elements.cpp.

Satellites are numbered plane by plane: satellite `plane * sats_per_plane + slot`, both counted from 0.
"""

from dataclasses import dataclass

import numpy as np

from walkersim.constants import EARTH_EQUATORIAL_RADIUS_m, EARTH_POLAR_RADIUS_m


@dataclass(frozen=True)
class CircularOrbit:
    """A circular orbit, and the satellite's place on it at the epoch."""

    radius_m: float
    inclination_rad: float
    ascending_node_rad: float
    argument_of_latitude_rad: float
    """Angle from the ascending node to the satellite, along the orbit."""


def walker_delta_orbits(
    orbit_height_m: float, inclination_deg: float, num_planes: int, sats_per_plane: int, phasing: int
) -> list[CircularOrbit]:
    """Return the orbits of Walker Delta i:T/P/F, as MATLAB's `walkerDelta` and `fast_walker_ecef` do.

    The ascending nodes are 360/P degrees apart. From one plane to the next, satellites are F * 360/T
    degrees further along their orbit.
    """
    num_sats = num_planes * sats_per_plane
    return [
        CircularOrbit(
            radius_m=EARTH_EQUATORIAL_RADIUS_m + orbit_height_m,
            inclination_rad=np.deg2rad(inclination_deg),
            ascending_node_rad=plane * 2 * np.pi / num_planes,
            argument_of_latitude_rad=slot * 2 * np.pi / sats_per_plane
            + plane * phasing * 2 * np.pi / num_sats,
        )
        for plane in range(num_planes)
        for slot in range(sats_per_plane)
    ]


def walker_star_orbits(
    orbit_height_m: float,
    inclination_deg: float,
    num_planes: int,
    sats_per_plane: int,
    min_elevation_deg: float,
    min_latitude_deg: float,
) -> list[CircularOrbit]:
    """Return the orbits of a Walker Star with a narrowed seam (MATLAB's `generate_walker_star_scenario`).

    The P - 1 ordinary gaps between ascending nodes and the seam, which is `seam_ratio` as wide, fill 180
    degrees. Every plane is shifted by half a satellite spacing against the one before, like bricks.
    """
    seam_ratio = walker_star_seam_ratio(orbit_height_m, sats_per_plane, min_elevation_deg, min_latitude_deg)
    # A single plane has no neighbour, so its spacing does not matter.
    node_spacing_rad = np.pi / (num_planes - 1 + seam_ratio) if num_planes > 1 else 0.0
    slot_spacing_rad = 2 * np.pi / sats_per_plane
    return [
        CircularOrbit(
            radius_m=EARTH_EQUATORIAL_RADIUS_m + orbit_height_m,
            inclination_rad=np.deg2rad(inclination_deg),
            ascending_node_rad=plane * node_spacing_rad,
            argument_of_latitude_rad=slot * slot_spacing_rad + plane * slot_spacing_rad / 2,
        )
        for plane in range(num_planes)
        for slot in range(sats_per_plane)
    ]


def walker_star_seam_ratio(
    orbit_height_m: float, sats_per_plane: int, min_elevation_deg: float, min_latitude_deg: float
) -> float:
    """Return the plane spacing at the seam divided by the spacing between the other planes.

    `reach` is how far one satellite covers, `street` the half-width of the unbroken street that a whole
    plane covers, both as angles at the Earth's centre. Planes moving the same way can be `street + reach`
    apart. The planes at the seam move in opposite directions and can only be `2 * street` apart.
    """
    elevation = np.deg2rad(min_elevation_deg)
    orbit_radius_m = EARTH_EQUATORIAL_RADIUS_m + orbit_height_m
    ground_radius_m = earth_radius_m(np.deg2rad(min_latitude_deg))

    angle_at_satellite = np.arcsin(ground_radius_m / orbit_radius_m * np.cos(elevation))
    reach = np.pi / 2 - elevation - angle_at_satellite
    # The minimum with 1 gives a street of width 0 when neighbouring satellites do not overlap.
    street = np.arccos(min(1.0, np.cos(reach) / np.cos(np.pi / sats_per_plane)))
    return 2 * street / (street + reach)


def earth_radius_m(latitude_rad: float) -> float:
    """Return the distance from the Earth's centre to the WGS84 ellipsoid at a geodetic latitude."""
    a, b = EARTH_EQUATORIAL_RADIUS_m, EARTH_POLAR_RADIUS_m
    cosine, sine = np.cos(latitude_rad), np.sin(latitude_rad)
    return np.sqrt(((a**2 * cosine) ** 2 + (b**2 * sine) ** 2) / ((a * cosine) ** 2 + (b * sine) ** 2))
