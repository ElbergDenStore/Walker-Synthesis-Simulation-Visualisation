"""The axes in which orbits are given and how the Earth turns in them: against pyerfa, and what they mean."""

from datetime import UTC, datetime, timedelta
from typing import get_args

import erfa
import numpy as np
import pytest
from walkersim._core import CircularOrbit, Iau2006, UtcEpoch

from tests.iau_2006_rotation import TERRESTRIAL_TIME_MINUS_UTC_s, inertial_to_ecef_iau_2006
from walkersim import _core
from walkersim.config.simulation import EarthFrameName
from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2, EARTH_ROTATION_RATE_rad_s
from walkersim.coverage import find_first_gap
from walkersim.propagation import (
    EARTH_FRAMES,
    earth_frame_at,
    kepler_propagator,
    utc_epoch,
    walker_delta_orbits,
)
from walkersim.reference.earth_frame import earth_rotation_angle_rad, uniform_rotation

EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)
ORBIT_RADIUS_m = 7_378_137.0


def random_epoch(random: np.random.Generator) -> UtcEpoch:
    """Return a date between 1992 and 2041."""
    return utc_epoch(datetime(2000, 1, 1, 12, tzinfo=UTC) + timedelta(days=random.uniform(-3000, 15000)))


def matrices(frame: _core.UniformRotation | Iau2006, seconds_since_epoch: np.ndarray) -> np.ndarray:
    """Return the kernel's matrices, `[time, 3, 3]`."""
    return np.array([_core.inertial_to_ecef(frame, time) for time in seconds_since_epoch])


def test_registry_and_configuration_know_the_same_frames() -> None:
    assert tuple(EARTH_FRAMES) == get_args(EarthFrameName)


def test_an_unknown_frame_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown Earth frame 'gmst', known are: equator_of_date, iau_2006"):
        earth_frame_at(EPOCH, "gmst")


@pytest.mark.parametrize("seed", range(10))
def test_equator_of_date_is_the_earth_rotation_angle(seed: int) -> None:
    random = np.random.default_rng(seed)
    epoch = random_epoch(random)
    seconds = random.uniform(-86400, 86400, 40)
    kernel = _core.equator_of_date(epoch)

    # An angle of up to 27 turns, of which a double keeps 13 digits after the point.
    assert earth_rotation_angle_rad(epoch) == pytest.approx(kernel.angle_at_epoch_rad, abs=1e-13)
    assert kernel.rate_rad_s == EARTH_ROTATION_RATE_rad_s
    twin = uniform_rotation(kernel.angle_at_epoch_rad, kernel.rate_rad_s, seconds)
    np.testing.assert_allclose(matrices(kernel, seconds), twin, rtol=0, atol=1e-13)

    # pyerfa computes the angle anew for every date, from another combination of whole and part days.
    angles = erfa.era00(epoch.julian_day, epoch.day_fraction + seconds / 86400)
    of_every_date = erfa.rz(angles, np.eye(3))
    np.testing.assert_allclose(matrices(kernel, seconds), of_every_date, rtol=0, atol=1e-12)


@pytest.mark.parametrize("seed", range(10))
def test_iau_2006_equals_pyerfa(seed: int) -> None:
    random = np.random.default_rng(seed)
    epoch = random_epoch(random)
    seconds = random.uniform(-86400, 86400, 40)
    kernel = matrices(Iau2006(epoch), seconds)

    # The twin uses other series, which agree to a few millionths of an arcsecond.
    np.testing.assert_allclose(kernel, inertial_to_ecef_iau_2006(epoch, seconds), rtol=0, atol=1e-9)

    # The same series as the kernel, in one call.
    ut1 = epoch.day_fraction + seconds / 86400
    tt = ut1 + TERRESTRIAL_TIME_MINUS_UTC_s / 86400
    same_series = erfa.c2t06a(epoch.julian_day, tt, epoch.julian_day, ut1, 0, 0)
    np.testing.assert_allclose(kernel, same_series, rtol=0, atol=1e-13)


