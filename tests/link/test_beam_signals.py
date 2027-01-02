"""The serving beam, its signal and the interference: the kernel against its twin, and cases known by hand."""

import dataclasses
from datetime import UTC, datetime

import numpy as np
import pytest
from walkersim._core import CircularOrbit, KeplerCpu, UniformRotation

from tests.link.beam_grids import GRIDS, ORBIT_HEIGHT_m, grid_of
from walkersim.config import load_preset
from walkersim.coverage import NO_SATELLITE, simulate_service
from walkersim.geodesy import ecef_to_geodetic
from walkersim.link.beams import NO_BEAM
from walkersim.link.kernels import beam_signals
from walkersim.propagation import kepler_propagator, velocities_ecef, walker_star_orbits
from walkersim.reference import beam_signals as twin
from walkersim.reference.receive_antenna import dish_relative_gain, flat_array_relative_gain

EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)
LINK = load_preset("default_walker_delta").link
RADIUS_m = 6378137.0 + ORBIT_HEIGHT_m

# Relative to the strongest beam, as in test_beam_gain.py. The positions, about 1e7 m, are rounded to 1e-9 m,
# which moves (u, v) by up to 1e-15 at 1000 km, and that is multiplied by the phase's slope of up to 100.
POWER_TOLERANCE = 1e-11


def random_users(seed: int, count: int) -> tuple[np.ndarray, np.ndarray]:
    random = np.random.default_rng(seed)
    return random.uniform(50, 89, count), random.uniform(-180, 180, count)


@pytest.mark.parametrize("interference", ["all_satellites", "serving_satellite", "none"])
@pytest.mark.parametrize("has_dish", [False, True])
@pytest.mark.parametrize("grid_name", GRIDS)
def test_kernel_equals_twin(grid_name: str, has_dish: bool, interference: str) -> None:
    grid = GRIDS[grid_name]()
    link = dataclasses.replace(
        LINK,
        rx_antenna="dish" if has_dish else "flat_array",
        rx_gain_dBi=12,
        resource_utilisation=0.7,
        interference=interference,
    )
    propagator = kepler_propagator(walker_star_orbits(ORBIT_HEIGHT_m, 88, 4, 9, 50, 20), EPOCH)
    times_s = np.arange(5) * 611.0
    users = random_users(len(grid_name), 12)
    service = simulate_service(propagator, *users, times_s, 20)
    assert (service.serving_satellite == NO_SATELLITE).any() and (service.num_visible > 1).any()

    kernel = beam_signals(propagator, grid, link, *users, times_s, service.serving_satellite)
    expected = twin.beam_signals(
        propagator.positions_ecef(times_s),
        velocities_ecef(propagator, times_s),
        grid,
        link,
        *users,
        service.serving_satellite,
    )

    np.testing.assert_array_equal(kernel.serving_beam, expected.serving_beam)
    for field in ("carrier_EIRP_density_dBm_Hz", "interference_EIRP_density_dBm_Hz"):
        actual, wanted = (
            10 ** ((getattr(signals, field) - grid.EIRP_density_dBm_Hz.max()) / 10)
            for signals in (kernel, expected)
        )
        np.testing.assert_allclose(actual, wanted, rtol=0, atol=POWER_TOLERANCE, err_msg=field)


def test_threads_change_nothing_and_cells_without_a_satellite_have_no_link() -> None:
    propagator = kepler_propagator(walker_star_orbits(ORBIT_HEIGHT_m, 90, 3, 8, 50, 20), EPOCH)
    times_s = np.arange(0, 6000, 20.0)  # more than one block of time steps
    users = random_users(1, 40)
    serving = simulate_service(propagator, *users, times_s, 20).serving_satellite
    inputs = (propagator, GRIDS["61 beams"](), LINK, *users, times_s, serving)
    one, four = beam_signals(*inputs, num_threads=1), beam_signals(*inputs, num_threads=4)
    for field in dataclasses.fields(one):
        np.testing.assert_array_equal(getattr(one, field.name), getattr(four, field.name))

    has_no_link = serving == NO_SATELLITE
    assert 0 < has_no_link.mean() < 1
    np.testing.assert_array_equal(one.serving_beam == NO_BEAM, has_no_link)
    np.testing.assert_array_equal(np.isnan(one.carrier_EIRP_density_dBm_Hz), has_no_link)
    np.testing.assert_array_equal(np.isnan(one.interference_EIRP_density_dBm_Hz), has_no_link)


def signals_of_equatorial_satellites(angles_deg: list[float], grid, link, serving: int = 0):
    """Return the signals of a user on the equator, straight below a satellite at 0 degrees, from satellites
    that stand this far east of it on the same equatorial orbit."""
    orbits = [CircularOrbit(RADIUS_m, 0, 0, np.radians(angle)) for angle in angles_deg]
    propagator = kepler_propagator(orbits, EPOCH)
    below = kepler_propagator([CircularOrbit(RADIUS_m, 0, 0, 0)], EPOCH)
    latitude_deg, longitude_deg, _ = ecef_to_geodetic(below.positions_ecef([0.0])[0])
    return beam_signals(
        propagator, grid, link, latitude_deg, longitude_deg, np.zeros(1), np.array([[serving]])
    )


def test_beams_lie_along_and_across_the_flight() -> None:
    """The satellite flies east. One that is still west of the user sees it ahead, at positive u."""
    ahead_behind_across = grid_of([0.4, -0.4, 0, 0], [0, 0, 0.4, -0.4])
    for angle_deg, beam in [(-5, 0), (5, 1)]:
        signals = signals_of_equatorial_satellites([angle_deg], ahead_behind_across, LINK)
        assert signals.serving_beam == beam


