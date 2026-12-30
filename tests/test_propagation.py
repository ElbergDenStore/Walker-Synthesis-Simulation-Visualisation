"""The Kepler propagator and the Earth frames: C++ against their twins, and the interface's promises."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import get_args

import erfa
import numpy as np
import pytest
from walkersim._core import CircularOrbit, Propagator

from tests.iau_2006_rotation import TERRESTRIAL_TIME_MINUS_UTC_s, inertial_to_ecef_iau_2006
from walkersim import _core
from walkersim.config.simulation import EarthFrameName, PropagatorName
from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2, EARTH_ROTATION_RATE_rad_s
from walkersim.propagation import (
    PROPAGATORS,
    create_propagator,
    kepler_propagator,
    utc_epoch,
    velocities_ecef,
    walker_delta_orbits,
)
from walkersim.reference import earth_frame, kepler

J2000 = datetime(2000, 1, 1, 12, tzinfo=UTC)


def random_orbits(random: np.random.Generator, count: int) -> list[CircularOrbit]:
    return [
        CircularOrbit(
            radius_m=random.uniform(6.6e6, 4.3e7),
            inclination_rad=random.uniform(0, np.pi),
            ascending_node_rad=random.uniform(0, 2 * np.pi),
            argument_of_latitude_rad=random.uniform(0, 2 * np.pi),
        )
        for _ in range(count)
    ]


@pytest.mark.parametrize("seed", range(10))
def test_kernel_equals_twin(seed: int) -> None:
    random = np.random.default_rng(seed)
    orbits = random_orbits(random, 30)
    seconds = random.uniform(-86400, 86400, 40)
    epoch = J2000 + timedelta(days=random.uniform(-3000, 15000))

    propagator = kepler_propagator(orbits, epoch, earth_frame="sidereal_rotation")
    twin_inertial = kepler.positions_inertial(orbits, seconds)
    rotations = earth_frame.inertial_to_ecef_sidereal_rotation(utc_epoch(epoch), seconds)
    twin_ecef = kepler.positions_ecef(orbits, seconds, rotations)

    # The tolerance is relative to the orbit radius: a coordinate that passes through zero has no scale.
    radius_m = np.array([orbit.radius_m for orbit in orbits])[None, :, None]
    assert (np.abs(propagator.positions_inertial(seconds) - twin_inertial) / radius_m).max() < 1e-12

    # The sidereal angle counts every turn of the Earth since J2000, up to about 1e5 rad here. A double holds
    # such an angle to about 2e-16 times its size, so two correct programs that round it at different steps
    # disagree by that much in direction (decision D26). Four roundings are allowed for.
    days_since_j2000 = abs((epoch - J2000).total_seconds()) / 86400 + 1
    sidereal_angle_rad = 2 * np.pi * 1.0027379 * days_since_j2000
    tolerance = 1e-12 + 4 * np.finfo(float).eps * sidereal_angle_rad
    assert (np.abs(propagator.positions_ecef(seconds) - twin_ecef) / radius_m).max() < tolerance


@pytest.mark.parametrize("seed", range(10))
def test_iau_2006_frame_equals_pyerfa(seed: int) -> None:
    random = np.random.default_rng(seed)
    epoch = utc_epoch(J2000 + timedelta(days=random.uniform(-3000, 15000)))
    seconds = random.uniform(-86400, 86400, 40)
    earth = _core.EarthFrame(_core.EarthFrameModel.iau_2006, epoch)
    kernel = np.array([_core.inertial_to_ecef(earth, time) for time in seconds])

    # The twin uses other series, which agree to a few millionths of an arcsecond.
    np.testing.assert_allclose(kernel, inertial_to_ecef_iau_2006(epoch, seconds), rtol=0, atol=1e-9)

    # The same series as the kernel, in one call.
    ut1 = epoch.day_fraction + seconds / 86400
    tt = ut1 + TERRESTRIAL_TIME_MINUS_UTC_s / 86400
    same_series = erfa.c2t06a(epoch.julian_day, tt, epoch.julian_day, ut1, 0, 0)
    np.testing.assert_allclose(kernel, same_series, rtol=0, atol=1e-13)


def test_propagator_applies_the_iau_2006_frame() -> None:
    epoch = datetime(2025, 6, 1, 12, tzinfo=UTC)
    seconds = np.arange(0, 86400, 1200.0)
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 75.0, 4, 13, 2), epoch, earth_frame="iau_2006")
    rotations = inertial_to_ecef_iau_2006(utc_epoch(epoch), seconds)
    expected = np.einsum("tij,tsj->tsi", rotations, propagator.positions_inertial(seconds))
    np.testing.assert_allclose(propagator.positions_ecef(seconds), expected, rtol=0, atol=1e-3)


@pytest.mark.parametrize("name", get_args(EarthFrameName))
def test_velocity_is_that_of_a_circular_orbit(name: str) -> None:
    """A satellite moves towards the place where it is a quarter of an orbit later, with the speed sqrt(mu /
    r). That is its inertial velocity; seen from the turning Earth, the speed of the Earth's rotation is
    missing."""
    orbits = walker_delta_orbits(1000e3, 75.0, 4, 13, 2)
    propagator = kepler_propagator(orbits, J2000, name)
    seconds = np.arange(0, 86400, 677.0)
    radius_m = orbits[0].radius_m
    angular_rate_rad_s = np.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / radius_m**3)
    earth = _core.EarthFrame(_core.EarthFrameModel[name], utc_epoch(J2000))
    rotations = np.array([_core.inertial_to_ecef(earth, time) for time in seconds])
    quarter_orbit_later_m = propagator.positions_inertial(seconds + np.pi / 2 / angular_rate_rad_s)
    inertial_m_s = angular_rate_rad_s * np.einsum("tij,tsj->tsi", rotations, quarter_orbit_later_m)

    from_earth_m_s = velocities_ecef(propagator, seconds)
    positions_m = propagator.positions_ecef(seconds)
    rotation_m_s = np.cross([0, 0, EARTH_ROTATION_RATE_rad_s], positions_m)
    # The error of the difference over one second, (n / 2)^2 / 6 = 4e-8 of 7.4 km/s, measured 0.32 mm/s
    np.testing.assert_allclose(from_earth_m_s + rotation_m_s, inertial_m_s, rtol=0, atol=1e-3)


def test_threads_get_the_same_positions_as_one_call() -> None:
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 75.0, 10, 20, 3), J2000)
    seconds = np.arange(0, 86400, 60.0)
    with ThreadPoolExecutor(4) as pool:
        blocks = list(pool.map(propagator.positions_ecef, np.array_split(seconds, 16)))
    np.testing.assert_array_equal(np.concatenate(blocks), propagator.positions_ecef(seconds))


def test_kepler_is_a_propagator_with_time_first() -> None:
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 75.0, 2, 3, 1), J2000)
    assert isinstance(propagator, Propagator)
    assert propagator.num_sats == 6
    assert propagator.positions_ecef([0.0, 10.0]).shape == (2, 6, 3)


@pytest.mark.parametrize(
    "date",
    [datetime(2025, 6, 1, 12), datetime(1999, 12, 31, 23, 59, 59, 999999), datetime(2026, 5, 20, 6, 1)],
)
def test_epoch_is_the_julian_date(date: datetime) -> None:
    epoch = utc_epoch(date.replace(tzinfo=UTC))
    seconds = date.second + date.microsecond / 1e6
    day, fraction = erfa.dtf2d("UTC", date.year, date.month, date.day, date.hour, date.minute, seconds)
    assert (epoch.julian_day - day) + (epoch.day_fraction - fraction) == pytest.approx(0, abs=1e-15)


def test_epoch_without_time_zone_is_refused() -> None:
    with pytest.raises(ValueError, match="time zone"):
        utc_epoch(datetime(2025, 6, 1, 12))


def test_registry_and_configuration_know_the_same_propagators() -> None:
    assert set(PROPAGATORS) == set(get_args(PropagatorName))


@pytest.mark.parametrize("name", PROPAGATORS)
def test_every_propagator_keeps_the_promises_of_the_interface(name: str) -> None:
    orbits = walker_delta_orbits(1000e3, 75.0, 3, 5, 1)
    propagator = create_propagator(name, orbits, J2000)
    assert isinstance(propagator, Propagator)
    assert propagator.num_sats == 15

    times_s = np.arange(0.0, 6000.0, 60.0)
    positions_m = propagator.positions_ecef(times_s)
    assert positions_m.shape == (100, 15, 3)
    height_m = np.linalg.norm(positions_m, axis=-1) - 6378137.0
    assert np.abs(height_m - 1000e3).max() < 20e3

    # any order of times, and calls from several threads at once
    np.testing.assert_array_equal(propagator.positions_ecef(times_s[::-1]), positions_m[::-1])
    with ThreadPoolExecutor(4) as threads:
        for result in threads.map(propagator.positions_ecef, [times_s] * 8):
            np.testing.assert_array_equal(result, positions_m)

    # The velocities follow from the positions, so every propagator has them.
    velocities_m_s = velocities_ecef(propagator, times_s)
    next_m = propagator.positions_ecef(times_s + 0.01)
    np.testing.assert_allclose(velocities_m_s, (next_m - positions_m) / 0.01, rtol=0, atol=0.1)


def test_unknown_propagator_or_impossible_earth_frame_is_refused() -> None:
    orbits = walker_delta_orbits(1000e3, 75.0, 1, 1, 0)
    with pytest.raises(ValueError, match="unknown propagator 'j2', known are: kepler"):
        create_propagator("j2", orbits, J2000)
    with pytest.raises(
        ValueError, match="'sgp4' has its own Earth frame and cannot use earth_frame 'sidereal_rotation'"
    ):
        create_propagator("sgp4", orbits, J2000, "sidereal_rotation")
