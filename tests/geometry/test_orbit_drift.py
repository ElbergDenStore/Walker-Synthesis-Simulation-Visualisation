"""The drift of orbits, against known satellites and SGP4, which has the flattened Earth built in."""

from datetime import UTC, datetime

import numpy as np
import pytest

from walkersim.constants import (
    EARTH_GRAVITATIONAL_PARAMETER_m3_s2,
    EARTH_RADIUS_EQUATOR_m,
    EARTH_ROTATION_RATE_rad_s,
)
from walkersim.geometry.orbit_drift import (
    EARTH_J3,
    SECONDS_PER_DAY,
    CRITICAL_INCLINATION_deg,
    apogee_drift_deg_per_day,
    day_under_plane_s,
    frozen_shift_m,
    geostationary_elevation_deg,
    node_drift_deg_per_day,
    shift_south_m,
    synchronous_semi_major_axis_m,
    track_shift_deg_per_turn,
    turns_per_day_under_plane,
)
from walkersim.propagation import sgp4_propagator, sgp4_propagator_from_tle, walker_delta_orbits

EPOCH = datetime(2025, 6, 1, tzinfo=UTC)
NUM_DAYS = 20


def test_a_sun_synchronous_plane_follows_the_sun():
    """At 700 km the inclination is 98.2 degrees, and the plane turns once a year: 0.9856 degrees a day."""
    drift = node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + 700e3, 0, 98.19)
    assert drift == pytest.approx(360 / 365.2422, abs=0.001)


def test_the_critical_inclination_stops_the_apogee_on_any_orbit():
    assert CRITICAL_INCLINATION_deg == pytest.approx(63.4349, abs=1e-4)
    for inclination_deg in (CRITICAL_INCLINATION_deg, 180 - CRITICAL_INCLINATION_deg):
        assert apogee_drift_deg_per_day(26.56e6, 0.74, inclination_deg) == pytest.approx(0, abs=1e-12)
    assert apogee_drift_deg_per_day(26.56e6, 0.74, 45) > 0 > apogee_drift_deg_per_day(26.56e6, 0.74, 80)


def test_the_geostationary_orbit_is_where_it_is_and_low_in_the_north():
    assert synchronous_semi_major_axis_m() == pytest.approx(42_164e3, abs=1e3)
    assert synchronous_semi_major_axis_m(2) == pytest.approx(26_562e3, abs=1e3)
    assert geostationary_elevation_deg(0) == pytest.approx(90)
    assert geostationary_elevation_deg(81.3) == pytest.approx(0, abs=0.05)
    assert geostationary_elevation_deg(-60) == pytest.approx(geostationary_elevation_deg(60))
    assert geostationary_elevation_deg(85) < 0


def test_a_ground_track_moves_west_by_what_the_earth_turns():
    """In 96 minutes the Earth turns 24 degrees, and the plane a third of a degree towards it."""
    height_m, inclination_deg = 560e3, 53
    turn_s = day_under_plane_s(height_m, inclination_deg) / turns_per_day_under_plane(
        height_m, inclination_deg
    )
    earth_deg = np.degrees(EARTH_ROTATION_RATE_rad_s) * turn_s
    plane_deg = node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + height_m, 0, inclination_deg)
    shift_deg = track_shift_deg_per_turn(height_m, inclination_deg)
    assert turn_s / 60 == pytest.approx(95.8, abs=0.2)
    assert shift_deg == pytest.approx(earth_deg - plane_deg * turn_s / SECONDS_PER_DAY, rel=1e-12)
    assert 24 < shift_deg < 24.5


@pytest.mark.parametrize(("height_m", "inclination_deg"), [(550e3, 53), (1200e3, 87.9), (700e3, 98.19)])
def test_sgp4_turns_a_circular_plane_at_this_rate(height_m, inclination_deg):
    """Both the direction, west for a prograde orbit, and the size, to half a percent of the largest rate."""
    propagator = sgp4_propagator(walker_delta_orbits(height_m, inclination_deg, 1, 1, 0), EPOCH)
    node_deg, _ = plane_and_apogee_deg(propagator)
    expected = node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + height_m, 0, inclination_deg)
    assert drift_deg_per_day(node_deg) == pytest.approx(expected, abs=0.02)


