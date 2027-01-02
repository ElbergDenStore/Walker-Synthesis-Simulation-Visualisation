"""Coverage on an OpenCL device: every count equals that of the C++ kernel, also right at the limit.

The tests that need a device run on each one this machine has. An OpenCL driver for the processor (PoCL) will
do: it tests the results, not the speed of a GPU.
"""

from dataclasses import replace
from datetime import UTC, datetime

import numpy as np
import pytest

from walkersim import _core, gpu
from walkersim.backhaul import create_backhaul
from walkersim.config import BackhaulConfig, GroundStationConfig, load_preset
from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2, EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_service
from walkersim.propagation import create_propagator, kepler_propagator, walker_delta_orbits
from walkersim.reference.geodesy import geodetic_to_ecef
from walkersim.simulate import simulate
from walkersim.users import random_users

EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)

try:
    DEVICES = [device.name for device in gpu.devices()]
    WHY_NONE = "no OpenCL device: install a driver such as intel-opencl-icd or pocl-opencl-icd"
except LookupError as error:
    DEVICES, WHY_NONE = [], str(error)

on_every_device = pytest.mark.parametrize(
    "device", DEVICES or [pytest.param("none", marks=pytest.mark.skip(reason=WHY_NONE))]
)


def assert_same_counts(device: str, problem: tuple, **options) -> None:
    expected = _core.simulate_coverage(*problem, num_threads=2, **options)
    computed = gpu.coverage_kernel(device)(*problem, num_threads=2, **options)
    for name, values in expected.items():
        np.testing.assert_array_equal(computed[name], values, err_msg=name)


def random_problem(seed: int) -> tuple:
    """Return a constellation between 300 and 36 000 km, users anywhere, times in a month and a limit."""
    random = np.random.default_rng(seed)
    num_planes = int(random.integers(1, 9))
    orbits = walker_delta_orbits(
        orbit_height_m=np.exp(random.uniform(np.log(300e3), np.log(36_000e3))),
        inclination_deg=random.uniform(0, 180),
        num_planes=num_planes,
        sats_per_plane=int(random.integers(1, 12)),
        phasing=int(random.integers(num_planes)),
    )
    users = random_users((-90, 90), (-180, 180), 300, seed)
    propagator = create_propagator(["kepler", "sgp4"][seed % 2], orbits, EPOCH)
    times_s = np.sort(random.uniform(0, 30 * 86400, 500))
    return propagator, users.latitude_deg, users.longitude_deg, times_s, random.uniform(-5, 60)


def regional_problem(seed: int) -> tuple:
    """Return a problem with all users in one region and a satellite exactly at the limit of one of them.

    The device gets only the satellites that somebody in the region has a chance of seeing. One that is left
    out by mistake would be missing in the counts. Half of the regions are a single place, the others are up
    to 20 degrees wide.
    """
    random = np.random.default_rng(seed)
    orbits = walker_delta_orbits(np.exp(random.uniform(np.log(300e3), np.log(3000e3))), 80.0, 10, 20, 3)
    propagator = kepler_propagator(orbits, EPOCH)
    south_deg, west_deg = random.uniform(-90, 70), random.uniform(-180, 160)
    width_deg = [0, 20][seed % 2] * random.uniform()
    users = random_users((south_deg, south_deg + width_deg), (west_deg, west_deg + width_deg), 50, seed)
    times_s = np.sort(random.uniform(0, 86400, 2000))
    place = (propagator, users.latitude_deg, users.longitude_deg, times_s)
    elevation_deg = simulate_service(*place, 0.0).elevation_deg
    return *place, float(random.choice(elevation_deg[np.isfinite(elevation_deg)]))


def satellite_over_the_pole(height_m: float, user_latitude_deg: float) -> tuple:
    """Return a problem in which each user is exactly at the limit, up to rounding.

    One satellite stands over the North Pole, so it is equally high for all users on a parallel. That
    elevation is the limit.
    """
    orbital_period_s = (
        2 * np.pi * np.sqrt((EARTH_RADIUS_EQUATOR_m + height_m) ** 3 / EARTH_GRAVITATIONAL_PARAMETER_m3_s2)
    )
    propagator = kepler_propagator(walker_delta_orbits(height_m, 90.0, 1, 1, 0), EPOCH)
    longitude_deg = np.linspace(-180, 180, 1000)
    latitude_deg = np.full_like(longitude_deg, user_latitude_deg)
    over_the_pole_s = np.array([orbital_period_s / 4])
    any_limit_deg = 0.0
    service = simulate_service(propagator, latitude_deg, longitude_deg, over_the_pole_s, any_limit_deg)
    limit_deg = float(np.median(service.elevation_deg))
    return propagator, latitude_deg, longitude_deg, over_the_pole_s, limit_deg


@on_every_device
@pytest.mark.parametrize("seed", range(12))
def test_counts_equal_those_of_the_processor(device: str, seed: int) -> None:
    assert_same_counts(device, random_problem(seed))


@on_every_device
@pytest.mark.parametrize("seed", range(12))
def test_counts_are_equal_for_the_users_of_a_region(device: str, seed: int) -> None:
    assert_same_counts(device, regional_problem(seed))


