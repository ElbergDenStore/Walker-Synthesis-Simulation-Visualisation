"""Geometry between a satellite, a user (UE) on the ground and the centre of a spherical Earth.

The three points form a triangle with the sides `earth_radius_m`, `earth_radius_m + orbit_height_m` and the
slant range. Its angles are the nadir angle at the satellite, the Earth central angle, and 90 degrees plus the
elevation at the UE.

Every function takes the Earth radius as its last argument. It defaults to the equatorial radius, from which
orbit heights are measured, so that a satellite stands where the orbits put it. The simulation itself takes
positions from the orbits and the ellipsoid and uses no sphere.

All functions accept numbers or arrays. Sources: useful_formulas.m, PFD_calc.m, get_adjusted_tx_gain.m and the
two beam grid functions.
"""

import numpy as np
from numpy.typing import ArrayLike

from walkersim.constants import EARTH_RADIUS_EQUATOR_m


def slant_range_m(
    orbit_height_m: ArrayLike, elevation_deg: ArrayLike, earth_radius_m: float = EARTH_RADIUS_EQUATOR_m
) -> np.ndarray:
    """Return the distance from a UE to a satellite that it sees at this elevation.

    Law of cosines at the UE: d = -Re sin(el) + sqrt(Re^2 sin^2(el) + (Re + h)^2 - Re^2)
    (PFD_calc.m, get_adjusted_tx_gain.m).
    """
    orbit_radius_m = earth_radius_m + np.asarray(orbit_height_m)
    height_term_m = earth_radius_m * np.sin(np.radians(elevation_deg))
    return -height_term_m + np.sqrt(height_term_m**2 + orbit_radius_m**2 - earth_radius_m**2)


def nadir_angle_deg(
    orbit_height_m: ArrayLike, elevation_deg: ArrayLike, earth_radius_m: float = EARTH_RADIUS_EQUATOR_m
) -> np.ndarray:
    """Return the angle at the satellite between straight down and a UE that sees it at this elevation.

    Law of sines: sin(nadir) = Re / (Re + h) cos(el) (PFD_calc.m, calculate_hexagonal_beams.m).
    """
    orbit_radius_m = earth_radius_m + np.asarray(orbit_height_m)
    return np.degrees(np.arcsin(earth_radius_m / orbit_radius_m * np.cos(np.radians(elevation_deg))))


def earth_central_angle_deg(
    orbit_height_m: ArrayLike, elevation_deg: ArrayLike, earth_radius_m: float = EARTH_RADIUS_EQUATOR_m
) -> np.ndarray:
    """Return the angle at the Earth's centre between the UE and the point below the satellite.

    The angles of the triangle add up to 180 degrees: central = 90 - el - nadir (useful_formulas.m).
    """
    return 90 - np.asarray(elevation_deg) - nadir_angle_deg(orbit_height_m, elevation_deg, earth_radius_m)


def highest_served_latitude_deg(
    orbit_height_m: float, inclination_deg: float, min_elevation_deg: float
) -> float:
    """Return the latitude, north or south, up to which satellites of an orbit are ever high enough.

    Satellites reach the latitude of the inclination, or of 180 degrees minus it for a retrograde orbit. The
    footprint reaches further by the Earth central angle.
    """
    highest_satellite_deg = min(inclination_deg, 180 - inclination_deg)
    return min(
        highest_satellite_deg + float(earth_central_angle_deg(orbit_height_m, min_elevation_deg)), 90.0
    )


def slant_range_in_direction_m(
    orbit_height_m: float, sin_nadir_angle: ArrayLike, earth_radius_m: float = EARTH_RADIUS_EQUATOR_m
) -> np.ndarray:
    """Return the distance from the satellite to the ground in a direction away from straight down.

    The sine of the nadir angle is the distance from the origin of the satellite's u/v plane. Law of cosines
    at the satellite: d = r cos(nadir) - sqrt(Re^2 - r^2 sin^2(nadir)), with r = Re + h
    (calculate_hexagonal_beams.m, calculate_oneweb_beams.m).

    A direction that misses the Earth gets the distance to the horizon, sqrt(r^2 - Re^2).
    """
    orbit_radius_m = earth_radius_m + orbit_height_m
    sin_horizon = earth_radius_m / orbit_radius_m
    sin_on_earth = np.minimum(sin_nadir_angle, sin_horizon)
    cos_on_earth = np.sqrt(1 - sin_on_earth**2)
    # Rounding can make the difference slightly negative at the horizon itself.
    half_chord_squared_m2 = np.maximum(earth_radius_m**2 - (orbit_radius_m * sin_on_earth) ** 2, 0)
    return orbit_radius_m * cos_on_earth - np.sqrt(half_chord_squared_m2)