def test_sgp4_moves_the_ground_track_west_by_this_much():
    height_m, inclination_deg = 560e3, 53
    propagator = sgp4_propagator(walker_delta_orbits(height_m, inclination_deg, 1, 1, 0), EPOCH)
    times_s = np.arange(0, SECONDS_PER_DAY, 1.0)
    x, y, z = propagator.positions_ecef(times_s)[:, 0].T
    northward = np.flatnonzero((z[:-1] < 0) & (z[1:] >= 0))
    longitude_deg = np.unwrap(np.degrees(np.arctan2(y, x))[northward], period=360)
    shift_deg = track_shift_deg_per_turn(height_m, inclination_deg)
    assert np.diff(longitude_deg).mean() == pytest.approx(-shift_deg, abs=0.02)


@pytest.mark.parametrize("inclination_deg", [30, 45, CRITICAL_INCLINATION_deg, 80])
def test_sgp4_turns_an_ellipse_at_these_rates(inclination_deg):
    """An ellipse of three hours: SGP4 treats periods above 225 minutes in another way, with Moon and Sun."""
    turns_per_day, eccentricity = 8.0, 0.3
    semi_major_axis_m = synchronous_semi_major_axis_m(
        turns_per_day * 2 * np.pi / SECONDS_PER_DAY / EARTH_ROTATION_RATE_rad_s
    )
    propagator = sgp4_propagator_from_tle(ellipse_tle(inclination_deg, eccentricity, turns_per_day), EPOCH)
    node_deg, apogee_deg = plane_and_apogee_deg(propagator)
    orbit = (semi_major_axis_m, eccentricity, inclination_deg)
    # J2 squared, J3 and J4 are in SGP4 and not in the formulas; they are worth a few thousandths of the rate.
    assert drift_deg_per_day(node_deg) == pytest.approx(node_drift_deg_per_day(*orbit), abs=0.01)
    assert drift_deg_per_day(apogee_deg) == pytest.approx(apogee_drift_deg_per_day(*orbit), abs=0.02)


@pytest.mark.parametrize(("height_m", "inclination_deg"), [(1000e3, 75), (550e3, 53), (1200e3, 87.9)])
def test_sgp4_flies_lower_in_the_north_and_higher_in_the_south(height_m, inclination_deg):
    """By the shift of a frozen orbit each way. J2 moves both places alike, so half the difference is J3's."""
    propagator = sgp4_propagator(walker_delta_orbits(height_m, inclination_deg, 1, 1, 0), EPOCH)
    positions_m = propagator.positions_ecef(np.arange(0, 7200, 5.0))[:, 0]
    radius_m = np.linalg.norm(positions_m, axis=1)
    latitude = positions_m[:, 2] / radius_m
    north_m, south_m = radius_m[latitude.argmax()], radius_m[latitude.argmin()]
    assert north_m == radius_m.min()  # to the nearest 5 s, the lowest place is the northernmost
    assert (south_m - north_m) / 2 == pytest.approx(frozen_shift_m(inclination_deg), abs=50)


@pytest.mark.parametrize(("height_m", "inclination_deg"), [(1000e3, 75), (550e3, 53)])
def test_j3_pushes_a_circle_out_and_j2_turns_it_around_the_frozen_orbit(height_m, inclination_deg):
    """From the force of J3 itself, averaged over one orbit, which SGP4 cannot show: it begins frozen.

    The push is how fast the eccentricity vector of the circle changes; its centre moves the other way. The
    centre then moves as `shift_south_m` says if the push is that of a circle around the frozen point.
    """
    radius_m = EARTH_RADIUS_EQUATOR_m + height_m
    along = np.linspace(0, 2 * np.pi, 360, endpoint=False)[:, None]
    inclination = np.radians(inclination_deg)
    to_node, to_north = np.array([1, 0, 0]), np.array([0, np.cos(inclination), np.sin(inclination)])
    up = np.cos(along) * to_node + np.sin(along) * to_north
    forward = -np.sin(along) * to_node + np.cos(along) * to_north
    speed_m_s = np.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / radius_m)

    force = j3_acceleration_m_s2(up * radius_m)
    upward, along_track = (force * up).sum(1, keepdims=True), (force * forward).sum(1, keepdims=True)
    push_per_s = ((2 * along_track * up - upward * forward) * speed_m_s * radius_m).mean(axis=0)
    push_m_per_day = push_per_s / EARTH_GRAVITATIONAL_PARAMETER_m3_s2 * radius_m * SECONDS_PER_DAY

    turned_rad_per_day = np.radians(apogee_drift_deg_per_day(radius_m, 0, inclination_deg))
    assert push_m_per_day @ to_north == pytest.approx(0, abs=1e-6)
    # An eccentricity that turns about a point to the north of it begins by moving along the line of nodes.
    assert push_m_per_day @ to_node == pytest.approx(
        turned_rad_per_day * frozen_shift_m(inclination_deg), rel=1e-6
    )
    half_turn_days = abs(np.pi / turned_rad_per_day)
    shifts_m = shift_south_m(height_m, inclination_deg, [0, half_turn_days, 2 * half_turn_days])
    assert shifts_m == pytest.approx([0, 2 * frozen_shift_m(inclination_deg), 0], abs=1e-6)