@pytest.mark.parametrize("seed", range(5))
def test_equator_of_date_is_iau_2006_without_precession_and_nutation(seed: int) -> None:
    random = np.random.default_rng(seed)
    epoch = random_epoch(random)
    seconds = random.uniform(-86400, 86400, 20)
    ut1 = epoch.day_fraction + seconds / 86400
    tt = ut1 + TERRESTRIAL_TIME_MINUS_UTC_s / 86400
    whole = erfa.c2t06a(epoch.julian_day, tt, epoch.julian_day, ut1, 0, 0)
    precession_and_nutation = erfa.c2i06a(epoch.julian_day, tt)
    daily_turn = whole @ precession_and_nutation.swapaxes(-1, -2)
    # What else is in the whole is the drift of the origin of longitude, 47e-6 arcseconds a century.
    np.testing.assert_allclose(
        matrices(_core.equator_of_date(epoch), seconds), daily_turn, rtol=0, atol=1.5e-10
    )


def smallest_distance_to_the_pole_deg(ascending_node_deg: float, earth_frame: str) -> float:
    """Return how close an orbit with an inclination of 90 degrees comes to the Earth's North Pole."""
    orbit = CircularOrbit(ORBIT_RADIUS_m, np.pi / 2, np.radians(ascending_node_deg), 0)
    quarter_period_s = np.pi / 2 / np.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / ORBIT_RADIUS_m**3)
    times_s = quarter_period_s + np.arange(-5, 5.01, 0.05)
    x, y, z = kepler_propagator([orbit], EPOCH, earth_frame).positions_ecef(times_s)[:, 0].T
    return np.degrees(np.arctan2(np.hypot(x, y), z)).min()


def test_a_polar_orbit_passes_over_the_pole_in_the_axes_of_the_date_only() -> None:
    """Since 2000 the Earth's axis has moved by 0.1417 degrees, almost along the x axis of the GCRF. So a
    plane with its node at 90 degrees misses the pole by all of that, and one at 0 degrees by next to
    nothing."""
    nodes_deg = range(0, 180, 15)
    of_date = [smallest_distance_to_the_pole_deg(node, "equator_of_date") for node in nodes_deg]
    assert max(of_date) < 1e-9
    celestial = [smallest_distance_to_the_pole_deg(node, "iau_2006") for node in nodes_deg]
    assert max(celestial) == celestial[6] == pytest.approx(0.1417, abs=1e-4)
    assert min(celestial) == celestial[0] < 0.003


@pytest.mark.parametrize("year", range(2000, 2041, 5))
def test_the_motion_of_the_axis_that_equator_of_date_leaves_out(year: int) -> None:
    """Take the same orbit in both models, equal at the epoch. Within the 16.4 days of the longest
    simulation of a search they drift apart by less than 60 m, which is the way the Earth's axis has
    gone."""
    epoch = utc_epoch(datetime(year, 1, 1, tzinfo=UTC))
    seconds = np.arange(0, 17) * 86400.0
    turned = matrices(_core.equator_of_date(epoch), seconds)
    with_axis_motion = matrices(Iau2006(epoch), seconds)
    since_epoch = turned @ turned[0].T - with_axis_motion @ with_axis_motion[0].T
    distance_m = np.linalg.norm(since_epoch, ord=2, axis=(1, 2)) * ORBIT_RADIUS_m
    assert distance_m.max() < 60
    assert distance_m[1] < 6


def test_the_same_shift_of_every_node_only_turns_the_picture() -> None:
    """Where on the equator the nodes count from does not matter for coverage: a constellation with all
    nodes shifted by an angle serves the user who stands that much further east as the first one serves the
    user here. The angle taken is the one between the x axes of `equator_of_date` and of SGP4."""
    shift_deg = 0.325655977
    orbits = walker_delta_orbits(1000e3, 76.0, 4, 13, 2)
    shifted = [
        CircularOrbit(
            orbit.radius_m,
            orbit.inclination_rad,
            orbit.ascending_node_rad + np.radians(shift_deg),
            orbit.argument_of_latitude_rad,
        )
        for orbit in orbits
    ]
    latitude_deg, longitude_deg = (
        grid.ravel() for grid in np.meshgrid(np.arange(55.0, 84.0), np.arange(0.0, 360.0, 3.0))
    )
    times_s = np.arange(0, 86400, 60.0)
    here = find_first_gap(kepler_propagator(orbits, EPOCH), latitude_deg, longitude_deg, times_s, 20.0)
    further_east = find_first_gap(
        kepler_propagator(shifted, EPOCH), latitude_deg, longitude_deg + shift_deg, times_s, 20.0
    )
    assert (here.time_step, here.ue) == (further_east.time_step, further_east.ue)
    assert here.best_elevation_deg == pytest.approx(further_east.best_elevation_deg, abs=1e-9)
