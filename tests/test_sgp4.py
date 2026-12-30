"""The SGP4 propagator against python-sgp4 and pyerfa, and the promises of the propagator interface.

python-sgp4 wraps the same code by Vallado, so these tests check how this project calls it: units, dates, axes
and threads.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import erfa
import numpy as np
import pytest
from sgp4.api import WGS72, Satrec
from sgp4.exporter import export_tle
from walkersim._core import Sgp4Cpu, Sgp4MeanElements

from tests.iau_2006_rotation import inertial_to_ecef_iau_2006
from tests.sgp4_mean_elements import mean_elements, teme_to_ecef
from walkersim import _core
from walkersim.constants import EARTH_ROTATION_RATE_rad_s
from walkersim.propagation import (
    EARTH_FRAMES,
    CircularOrbit,
    kepler_propagator,
    sgp4_propagator,
    sgp4_propagator_from_tle,
    utc_epoch,
    velocities_ecef,
    walker_delta_orbits,
)
from walkersim.reference.earth_frame import earth_rotation_angle_rad, uniform_rotation

EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)
JULIAN_DATE_1950 = 2433281.5
FIELDS = [
    "mean_motion_rad_s",
    "eccentricity",
    "inclination_rad",
    "ascending_node_rad",
    "argument_of_perigee_rad",
    "mean_anomaly_rad",
]


def python_satellite(elements: np.ndarray, epoch: datetime, drag: float = 0.0) -> Satrec:
    """Return python-sgp4's satellite for one row of mean elements in the order of FIELDS."""
    mean_motion, eccentricity, inclination, node, perigee, anomaly = elements
    date = utc_epoch(epoch)
    days = date.julian_day - JULIAN_DATE_1950 + date.day_fraction
    satellite = Satrec()
    satellite.sgp4init(
        WGS72, "i", 1, days, drag, 0, 0, eccentricity, perigee, inclination, anomaly, mean_motion * 60, node
    )
    return satellite


def random_elements(
    random: np.random.Generator, count: int, revolutions_per_day: tuple[float, float], max_eccentricity: float
) -> np.ndarray:
    """Return random mean elements, `[satellite, element]` in the order of FIELDS."""
    lowest = [revolutions_per_day[0] * 2 * np.pi / 86400, 0, 0, 0, 0, 0]
    highest = [revolutions_per_day[1] * 2 * np.pi / 86400, max_eccentricity, np.pi] + 3 * [2 * np.pi]
    return random.uniform(lowest, highest, (count, 6))