def test_equal_beams_add_up_and_scale_with_the_resource_utilisation() -> None:
    """Two more beams at the place of the serving beam give twice its power, or as much at half load."""
    grid = grid_of([0, 0, 0], [0, 0, 0])
    full = signals_of_equatorial_satellites([0], grid, LINK)
    ratio_dB = full.interference_EIRP_density_dBm_Hz - full.carrier_EIRP_density_dBm_Hz
    np.testing.assert_allclose(ratio_dB, 10 * np.log10(2), atol=1e-9)

    half_load = dataclasses.replace(LINK, resource_utilisation=0.5)
    half = signals_of_equatorial_satellites([0], grid, half_load)
    np.testing.assert_allclose(half.interference_EIRP_density_dBm_Hz, half.carrier_EIRP_density_dBm_Hz)


def test_a_beam_alone_on_its_channel_has_no_interference() -> None:
    """From one satellite with a beam on each of two channels, for users in 1000 directions around it."""
    latitude_deg, longitude_deg = np.random.default_rng(0).uniform(-5, 5, (2, 1000))
    orbits = [CircularOrbit(RADIUS_m, 0, 0, 0)]
    # Without the Earth's rotation, the satellite stands over latitude 0, longitude 0 at time 0.
    propagator = KeplerCpu(orbits, UniformRotation(0.0, 0.0))
    serving = np.zeros((1000, 1), dtype=np.int32)
    grid = grid_of([0, 0.05], [0, 0], channel=[0, 1])
    signals = (
        beam_signals(propagator, grid, LINK, latitude_deg, longitude_deg, np.zeros(1), serving),
        twin.beam_signals(
            propagator.positions_ecef([0.0]),
            velocities_ecef(propagator, [0.0]),
            grid,
            LINK,
            latitude_deg,
            longitude_deg,
            serving,
        ),
    )
    for version in signals:
        assert set(np.unique(version.serving_beam)) == {0, 1}
        assert (version.interference_EIRP_density_dBm_Hz == -np.inf).all()


def wide_beam_interference_dB(angles_deg: list[float], serving: int = 0) -> float:
    """Return interference relative to the carrier, for satellites with one beam as wide as its element and a
    user whose antenna receives alike from the whole sky, but for its element."""
    link = dataclasses.replace(LINK, rx_gain_dBi=6, rx_antenna="flat_array")
    grid = dataclasses.replace(grid_of([0], [0], num_elements=1), elements_face_beam=False)
    signals = signals_of_equatorial_satellites(angles_deg, grid, link, serving)
    difference_dB = signals.interference_EIRP_density_dBm_Hz - signals.carrier_EIRP_density_dBm_Hz
    return float(difference_dB.item())


def test_another_satellite_counts_with_its_distance_and_both_antennas() -> None:
    """The other satellite stands 10 degrees further along the orbit. From the triangle with the Earth's
    centre follow its distance d, the nadir angle at which it sees the user and the zenith angle at which the
    user sees it. The user gets (1000 km / d)^2 cos(nadir)^1.5 cos(zenith)^1.5 of what the serving satellite
    sends."""
    angle = np.radians(10)
    east_m, up_m = RADIUS_m * np.sin(angle), RADIUS_m * np.cos(angle) - 6378137.0
    distance_m = np.hypot(east_m, up_m)
    zenith_angle = np.arctan2(east_m, up_m)
    nadir_angle = zenith_angle - angle
    expected = (1e6 / distance_m) ** 2 * (np.cos(nadir_angle) * np.cos(zenith_angle)) ** 1.5
    assert wide_beam_interference_dB([0, 10]) == pytest.approx(10 * np.log10(expected), abs=1e-6)
    # one on either side: twice that
    assert wide_beam_interference_dB([0, 10, -10]) == pytest.approx(10 * np.log10(2 * expected), abs=1e-6)


def test_satellites_below_the_horizon_do_not_interfere() -> None:
    """At 1000 km a satellite sets when it is arccos(6378 / 7378) = 30.2 degrees away."""
    assert np.isfinite(wide_beam_interference_dB([0, 30.1]))
    assert wide_beam_interference_dB([0, 30.3]) == -np.inf


def test_a_flat_receiving_array_suppresses_other_directions() -> None:
    """33 dBi are 22 x 22 elements of 6 dBi. The first null of 22 elements is at a sine of 2 / 22."""
    zenith = np.array([0.0, 0, 1])

    def towards_east(sine: float) -> np.ndarray:
        return np.array([sine, 0, np.sqrt(1 - sine**2)])

    assert flat_array_relative_gain(33, zenith, zenith) == 1
    assert flat_array_relative_gain(33, zenith, towards_east(2 / 22)) < 1e-20
    # With the gain of a single element only its own pattern is left, cos(60 degrees)^1.5.
    assert flat_array_relative_gain(3, zenith, towards_east(np.sin(np.pi / 3))) == pytest.approx(0.5**1.5)


def test_a_dish_suppresses_other_directions() -> None:
    """A circular aperture has its half-power point at k a sin(angle) = 1.616 and its first null at 3.832."""
    gain_dBi, ka = 33, 10 ** (33 / 20)

    def at(x: float) -> float:
        sine = x / ka
        return dish_relative_gain(gain_dBi, np.array([0.0, 0, 1]), np.array([sine, 0, np.sqrt(1 - sine**2)]))

    assert at(0) == 1
    assert at(1.6163) == pytest.approx(0.5, abs=1e-4)
    assert at(3.8317) < 1e-9