def j3_acceleration_m_s2(positions_m: np.ndarray) -> np.ndarray:
    """Return the pull of J3, the slope of its potential -mu J3 R^3 / r^4 (5 s^3 - 3 s) / 2 with s = z / r."""
    strength = EARTH_GRAVITATIONAL_PARAMETER_m3_s2 * EARTH_J3 * EARTH_RADIUS_EQUATOR_m**3
    radius_m = np.linalg.norm(positions_m, axis=1, keepdims=True)
    up = positions_m / radius_m
    s = up[:, 2:]
    outward = 4 * (5 * s**3 - 3 * s) / 2
    towards_north = (15 * s**2 - 3) / 2
    return strength / radius_m**5 * (outward * up - towards_north * (np.array([0, 0, 1]) - s * up))


def ellipse_tle(inclination_deg: float, eccentricity: float, turns_per_day: float) -> list[str]:
    """Return two-line elements for `EPOCH` with node and perigee at 0 and 270 degrees, and no air drag."""
    return [
        "1 00001U 25001A   25152.00000000  .00000000  00000-0  00000-0 0    00",
        f"2 00001 {inclination_deg:8.4f}   0.0000 {eccentricity * 1e7:07.0f} 270.0000   0.0000 "
        f"{turns_per_day:11.8f}000000",
    ]


def plane_and_apogee_deg(propagator) -> tuple[np.ndarray, np.ndarray]:
    """Return the ascending node and the direction of the apogee from it, in inertial axes, `[time]`.

    Every minute, from the positions a second before and after. The rate is all that matters, so the inertial
    axes are those that coincide with the Earth's at the epoch.
    """
    times_s = np.arange(0, NUM_DAYS * SECONDS_PER_DAY, 60.0)
    before, middle, after = (inertial_positions_m(propagator, times_s + step) for step in (-1, 0, 1))
    velocity = (after - before) / 2
    momentum = np.cross(middle, velocity)
    node = np.arctan2(momentum[:, 0], -momentum[:, 1])

    mu = 3.986004418e14
    to_perigee = np.cross(velocity, momentum) / mu - middle / np.linalg.norm(middle, axis=1)[:, None]
    node_axis = np.stack([np.cos(node), np.sin(node), np.zeros_like(node)], axis=-1)
    across_axis = np.cross(momentum / np.linalg.norm(momentum, axis=1)[:, None], node_axis)
    apogee = np.arctan2(-(to_perigee * across_axis).sum(-1), -(to_perigee * node_axis).sum(-1))
    return np.degrees(node), np.degrees(apogee)


def inertial_positions_m(propagator, times_s: np.ndarray) -> np.ndarray:
    x, y, z = propagator.positions_ecef(times_s)[:, 0].T
    turned = EARTH_ROTATION_RATE_rad_s * times_s
    return np.stack(
        [x * np.cos(turned) - y * np.sin(turned), x * np.sin(turned) + y * np.cos(turned), z], axis=-1
    )


def drift_deg_per_day(angle_deg: np.ndarray) -> float:
    """Return the slope of an angle that is sampled evenly over `NUM_DAYS`."""
    days = np.linspace(0, NUM_DAYS, len(angle_deg), endpoint=False)
    return np.polyfit(days, np.unwrap(angle_deg, period=360), 1)[0]