def random_tle_lines(random: np.random.Generator, count: int) -> list[str]:
    """Return two-line elements dated within three days of EPOCH, from low to beyond geostationary orbits."""
    low = random_elements(random, count // 2, (12, 15), max_eccentricity=0.02)
    high = random_elements(random, count - count // 2, (0.9, 6), max_eccentricity=0.3)
    lines = []
    for elements in np.concatenate([low, high]):
        date = EPOCH + timedelta(days=random.uniform(-3, 3))
        lines += export_tle(python_satellite(elements, date, drag=random.uniform(0, 1e-4)))
    return lines


def kernel_elements(
    orbits: list[CircularOrbit], epoch: _core.UtcEpoch, earth_frame: _core.UniformRotation | _core.Iau2006
) -> np.ndarray:
    """Return `[satellite, element]` in the order of FIELDS, as the C++ core computes it."""
    elements = _core.sgp4_mean_elements(orbits, epoch, earth_frame)
    return np.array([[getattr(satellite, field) for field in FIELDS] for satellite in elements])


@pytest.mark.parametrize("seed", range(5))
def test_two_line_elements_equal_python_sgp4(seed: int) -> None:
    random = np.random.default_rng(seed)
    lines = random_tle_lines(random, 20)
    seconds = random.uniform(-86400, 86400, 40)

    positions = sgp4_propagator_from_tle(lines, EPOCH).positions_teme(seconds)

    date = utc_epoch(EPOCH)
    for index, pair in enumerate(zip(lines[::2], lines[1::2], strict=True)):
        errors, expected_km, _ = Satrec.twoline2rv(*pair).sgp4_array(
            np.full(len(seconds), date.julian_day), date.day_fraction + seconds / 86400
        )
        assert not errors.any()
        # 100 micrometres is 14 ns of motion: python-sgp4 rounds the date of an element to 8 decimals of a day
        # after reading it, which removes a rounding error of a few nanoseconds that is kept here.
        np.testing.assert_allclose(positions[:, index], expected_km * 1000, rtol=0, atol=100e-6)


@pytest.mark.parametrize("seed", range(5))
def test_mean_elements_equal_python_sgp4(seed: int) -> None:
    random = np.random.default_rng(seed)
    elements = random_elements(random, 30, (12, 15.5), max_eccentricity=2e-3)
    epoch = EPOCH + timedelta(days=random.uniform(-3000, 3000))
    seconds = random.uniform(-86400, 86400, 40)

    propagator = Sgp4Cpu([Sgp4MeanElements(*row) for row in elements], utc_epoch(epoch))
    positions = propagator.positions_teme(seconds)

    # python-sgp4 is asked by minutes since the elements. Asked by date, it would lose a millimetre, because
    # it stores the date of such elements in one number.
    for index, row in enumerate(elements):
        satellite = python_satellite(row, epoch)
        results = [satellite.sgp4_tsince(time / 60) for time in seconds]
        assert all(error == 0 for error, _, _ in results)
        expected_m = np.array([position_km for _, position_km, _ in results]) * 1000
        np.testing.assert_allclose(positions[:, index], expected_m, rtol=0, atol=10e-6)


def test_velocities_equal_python_sgp4() -> None:
    """python-sgp4 gives velocities in TEME. Turned to Earth-fixed axes, they lose the Earth's rotation.

    SGP4's own velocity leaves out small terms and is not exactly the derivative of its position: the two
    differ by up to 0.1 m/s of 7 km/s, a direction of 1e-5 rad.
    """
    elements = random_elements(np.random.default_rng(0), 30, (12, 15.5), max_eccentricity=2e-3)
    seconds = np.arange(0, 86400, 1777.0)
    propagator = Sgp4Cpu([Sgp4MeanElements(*row) for row in elements], utc_epoch(EPOCH))
    rotations = teme_to_ecef(utc_epoch(EPOCH), seconds)
    satellites = [python_satellite(row, EPOCH) for row in elements]
    teme_km_s = np.array([[each.sgp4_tsince(time / 60)[2] for each in satellites] for time in seconds])
    earth_rotation_rad_s = [0, 0, EARTH_ROTATION_RATE_rad_s]
    rotation_m_s = np.cross(earth_rotation_rad_s, propagator.positions_ecef(seconds))
    expected_m_s = np.einsum("tij,tsj->tsi", rotations, teme_km_s) * 1000 - rotation_m_s
    np.testing.assert_allclose(velocities_ecef(propagator, seconds), expected_m_s, rtol=0, atol=0.15)


@pytest.mark.parametrize("earth_frame", EARTH_FRAMES)
@pytest.mark.parametrize("seed", range(5))
def test_designed_orbits_become_the_same_mean_elements_as_in_the_twin(seed: int, earth_frame: str) -> None:
    random = np.random.default_rng(seed)
    orbits = [
        CircularOrbit(random.uniform(6.8e6, 8.5e6), *random.uniform([0.1, 0, 0], [3.0, 6.28, 6.28]))
        for _ in range(30)
    ]
    epoch = utc_epoch(EPOCH + timedelta(days=random.uniform(-3000, 3000)))

    kernel = kernel_elements(orbits, epoch, EARTH_FRAMES[earth_frame](epoch))

    if earth_frame == "iau_2006":
        inertial_to_ecef = inertial_to_ecef_iau_2006(epoch, np.zeros(1))[0]
    else:
        inertial_to_ecef = uniform_rotation(earth_rotation_angle_rad(epoch), 0, np.zeros(1))[0]
    twin = mean_elements(orbits, epoch, inertial_to_ecef)
    np.testing.assert_allclose(kernel[:, 0], twin[:, 0], rtol=1e-12)
    # Angles are compared as directions. The twin's precession-nutation series differ by up to 1e-9
    # (test_iau_2006_equals_pyerfa), which 1 / sin(inclination), up to 10 here, magnifies.
    np.testing.assert_allclose(np.exp(1j * kernel[:, 1:]), np.exp(1j * twin[:, 1:]), rtol=0, atol=2e-8)


def test_from_the_equator_of_date_only_the_nodes_shift() -> None:
    """SGP4's axes have the same equator, and x at the point from which sidereal time counts: 0.3257 degrees
    from the origin of the Earth rotation angle in 2025. The inclination stays what the designer said."""
    orbits = walker_delta_orbits(1000e3, 75.0, 4, 13, 2) + walker_delta_orbits(1000e3, 90.0, 4, 13, 2)
    date = utc_epoch(EPOCH)
    _, _, inclination, node, along_orbit, _ = kernel_elements(orbits, date, _core.equator_of_date(date)).T

    shift = erfa.gmst82(date.julian_day, date.day_fraction) - erfa.era00(date.julian_day, date.day_fraction)
    assert np.degrees(shift) == pytest.approx(0.3257, abs=1e-4)
    expected = np.array([[o.ascending_node_rad + shift, o.argument_of_latitude_rad] for o in orbits]).T
    np.testing.assert_allclose(inclination, [o.inclination_rad for o in orbits], rtol=0, atol=1e-15)
    np.testing.assert_allclose(np.exp(1j * node), np.exp(1j * expected[0]), rtol=0, atol=1e-14)
    np.testing.assert_allclose(np.exp(1j * along_orbit), np.exp(1j * expected[1]), rtol=0, atol=1e-14)


@pytest.mark.parametrize("earth_frame", EARTH_FRAMES)
def test_both_propagators_start_over_the_same_place(earth_frame: str) -> None:
    """At the epoch, SGP4 moves a satellite by up to 15 km within its orbit from its averaged place. On
    average over a constellation nothing of that is left, but a shift of the nodes would be, 42 km for
    0.3257 degrees.
    """
    orbits = walker_delta_orbits(1000e3, 75.0, 4, 13, 2)
    kepler_m = kepler_propagator(orbits, EPOCH, earth_frame).positions_ecef([0.0])[0]
    sgp4_m = sgp4_propagator(orbits, EPOCH, earth_frame).positions_ecef([0.0])[0]
    assert np.linalg.norm(sgp4_m - kepler_m, axis=-1).max() < 20e3
    turn_rad = np.angle(sgp4_m @ [1, 1j, 0]) - np.angle(kepler_m @ [1, 1j, 0])
    assert abs(np.angle(np.exp(1j * turn_rad).mean())) * orbits[0].radius_m < 1e3


def test_ecef_is_teme_turned_by_the_sidereal_time() -> None:
    seconds = np.arange(0, 86400, 600.0)
    propagator = sgp4_propagator(walker_delta_orbits(1000e3, 75.0, 4, 13, 2), EPOCH)
    rotations = teme_to_ecef(utc_epoch(EPOCH), seconds)
    expected = np.einsum("tij,tsj->tsi", rotations, propagator.positions_teme(seconds))
    np.testing.assert_allclose(propagator.positions_ecef(seconds), expected, rtol=0, atol=1e-6)


def test_threads_get_the_same_positions_as_one_call() -> None:
    # High orbits matter here: for them SGP4 keeps intermediate results from one time to the next.
    propagator = sgp4_propagator_from_tle(random_tle_lines(np.random.default_rng(1), 40), EPOCH)
    seconds = np.arange(-86400, 86400, 120.0)
    blocks = np.random.default_rng(2).permutation(len(seconds)).reshape(32, -1)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(propagator.positions_ecef, seconds[blocks]))
    np.testing.assert_array_equal(np.array(results), propagator.positions_ecef(seconds)[blocks])


def test_sgp4_is_a_propagator_with_time_first() -> None:
    propagator = sgp4_propagator(walker_delta_orbits(1000e3, 75.0, 2, 3, 1), EPOCH)
    assert isinstance(propagator, _core.Propagator)
    assert propagator.num_sats == 6
    assert propagator.positions_ecef([0.0, 10.0]).shape == (2, 6, 3)


def test_names_in_a_two_line_element_file_are_skipped() -> None:
    line1, line2 = random_tle_lines(np.random.default_rng(0), 1)
    file_lines = ["ONEWEB-0001\n", line1 + "\n", line2 + "\n"]
    assert sgp4_propagator_from_tle(file_lines, EPOCH).num_sats == 1


def test_lines_that_are_not_two_line_elements_are_refused() -> None:
    line1, line2 = random_tle_lines(np.random.default_rng(0), 1)
    with pytest.raises(ValueError, match="not a two-line element"):
        sgp4_propagator_from_tle([line1, line2[:60]], EPOCH)
    with pytest.raises(ValueError, match="not a two-line element"):
        sgp4_propagator_from_tle([line2, line1], EPOCH)


def test_an_orbit_below_the_ground_is_an_error() -> None:
    with pytest.raises(RuntimeError, match="satellite 1: error 6"):
        sgp4_propagator([CircularOrbit(7.4e6, 1, 0, 0), CircularOrbit(6.3e6, 1, 0, 0)], EPOCH)
