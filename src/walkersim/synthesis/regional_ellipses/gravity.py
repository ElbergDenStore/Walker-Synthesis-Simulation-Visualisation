"""What pulls on a satellite: the uneven gravity of the Earth, the Sun and the Moon.

**The Earth.** Its field is a sum of spherical harmonics; here up to degree and order 4, with the coefficients
of EGM96 (Lemoine et al., 1998). The terms of order 0 are the flattening and its relatives, the same at every
longitude. The others turn with the Earth. A satellite whose track repeats meets them in the same place in
every repetition, so their small pushes add up: that is the resonance. The sum and its slope are calculated
with the recursion of Cunningham as Montenbruck and Gill give it (Satellite Orbits, section 3.2), on
Earth-fixed positions.

**The Sun and the Moon** pull the satellite a little differently than the Earth, and the difference is what
counts: mu ((b - x) / |b - x|^3 - b / |b|^3) for a body at b and a satellite at x. Where they stand comes from
the short formulas of the Astronomical Almanac ("low-precision formulas"): good to 0.01 degrees for the Sun
and 0.3 degrees for the Moon.

Left out: drag, the pressure of sunlight, tides, and the terms of the field above degree 4.
"""

import math

import numpy as np

from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2, EARTH_RADIUS_EQUATOR_m

NORMALISED_COEFFICIENTS = {
    (2, 0): (-4.84165371736e-4, 0.0),
    (2, 1): (-1.86987635955e-10, 1.19528012031e-9),
    (2, 2): (2.43914352398e-6, -1.40016683654e-6),
    (3, 0): (9.57254173792e-7, 0.0),
    (3, 1): (2.02998882184e-6, 2.48513158716e-7),
    (3, 2): (9.04627768605e-7, -6.19025944205e-7),
    (3, 3): (7.21072657057e-7, 1.41435626958e-6),
    (4, 0): (5.39873863789e-7, 0.0),
    (4, 1): (-5.36321616971e-7, -4.73440265853e-7),
    (4, 2): (3.50694105785e-7, 6.62671572540e-7),
    (4, 3): (9.90771803829e-7, -2.00928369177e-7),
    (4, 4): (-1.88560802735e-7, 3.08853169333e-7),
}
"""EGM96, C and S by (degree, order)."""

SUN_mu_m3_s2, MOON_mu_m3_s2 = 1.32712440018e20, 4.902800e12
ASTRONOMICAL_UNIT_m = 1.495978707e11
DAYS_PER_CENTURY = 36525.0


def _unnormalised(degree: int, order: int) -> float:
    """Return what a normalised coefficient is multiplied by: sqrt(k (2n + 1) (n - m)! / (n + m)!), with k = 1
    for order 0 and 2 otherwise."""
    twice = 1 if order == 0 else 2
    return math.sqrt(
        twice * (2 * degree + 1) * math.factorial(degree - order) / math.factorial(degree + order)
    )


FIELD = {
    term: (c * _unnormalised(*term), s * _unnormalised(*term))
    for term, (c, s) in NORMALISED_COEFFICIENTS.items()
}
"""The same without normalisation, as the recursion takes them."""
EVEN_FIELD = {term: value for term, value in FIELD.items() if term[1] == 0}
"""Only what is the same at every longitude: no resonance."""

Field = dict[tuple[int, int], tuple[float, float]]


def earth_acceleration_m_s2(positions_m: np.ndarray, field: Field = FIELD) -> np.ndarray:
    """Return the pull of the Earth in Earth-fixed axes, `[xyz, satellite]`, at Earth-fixed positions of that
    shape."""
    degree = max((n for n, _ in field), default=0)
    v, w = _solid_harmonics(positions_m, degree + 1)
    x, y, z = -v[1, 1], -w[1, 1], -v[1, 0]  # the point mass, degree 0
    for (n, m), (c, s) in field.items():
        z = z - (n - m + 1) * (c * v[n + 1, m] + s * w[n + 1, m])
        if m == 0:
            x = x - c * v[n + 1, 1]
            y = y - c * w[n + 1, 1]
            continue
        factor = (n - m + 2) * (n - m + 1)
        x = (
            x
            + (
                factor * (c * v[n + 1, m - 1] + s * w[n + 1, m - 1])
                - c * v[n + 1, m + 1]
                - s * w[n + 1, m + 1]
            )
            / 2
        )
        y = (
            y
            + (
                factor * (s * v[n + 1, m - 1] - c * w[n + 1, m - 1])
                + s * v[n + 1, m + 1]
                - c * w[n + 1, m + 1]
            )
            / 2
        )
    return np.array([x, y, z]) * EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / EARTH_RADIUS_EQUATOR_m**2