def slant_range_to_ground_distance_m(
    orbit_height_m: ArrayLike, ground_distance_m: ArrayLike, earth_radius_m: float = EARTH_RADIUS_EQUATOR_m
) -> np.ndarray:
    """Return the distance from the satellite to a point this far along the ground from the point below it.

    Law of cosines at the Earth's centre, with the central angle g = ground distance / Re:
    d = sqrt(Re^2 + r^2 - 2 Re r cos(g)), with r = Re + h (gain_from_nadir_beam_size.m).
    """
    orbit_radius_m = earth_radius_m + np.asarray(orbit_height_m)
    central_angle_rad = np.asarray(ground_distance_m) / earth_radius_m
    return np.sqrt(
        earth_radius_m**2
        + orbit_radius_m**2
        - 2 * earth_radius_m * orbit_radius_m * np.cos(central_angle_rad)
    )


def coverage_radius_m(
    orbit_height_m: ArrayLike, min_elevation_deg: ArrayLike, earth_radius_m: float = EARTH_RADIUS_EQUATOR_m
) -> np.ndarray:
    """Return the radius of the satellite's footprint along the ground: Re times the Earth central angle.

    Inside the footprint the satellite is above the minimum elevation (`calc_coverage_radius` in
    useful_formulas.m).
    """
    return earth_radius_m * np.radians(
        earth_central_angle_deg(orbit_height_m, min_elevation_deg, earth_radius_m)
    )


def coverage_area_m2(
    orbit_height_m: ArrayLike, min_elevation_deg: ArrayLike, earth_radius_m: float = EARTH_RADIUS_EQUATOR_m
) -> np.ndarray:
    """Return the area of the satellite's footprint, a spherical cap: 2 pi Re^2 (1 - cos(central angle)).

    (`calc_coverage_area` in useful_formulas.m.)
    """
    central_angle_rad = np.radians(earth_central_angle_deg(orbit_height_m, min_elevation_deg, earth_radius_m))
    return 2 * np.pi * earth_radius_m**2 * (1 - np.cos(central_angle_rad))


def beam_footprint_semi_axes_m(
    beamwidth_deg: ArrayLike,
    orbit_height_m: ArrayLike,
    elevation_deg: ArrayLike,
    earth_radius_m: float = EARTH_RADIUS_EQUATOR_m,
) -> tuple[np.ndarray, np.ndarray]:
    """Return the semi-major and semi-minor axis of the ellipse that one beam covers on the ground.

    A narrow beam of width w at slant range d is d w / 2 wide to each side. Along the line of sight it is
    stretched by 1 / sin(el). The area is pi times both semi-axes (`calc_beam_footprint` in
    useful_formulas.m).
    """
    distance_m = slant_range_m(orbit_height_m, elevation_deg, earth_radius_m)
    semi_minor_m = distance_m * np.radians(beamwidth_deg) / 2
    semi_major_m = semi_minor_m / np.sin(np.radians(elevation_deg))
    return semi_major_m, semi_minor_m


def ground_position_deg(
    u_north: np.ndarray,
    v_east: np.ndarray,
    orbit_height_m: float,
    satellite_latitude_deg: float,
    satellite_longitude_deg: float,
    earth_radius_m: float = EARTH_RADIUS_EQUATOR_m,
) -> tuple[np.ndarray, np.ndarray]:
    """Return latitude and longitude of the ground in directions seen from the satellite; NaN off the Earth.

    The satellite flies due north, so its beam coordinate u points north and v east. The length of (u, v) is
    the sine of the nadir angle. The law of sines gives the central angle from the point below the satellite,
    and spherical trigonometry the place that far away (plot_beams_on_earth.m). The longitude can lie beyond
    180 degrees.
    """
    sin_nadir = np.hypot(u_north, v_east)
    sin_90_plus_elevation = sin_nadir * (earth_radius_m + orbit_height_m) / earth_radius_m
    is_on_earth = sin_90_plus_elevation <= 1
    central = np.arcsin(np.where(is_on_earth, sin_90_plus_elevation, np.nan)) - np.arcsin(sin_nadir)
    azimuth = np.arctan2(v_east, u_north)

    below = np.radians(satellite_latitude_deg)
    sin_latitude = np.sin(below) * np.cos(central) + np.cos(below) * np.sin(central) * np.cos(azimuth)
    east = np.arctan2(
        np.sin(azimuth) * np.sin(central) * np.cos(below), np.cos(central) - np.sin(below) * sin_latitude
    )
    return np.degrees(np.arcsin(sin_latitude)), satellite_longitude_deg + np.degrees(east)


def spreading_loss_dB_m2(distance_m: ArrayLike) -> np.ndarray:
    """Return 10 log10(4 pi d^2): how much weaker the PFD (per m^2) is than the EIRP at this distance."""
    return 10 * np.log10(4 * np.pi * np.asarray(distance_m) ** 2)
