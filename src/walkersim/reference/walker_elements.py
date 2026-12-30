"""Orbital elements of Walker constellations: the readable twin of physics/walker_elements.cpp.

Satellites are numbered plane by plane: satellite `plane * sats_per_plane + slot`, both counted from 0.
"""

from dataclasses import dataclass

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m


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
    orbits = []
    for plane in range(num_planes):
        for slot in range(sats_per_plane):
            along_plane_rad = slot * 2 * np.pi / sats_per_plane
            phasing_shift_rad = plane * phasing * 2 * np.pi / num_sats
            orbit = CircularOrbit(
                radius_m=EARTH_RADIUS_EQUATOR_m + orbit_height_m,
                inclination_rad=np.deg2rad(inclination_deg),
                ascending_node_rad=plane * 2 * np.pi / num_planes,
                argument_of_latitude_rad=along_plane_rad + phasing_shift_rad,
            )
            orbits.append(orbit)
    return orbits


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
    orbits = []
    for plane in range(num_planes):
        for slot in range(sats_per_plane):
            along_plane_rad = slot * slot_spacing_rad
            half_slot_shift_rad = plane * slot_spacing_rad / 2
            orbit = CircularOrbit(
                radius_m=EARTH_RADIUS_EQUATOR_m + orbit_height_m,
                inclination_rad=np.deg2rad(inclination_deg),
                ascending_node_rad=plane * node_spacing_rad,
                argument_of_latitude_rad=along_plane_rad + half_slot_shift_rad,
            )
            orbits.append(orbit)
    return orbits


def walker_star_seam_ratio(
    orbit_height_m: float, sats_per_plane: int, min_elevation_deg: float, min_latitude_deg: float
) -> float:
    """Return the plane spacing at the seam divided by the spacing between the other planes.

    `reach` is how far one satellite covers, `street` the half-width of the unbroken street that a whole
    plane covers, both as angles at the Earth's centre: gamma and gamma_street in equations (1) and (2) of the
    paper. Planes moving the same way can be `street + reach` apart, equation (3). The planes at the seam
    move in opposite directions and can only be `2 * street` apart, equation (4).
    """
    min_elevation_rad = np.deg2rad(min_elevation_deg)
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m
    ground_radius_m = earth_radius_m(np.deg2rad(min_latitude_deg))

    # Law of sines in the triangle of Earth's centre, satellite and a user at the minimum elevation.
    angle_at_satellite_rad = np.arcsin(ground_radius_m / orbit_radius_m * np.cos(min_elevation_rad))
    reach_rad = np.pi / 2 - min_elevation_rad - angle_at_satellite_rad

    # The minimum with 1 gives a street of width 0 when neighbouring satellites do not overlap.
    half_slot_rad = np.pi / sats_per_plane
    street_rad = np.arccos(min(1.0, np.cos(reach_rad) / np.cos(half_slot_rad)))
    return 2 * street_rad / (street_rad + reach_rad)


def earth_radius_m(latitude_rad: float) -> float:
    """Return the distance from the Earth's centre to the WGS84 ellipsoid at a geodetic latitude.

    Equation (5) of the paper: sqrt(((a^2 cos)^2 + (b^2 sin)^2) / ((a cos)^2 + (b sin)^2)).
    """
    a, b = EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m
    cosine, sine = np.cos(latitude_rad), np.sin(latitude_rad)
    return np.sqrt(((a**2 * cosine) ** 2 + (b**2 * sine) ** 2) / ((a * cosine) ** 2 + (b * sine) ** 2))
