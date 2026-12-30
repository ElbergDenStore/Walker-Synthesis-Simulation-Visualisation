"""Atmospheric loss from a table: the readable twin of physics/atmosphere.cpp."""

import numpy as np


def look_up_atmosphere(
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    elevation_deg: np.ndarray,
    attenuation_dB: np.ndarray,
    sky_temperature_K: np.ndarray,
    ue_latitude_deg: np.ndarray,
    ue_longitude_deg: np.ndarray,
    ue_elevation_deg: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Return attenuation (dB) and sky temperature (K), both `[ue, time]`, interpolated from a table.

    The first three arguments are the table's axes, the next two its values, which are
    `[latitude, longitude, elevation]`. There is one latitude and longitude per UE, and `ue_elevation_deg` is
    `[ue, time]`.

    This is `interpolate_p618_lut_simple` of MATLAB's link_calc_matrix.m: coordinates outside the table move
    to its nearest edge, and a NaN moves to the first point of its axis.
    """
    ue_elevation_deg = np.asarray(ue_elevation_deg)
    # One latitude and longitude per user, as a column that stretches over all times.
    ue_latitude_deg = np.reshape(ue_latitude_deg, (-1, 1))
    ue_longitude_deg = np.reshape(ue_longitude_deg, (-1, 1))

    # Trilinear interpolation: the eight surrounding table points, each weighted by its nearness.
    attenuation = np.zeros(ue_elevation_deg.shape)
    sky_temperature = np.zeros(ue_elevation_deg.shape)
    for latitude_index, latitude_weight in _points_around(latitude_deg, ue_latitude_deg):
        for longitude_index, longitude_weight in _points_around(longitude_deg, ue_longitude_deg):
            for elevation_index, elevation_weight in _points_around(elevation_deg, ue_elevation_deg):
                weight = latitude_weight * longitude_weight * elevation_weight
                point = (latitude_index, longitude_index, elevation_index)
                attenuation += weight * attenuation_dB[point]
                sky_temperature += weight * sky_temperature_K[point]
    return attenuation, sky_temperature


def _points_around(axis: np.ndarray, coordinate: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """Return the axis points below and above each coordinate, each as (index, weight)."""
    # `clamped`: moved to the nearest end of the axis if outside it, and to its first point if NaN.
    clamped = np.clip(np.nan_to_num(coordinate, nan=axis[0]), axis[0], axis[-1])
    lower = np.clip(np.searchsorted(axis, clamped, side="right") - 1, 0, len(axis) - 2)
    fraction = (clamped - axis[lower]) / (axis[lower + 1] - axis[lower])
    return [(lower, 1 - fraction), (lower + 1, fraction)]
