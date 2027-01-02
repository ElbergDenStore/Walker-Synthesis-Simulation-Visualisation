import math
from datetime import UTC, datetime

import numpy as np
import pytest
from walkersim._core import Sgp4Cpu, Sgp4MeanElements

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import CRITICAL_INCLINATION_deg
from walkersim.geometry.repeating_ellipse import (
    RepeatingEllipse,
    eccentric_anomaly_rad,
    highest_eccentricity,
    mean_motion_rad_s,
    positions_over_earth_m,
    repeating_semi_major_axis_m,
    velocities_over_earth_m,
)
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.propagation import utc_epoch

EPOCH = datetime(2027, 1, 1, tzinfo=UTC)
TRACKS = [RepeatingTrack(1), RepeatingTrack(3, 2), RepeatingTrack(2), RepeatingTrack(4), RepeatingTrack(8)]


def positions_of(ellipse: RepeatingEllipse, mean_anomaly_deg: np.ndarray, node_deg: float) -> np.ndarray:
    mean_anomaly = np.radians(mean_anomaly_deg)
    return positions_over_earth_m(
        ellipse.semi_major_axis_m,
        ellipse.eccentricity,
        math.radians(ellipse.inclination_deg),
        math.radians(ellipse.argument_of_perigee_deg),
        math.radians(node_deg) - ellipse.track.days_per_turn * mean_anomaly,
        mean_anomaly,
    )


def test_the_eccentric_anomaly_solves_keplers_equation() -> None:
    eccentricity, mean_anomaly = np.meshgrid(np.linspace(0, 0.9, 91), np.linspace(-7, 20, 2000))
    eccentric = eccentric_anomaly_rad(mean_anomaly, eccentricity)
    assert np.abs(eccentric - eccentricity * np.sin(eccentric) - mean_anomaly).max() < 1e-13


@pytest.mark.parametrize("track", TRACKS, ids=str)
def test_a_circle_has_the_height_of_the_repeating_track(track: RepeatingTrack) -> None:
    for inclination_deg in (0.0, 50.0, 90.0, 120.0):
        height_m = repeating_semi_major_axis_m(track, 0.0, inclination_deg) - EARTH_RADIUS_EQUATOR_m
        assert height_m == pytest.approx(track.orbit_height_m(inclination_deg), abs=0.01)


@pytest.mark.parametrize("track", TRACKS, ids=str)
def test_the_position_over_the_earth_returns_after_all_turns(track: RepeatingTrack) -> None:
    ellipse = RepeatingEllipse(track, 0.3, 50.0, 200.0)
    first, last = positions_of(ellipse, np.array([20.0, 20.0 + 360 * track.turns]), 77.0)
    assert np.linalg.norm(last - first) < 1e-3
    assert np.linalg.norm(first) == pytest.approx(
        ellipse.semi_major_axis_m * (1 - 0.3 * math.cos(eccentric_anomaly_rad(math.radians(20), 0.3)))
    )


def test_the_apogee_is_over_the_latitude_of_the_inclination() -> None:
    ellipse = RepeatingEllipse(RepeatingTrack(2), 0.7, 63.0, 270.0)
    apogee_m = positions_of(ellipse, np.array([180.0]), 0.0)[0]
    assert np.linalg.norm(apogee_m) == pytest.approx(ellipse.apogee_height_m + EARTH_RADIUS_EQUATOR_m)
    assert math.degrees(math.asin(apogee_m[2] / np.linalg.norm(apogee_m))) == pytest.approx(63.0)


def test_velocities_are_the_change_of_the_positions() -> None:
    track, orbit = RepeatingTrack(3, 2), (3.2e7, 0.6, 1.1, 4.0)
    anomaly, step = np.linspace(0, 20, 50), 1e-5

    def position(mean_anomaly: np.ndarray) -> np.ndarray:
        return positions_over_earth_m(*orbit, 1.0 - track.days_per_turn * mean_anomaly, mean_anomaly)

    velocity = velocities_over_earth_m(track, *orbit, 1.0 - track.days_per_turn * anomaly, anomaly)
    difference = (position(anomaly + step) - position(anomaly - step)) / (2 * step)
    np.testing.assert_allclose(velocity, difference, atol=1.0, rtol=1e-7)


def sgp4_of(ellipse: RepeatingEllipse) -> Sgp4Cpu:
    angles = (ellipse.inclination_deg, 30.0, ellipse.argument_of_perigee_deg, 100.0)
    element = Sgp4MeanElements(
        float(mean_motion_rad_s(ellipse.semi_major_axis_m)), ellipse.eccentricity, *map(math.radians, angles)
    )
    return Sgp4Cpu([element], utc_epoch(EPOCH))


def test_sgp4_returns_over_the_same_place_after_one_repetition() -> None:
    """Turns of 3 hours, for which SGP4 knows the flattening and no Sun or Moon. Ten repetitions, in which the
    plane turns by 2.3 degrees: without that in the semi-major axis the track would be more than 200 km
    off."""
    ellipse = RepeatingEllipse(RepeatingTrack(8), 0.3, CRITICAL_INCLINATION_deg, 270.0)
    first, last = sgp4_of(ellipse).positions_ecef(np.array([0.0, 10 * ellipse.repeat_s]))[:, 0]
    assert np.linalg.norm(last - first) < 20e3


@pytest.mark.parametrize("track", TRACKS[:3], ids=str)
def test_sgp4_flies_long_ellipses_as_described_here(track: RepeatingTrack) -> None:
    """Deep-space orbits, with the pull of the Sun and the Moon, which moves a satellite by up to 180 km
    within one repetition of the longest ellipse (measured), 0.4 % of the semi-major axis."""
    ellipse = RepeatingEllipse(track, highest_eccentricity(track, 1000e3), CRITICAL_INCLINATION_deg, 270.0)
    anomaly_deg = np.linspace(100, 100 + 360 * track.turns, 400)
    seconds = np.radians(anomaly_deg - 100) / float(mean_motion_rad_s(ellipse.semi_major_axis_m))
    flown = sgp4_of(ellipse).positions_ecef(seconds)[:, 0]
    described = positions_of(ellipse, anomaly_deg, 0.0)
    allowed_m = 0.005 * ellipse.semi_major_axis_m
    distance_m = [np.linalg.norm(positions, axis=1) for positions in (flown, described)]
    assert np.abs(distance_m[0] - distance_m[1]).max() < allowed_m
    assert np.abs(flown[:, 2] - described[:, 2]).max() < allowed_m
