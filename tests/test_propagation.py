"""The Kepler propagator and the `gmst` frame: C++ against the NumPy twins, and the interface's promises."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import erfa
import numpy as np
import pytest
from walkersim._core import CircularOrbit, Propagator

from walkersim.propagation import kepler_propagator, utc_epoch, walker_delta_orbits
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

    propagator = kepler_propagator(orbits, epoch)
    twin_inertial = kepler.positions_inertial(orbits, seconds)
    rotations = earth_frame.inertial_to_ecef_gmst(utc_epoch(epoch), seconds)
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


def test_threads_get_the_same_positions_as_one_call() -> None:
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 75.0, 10, 20, 3), J2000)
    seconds = np.arange(0, 86400, 60.0)
    with ThreadPoolExecutor(4) as pool:
        blocks = list(pool.map(propagator.positions_ecef, np.array_split(seconds, 16)))
    np.testing.assert_array_equal(np.concatenate(blocks), propagator.positions_ecef(seconds))


def test_kepler_is_a_propagator_with_time_first() -> None:
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 75.0, 2, 3, 1), J2000)
    assert isinstance(propagator, Propagator)
    assert propagator.num_satellites == 6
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