@on_every_device
def test_blocks_do_not_change_the_counts(device: str) -> None:
    for time_steps_per_block in (1, 7, 499):
        assert_same_counts(device, random_problem(3), time_steps_per_block=time_steps_per_block)


@on_every_device
@pytest.mark.parametrize(("height_m", "user_latitude_deg"), [(500e3, 80), (1000e3, 75), (20_000e3, 40)])
def test_counts_are_equal_for_users_exactly_at_the_limit(
    device: str, height_m: float, user_latitude_deg: float
) -> None:
    problem = satellite_over_the_pole(height_m, user_latitude_deg)
    is_covered = _core.simulate_coverage(*problem)["sum_visible"] > 0
    assert 0.1 < is_covered.mean() < 0.9  # rounding in double precision puts users on both sides
    assert (gpu._gpu.visible_on_device(gpu.device_index(device), *problem) == gpu._gpu.UNDECIDED).all()
    assert_same_counts(device, problem)


@on_every_device
def test_the_device_is_right_wherever_it_decides(device: str) -> None:
    """Take as the limit, one after the other, elevations at which a satellite really stands."""
    propagator, latitude_deg, longitude_deg, times_s, _ = random_problem(4)
    place = (propagator, latitude_deg, longitude_deg, times_s)
    elevations_deg = simulate_service(*place, 0.0).elevation_deg
    limits_deg = np.random.default_rng(0).choice(elevations_deg[np.isfinite(elevations_deg)], 40)
    for limit_deg in limits_deg:
        in_double = simulate_service(*place, limit_deg).num_visible.T  # [time, ue], as on the device
        on_device = gpu._gpu.visible_on_device(gpu.device_index(device), *place, limit_deg)
        is_decided = on_device != gpu._gpu.UNDECIDED
        np.testing.assert_array_equal(on_device[is_decided], in_double[is_decided])
        assert 0 < (~is_decided).mean() < 0.01  # the satellite at the limit is among the undecided


@on_every_device
def test_only_satellites_with_backhaul_count(device: str) -> None:
    orbits = walker_delta_orbits(1000e3, 75.0, 4, 13, 2)
    station = GroundStationConfig(name="Svalbard", latitude_deg=78.2, longitude_deg=15.4)
    backhaul = create_backhaul(BackhaulConfig(ground_stations=(station,)), "delta", orbits, 4)
    users = random_users((40, 90), (-90, 90), 200, seed=1)
    times_s = np.arange(0, 86400, 60.0)
    problem = (kepler_propagator(orbits, EPOCH), users.latitude_deg, users.longitude_deg, times_s, 20.0)
    assert_same_counts(device, problem, backhaul=backhaul)


@on_every_device
def test_one_word_chooses_the_device(device: str) -> None:
    config = replace(load_preset("default_walker_star"), link=None)
    on_processor, on_device = simulate(config), simulate(config, device=device)
    assert on_device.summary == on_processor.summary
    assert (on_processor.device, on_device.device) == ("cpu", device)


def height_above_limit_m(satellites_m, users_m, up, sine_limit, number_type):
    """The formula of visibility.cl with every operation in one number type."""
    satellites_m, users_m, up = (values.astype(number_type) for values in (satellites_m, users_m, up))
    x, y, z = (satellites_m - users_m).T
    height_m = x * up[:, 0] + y * up[:, 1] + z * up[:, 2]
    return height_m - number_type(sine_limit) * np.sqrt(x * x + y * y + z * z)


@pytest.mark.parametrize("height_m", [300e3, 1000e3, 20_000e3])
@pytest.mark.parametrize("sine_limit", [-0.1, 0.0, 0.34, 0.99])
def test_single_precision_stays_within_the_bound(height_m: float, sine_limit: float) -> None:
    """The unit is e D of single_precision.hpp, where the bound of 20 is derived. The errors seen are smaller,
    because roundings rarely all go the same way; they must still be large enough to need the bound."""
    num_samples = 200_000
    random = np.random.default_rng(0)
    directions = random.normal(size=(num_samples, 3))
    directions /= np.linalg.norm(directions, axis=1, keepdims=True)
    satellites_m = (EARTH_RADIUS_EQUATOR_m + height_m) * directions
    latitude_deg = np.degrees(np.arcsin(random.uniform(-1, 1, num_samples)))
    longitude_deg = random.uniform(-180, 180, num_samples)
    users_m = geodetic_to_ecef(latitude_deg, longitude_deg, 0.0)
    up = (geodetic_to_ecef(latitude_deg, longitude_deg, 1e6) - users_m) / 1e6

    place = (satellites_m, users_m, up, sine_limit)
    error_m = np.abs(height_above_limit_m(*place, np.float32) - height_above_limit_m(*place, np.float64))
    unit_m = 2.0**-24 * (2 * EARTH_RADIUS_EQUATOR_m + height_m)
    assert 0.5 < error_m.max() / unit_m < 19.5


def test_an_unknown_device_is_refused_with_a_reason() -> None:
    with pytest.raises(LookupError, match="docs/gpu.md"):
        gpu.coverage_kernel("no such device")


def test_a_gpu_is_refused_for_what_it_cannot_do() -> None:
    with pytest.raises(ValueError, match="only counts"):
        simulate(load_preset("default_walker_star"), device="gpu")
