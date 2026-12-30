"""Geodetic coordinates on the WGS84 ellipsoid: the readable twin of physics/geodesy.cpp."""

import numpy as np

from walkersim.constants import EARTH_FLATTENING, EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m

ECCENTRICITY_SQUARED = EARTH_FLATTENING * (2 - EARTH_FLATTENING)


def geodetic_to_ecef(latitude_deg: np.ndarray, longitude_deg: np.ndarray, height_m: np.ndarray) -> np.ndarray:
    """Return Earth-fixed positions `[point, xyz]` in metres (MATLAB's `lla2ecef`).

    The textbook formula, with N the length of the vertical and e the first eccentricity:

        x = (N + h) cos(lat) cos(lon)     y = (N + h) cos(lat) sin(lon)     z = (N (1 - e^2) + h) sin(lat)
    """
    latitude, longitude = np.deg2rad(latitude_deg), np.deg2rad(longitude_deg)
    # Length of the vertical from the ellipsoid down to the polar axis (N).
    normal_m = EARTH_RADIUS_EQUATOR_m / np.sqrt(1 - ECCENTRICITY_SQUARED * np.sin(latitude) ** 2)
    x = (normal_m + height_m) * np.cos(latitude) * np.cos(longitude)
    y = (normal_m + height_m) * np.cos(latitude) * np.sin(longitude)
    z = (normal_m * (1 - ECCENTRICITY_SQUARED) + height_m) * np.sin(latitude)
    return np.stack([x, y, z], axis=-1)


def ecef_to_geodetic(positions_m: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return latitude (degrees), longitude (degrees) and height (m) of positions `[point, xyz]`.

    MATLAB's `ecef2lla`, by Bowring's (1976) iteration on the reduced latitude, the angle that describes the
    ellipse as (a cos, b sin).
    """
    x, y, z = np.moveaxis(np.asarray(positions_m), -1, 0)
    a, b = EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m
    distance_from_axis_m = np.hypot(x, y)

    reduced_latitude = np.arctan2(a * z, b * distance_from_axis_m)
    # Each round gains several digits; the third reaches rounding error.
    for _ in range(3):
        latitude = np.arctan2(
            z + (a**2 - b**2) / b * np.sin(reduced_latitude) ** 3,
            distance_from_axis_m - (a**2 - b**2) / a * np.cos(reduced_latitude) ** 3,
        )
        reduced_latitude = np.arctan2(b * np.sin(latitude), a * np.cos(latitude))

    # The position projected on the vertical, minus the same for the point of the ellipsoid below it.
    height_m = (
        distance_from_axis_m * np.cos(latitude)
        + z * np.sin(latitude)
        - a * np.sqrt(1 - ECCENTRICITY_SQUARED * np.sin(latitude) ** 2)
    )
    return np.rad2deg(latitude), np.rad2deg(np.arctan2(y, x)), height_m
