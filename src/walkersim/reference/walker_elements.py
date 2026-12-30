"""Orbital elements of Walker constellations: the readable twin of physics/walker_elements.cpp.

Satellites are numbered plane by plane: satellite `plane * sats_per_plane + slot`, both counted from 0.
"""

from dataclasses import dataclass

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m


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
    seam_ratio: float,
) -> list[CircularOrbit]:
    """Return the orbits of a Walker Star with a narrowed seam.

    The P - 1 ordinary gaps between ascending nodes and the seam, which is `seam_ratio` as wide, fill 180
    degrees. Every plane is shifted by half a satellite spacing against the one before, like bricks.
    """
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