def _solid_harmonics(
    positions_m: np.ndarray, highest_degree: int
) -> tuple[dict[tuple[int, int], np.ndarray], dict[tuple[int, int], np.ndarray]]:
    """Return V and W of Cunningham by (degree, order): (R / r)^(n + 1) P_nm(sin latitude) times the cosine
    and the sine of m longitudes."""
    squared = (positions_m**2).sum(axis=0)
    x, y, z = positions_m * EARTH_RADIUS_EQUATOR_m / squared
    ratio = EARTH_RADIUS_EQUATOR_m**2 / squared
    v = {(0, 0): np.sqrt(ratio)}
    w = {(0, 0): np.zeros_like(ratio)}
    for m in range(highest_degree + 1):
        if m > 0:
            before = (m - 1, m - 1)
            v[m, m] = (2 * m - 1) * (x * v[before] - y * w[before])
            w[m, m] = (2 * m - 1) * (x * w[before] + y * v[before])
        for n in range(m + 1, highest_degree + 1):
            for harmonic in (v, w):
                value = (2 * n - 1) * z * harmonic[n - 1, m]
                if n > m + 1:
                    value = value - (n + m - 1) * ratio * harmonic[n - 2, m]
                harmonic[n, m] = value / (n - m)
    return v, w


def third_body_acceleration_m_s2(
    positions_m: np.ndarray, body_m: np.ndarray, body_mu_m3_s2: float
) -> np.ndarray:
    """Return how much more a body pulls each satellite than the Earth, `[xyz, satellite]`. Both positions are
    of that shape, in axes that do not turn."""
    line_m = body_m - positions_m
    of_satellite = line_m / ((line_m**2).sum(axis=0)) ** 1.5
    of_earth = body_m / ((body_m**2).sum(axis=0)) ** 1.5
    return body_mu_m3_s2 * (of_satellite - of_earth)


def sun_m(days_since_J2000: np.ndarray) -> np.ndarray:
    """Return the position of the Sun from the Earth's centre, `[xyz, ...]`, in the axes of the equator of
    date."""
    days = np.asarray(days_since_J2000)
    anomaly = np.radians(357.528 + 0.9856003 * days)
    longitude = 280.460 + 0.9856474 * days + 1.915 * np.sin(anomaly) + 0.020 * np.sin(2 * anomaly)
    distance_au = 1.00014 - 0.01671 * np.cos(anomaly) - 0.00014 * np.cos(2 * anomaly)
    return _from_ecliptic(np.radians(longitude), np.zeros_like(days), distance_au * ASTRONOMICAL_UNIT_m, days)


def moon_m(days_since_J2000: np.ndarray) -> np.ndarray:
    """Return the position of the Moon from the Earth's centre, `[xyz, ...]`, in the axes of the equator of
    date."""
    days = np.asarray(days_since_J2000)
    centuries = days / DAYS_PER_CENTURY

    def angle(at_start_deg: float, per_century_deg: float) -> np.ndarray:
        return np.radians(at_start_deg + per_century_deg * centuries)

    anomaly = angle(135.0, 477198.87)
    evection, variation = angle(259.3, -413335.36), angle(235.7, 890534.22)
    twice_anomaly = angle(269.9, 954397.74)
    longitude_deg = (
        218.32
        + 481267.881 * centuries
        + 6.29 * np.sin(anomaly)
        - 1.27 * np.sin(evection)
        + 0.66 * np.sin(variation)
        + 0.21 * np.sin(twice_anomaly)
        - 0.19 * np.sin(angle(357.5, 35999.05))
        - 0.11 * np.sin(angle(186.5, 966404.03))
    )
    latitude_deg = (
        5.13 * np.sin(angle(93.3, 483202.02))
        + 0.28 * np.sin(angle(228.2, 960400.89))
        - 0.28 * np.sin(angle(318.3, 6003.15))
        - 0.17 * np.sin(angle(217.6, -407332.21))
    )
    parallax_deg = (
        0.9508
        + 0.0518 * np.cos(anomaly)
        + 0.0095 * np.cos(evection)
        + 0.0078 * np.cos(variation)
        + 0.0028 * np.cos(twice_anomaly)
    )
    distance_m = EARTH_RADIUS_EQUATOR_m / np.sin(np.radians(parallax_deg))
    return _from_ecliptic(np.radians(longitude_deg), np.radians(latitude_deg), distance_m, days)


def _from_ecliptic(
    longitude: np.ndarray, latitude: np.ndarray, distance_m: np.ndarray, days: np.ndarray
) -> np.ndarray:
    """Return equatorial positions. The ecliptic is tilted against the equator by 23.439 degrees, less 4e-7 a
    day."""
    tilt = np.radians(23.439 - 4e-7 * days)
    x = np.cos(latitude) * np.cos(longitude)
    along = np.cos(latitude) * np.sin(longitude)
    up = np.sin(latitude)
    return distance_m * np.array(
        [x, np.cos(tilt) * along - np.sin(tilt) * up, np.sin(tilt) * along + np.cos(tilt) * up]
    )
