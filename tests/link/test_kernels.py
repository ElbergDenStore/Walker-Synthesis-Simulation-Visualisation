"""The link kernels against their NumPy twins on random inputs, and against cases worked out by hand."""

import dataclasses

import numpy as np
import pytest

from walkersim.config import BeamConfig, LinkConfig
from walkersim.coverage import NO_SATELLITE
from walkersim.link import kernels
from walkersim.link.beams import NO_BEAM, BeamGrid, hexagonal_beams, oneweb_beams
from walkersim.reference import beam_gain, link_budget, throughput

SEEDS = range(10)
ORBIT_HEIGHT_m = 1_000_000.0

# Losses, densities and ratios are sums of a few numbers of about 200 dB, each rounded to 3e-14 dB.
TOLERANCE_dB = 1e-10
# (u, v) is rounded to 2e-16. The phase N pi/2 u of the array factor multiplies that by up to 100 (64
# elements), so the field may be off by a few 1e-14 of the field at the beam's centre. Near a zero of the
# pattern that is a large part of what is left, so fields are compared instead of dB.
FIELD_TOLERANCE = 1e-12
THROUGHPUT_TOLERANCE = 1e-12

LINK = LinkConfig(
    frequency_Hz=12e9,
    bandwidth_Hz=250e6,
    target_PFD_dBW_m2_MHz=-125,
    rx_gain_dBi=33,
    noise_figure_dB=5,
    rx_steering_loss=True,
    resource_utilisation=1,
    share_bandwidth=True,
    use_modified_shannon=True,
    use_P618=False,
    fixed_atmospheric_loss_dB=1,
    beams=BeamConfig(layout="hexagonal", frequency_reuse_factor=3),
)

GRIDS = {
    "61 beams": lambda: hexagonal_beams(23, ORBIT_HEIGHT_m, 20, -125, 3),
    "many beams": lambda: hexagonal_beams(35, ORBIT_HEIGHT_m, 20, -125, 1),
    "fewer neighbours than places": lambda: hexagonal_beams(23, ORBIT_HEIGHT_m, 20, -125, 7),
    "oneweb": oneweb_beams,
}


def assert_same_fields(kernel, twin, tolerance: dict) -> None:
    for field in dataclasses.fields(kernel):
        actual, expected = getattr(kernel, field.name), getattr(twin, field.name)
        assert actual.dtype == expected.dtype
        if actual.dtype == np.int32:
            np.testing.assert_array_equal(actual, expected, err_msg=field.name)
        else:
            np.testing.assert_allclose(actual, expected, **tolerance, err_msg=field.name)


def assert_same_signals(kernel, twin, strongest_beam_dBm_Hz: float) -> None:
    """Compare field strengths, the square roots of the powers, relative to the strongest beam's centre."""

    def field(power_dBm_Hz: np.ndarray) -> np.ndarray:
        return 10 ** ((power_dBm_Hz - strongest_beam_dBm_Hz) / 20)

    np.testing.assert_array_equal(kernel.serving_beam, twin.serving_beam)
    for name in ("carrier_EIRP_density_dBm_Hz", "interference_EIRP_density_dBm_Hz"):
        actual, expected = field(getattr(kernel, name)), field(getattr(twin, name))
        np.testing.assert_allclose(actual, expected, rtol=0, atol=FIELD_TOLERANCE, err_msg=name)


def random_geometry(random: np.random.Generator) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return elevation, azimuth and slant range, `[ue, time]`, with one cell in ten without a link."""
    shape = (20, 30)
    elevation_deg = random.uniform(5, 90, shape)
    azimuth_deg = random.uniform(0, 360, shape)
    slant_range_m = random.uniform(1e6, 3e6, shape)
    no_link = random.random(shape) < 0.1
    for array in (elevation_deg, azimuth_deg, slant_range_m):
        array[no_link] = np.nan
    return elevation_deg, azimuth_deg, slant_range_m


@pytest.mark.parametrize("grid_name", GRIDS)
@pytest.mark.parametrize("seed", SEEDS)
def test_kernels_equal_twins(seed, grid_name):
    random = np.random.default_rng(seed)
    grid = GRIDS[grid_name]()
    link = dataclasses.replace(
        LINK,
        resource_utilisation=random.uniform(0, 1),
        rx_steering_loss=bool(seed % 2),
        ignore_interference=seed % 5 == 4,
        use_modified_shannon=seed % 3 != 0,
        share_bandwidth=seed % 4 != 0,
    )
    elevation_deg, azimuth_deg, slant_range_m = random_geometry(random)
    atmospheric_loss_dB = random.uniform(0, 5, elevation_deg.shape)
    sky_temperature_K = random.uniform(3, 290, elevation_deg.shape)
    serving_satellite = np.where(np.isnan(elevation_deg), -1, random.integers(0, 3, elevation_deg.shape))

    beam_inputs = (grid, link, ORBIT_HEIGHT_m, elevation_deg, azimuth_deg)
    signals = kernels.beam_signals(*beam_inputs)
    assert_same_signals(signals, beam_gain.beam_signals(*beam_inputs), grid.EIRP_density_dBm_Hz.max())

    link_inputs = (link, signals, slant_range_m, elevation_deg, atmospheric_loss_dB, sky_temperature_K)
    budget = kernels.link_budget(*link_inputs)
    assert_same_fields(budget, link_budget.link_budget(*link_inputs), {"rtol": 0, "atol": TOLERANCE_dB})

    throughput_inputs = (link, budget.SINR_dB, serving_satellite, signals.serving_beam)
    result = kernels.throughput(*throughput_inputs)
    twin_result = throughput.throughput(*throughput_inputs)
    assert_same_fields(result, twin_result, {"rtol": THROUGHPUT_TOLERANCE, "atol": 0})


@pytest.mark.parametrize("seed", SEEDS)
def test_count_of_users_in_a_beam_equals_twin(seed):
    """Few satellites and beams, so that most users share one."""
    random = np.random.default_rng(seed)
    serving_satellite = random.integers(-1, 3, (20, 30))
    serving_beam = np.where(serving_satellite == NO_SATELLITE, NO_BEAM, random.integers(0, 4, (20, 30)))
    SINR_dB = np.where(serving_satellite == NO_SATELLITE, np.nan, random.uniform(-10, 20, (20, 30)))
    inputs = (LINK, SINR_dB, serving_satellite, serving_beam)
    result = kernels.throughput(*inputs)
    assert result.users_in_beam.max() > 1
    assert_same_fields(result, throughput.throughput(*inputs), {"rtol": THROUGHPUT_TOLERANCE, "atol": 0})


def grid_of(u_center, v_center, neighbours, num_elements=8) -> BeamGrid:
    """Return beams of 0 dBm/Hz whose elements face them."""
    return BeamGrid(
        u_center=np.array(u_center, dtype=float),
        v_center=np.array(v_center, dtype=float),
        EIRP_density_dBm_Hz=np.zeros(len(u_center)),
        channel=np.zeros(len(u_center), dtype=int),
        co_channel_neighbours=np.array(neighbours),
        num_elements_u=num_elements,
        num_elements_v=num_elements,
        elements_face_beam=True,
    )


def beam_seen_at(grid: BeamGrid, elevation_deg: float, azimuth_deg: float):
    return kernels.beam_signals(
        grid, LINK, ORBIT_HEIGHT_m, np.array([[elevation_deg]]), np.array([[azimuth_deg]])
    )


@pytest.mark.parametrize(
    "azimuth_deg, beam", [(0, 0), (90, 1), (180, 2), (270, 3)], ids=["north", "east", "south", "west"]
)
def test_the_user_lies_opposite_to_where_it_sees_the_satellite(azimuth_deg, beam):
    """A user who sees the satellite in the north is south of it, at negative u."""
    grid = grid_of([-0.5, 0, 0.5, 0], [0, -0.5, 0, 0.5], np.full((4, 1), NO_BEAM))
    assert beam_seen_at(grid, 30, azimuth_deg).serving_beam == beam


def test_the_first_of_equally_near_beams_serves():
    """Beams 1 to 3 have the same centre, and beam 0 is further away."""
    grid = grid_of([0.3, 0.1, 0.1, 0.1], [0, 0.1, 0.1, 0.1], np.full((4, 1), NO_BEAM))
    assert beam_seen_at(grid, 80, 200).serving_beam == 1


def test_a_user_at_the_centre_of_a_beam_gets_its_full_power():
    grid = grid_of([0], [0], [[NO_BEAM]])
    np.testing.assert_allclose(beam_seen_at(grid, 90, 0).carrier_EIRP_density_dBm_Hz, 0, atol=1e-12)


def test_equal_neighbours_add_up_and_scale_with_the_resource_utilisation():
    """Two neighbours at the place of the serving beam give twice its power, or as much at half load."""
    grid = grid_of([0, 0, 0], [0, 0, 0], [[1, 2, NO_BEAM], [0, 2, NO_BEAM], [0, 1, NO_BEAM]])
    full = beam_seen_at(grid, 80, 45)
    np.testing.assert_allclose(
        full.interference_EIRP_density_dBm_Hz - full.carrier_EIRP_density_dBm_Hz, 10 * np.log10(2)
    )
    half_load = dataclasses.replace(LINK, resource_utilisation=0.5)
    half = kernels.beam_signals(grid, half_load, ORBIT_HEIGHT_m, np.array([[80.0]]), np.array([[45.0]]))
    np.testing.assert_allclose(half.interference_EIRP_density_dBm_Hz, half.carrier_EIRP_density_dBm_Hz)


def test_idle_neighbours_leave_a_floor_of_interference():
    """MATLAB keeps the interference at or above eps mW/Hz, -156.5 dBm/Hz, so the SIR stays finite."""
    idle = dataclasses.replace(LINK, resource_utilisation=0)
    grid = hexagonal_beams(23, ORBIT_HEIGHT_m, 20, -125, 1)
    signals = kernels.beam_signals(grid, idle, ORBIT_HEIGHT_m, np.array([[60.0]]), np.array([[10.0]]))
    np.testing.assert_allclose(signals.interference_EIRP_density_dBm_Hz, 10 * np.log10(np.finfo(float).eps))


def test_a_beam_centre_receives_the_target_PFD():
    grid = hexagonal_beams(23, ORBIT_HEIGHT_m, 20, -125, 3)
    # the middle beam points straight down, where the slant range is the orbit height
    elevation_deg = np.array([[90.0]])
    signals = kernels.beam_signals(grid, LINK, ORBIT_HEIGHT_m, elevation_deg, np.zeros((1, 1)))
    budget = kernels.link_budget(LINK, signals, np.array([[ORBIT_HEIGHT_m]]), elevation_deg, 1, 290)
    np.testing.assert_allclose(budget.PFD_dBW_m2_MHz, -125, atol=1e-9)
    # 20 log10(4 pi 1e6 m 12 GHz / c)
    np.testing.assert_allclose(budget.path_loss_dB, 174.03, atol=0.01)
    # -174 dBm/Hz at 290 K, plus the noise figure of 5 dB
    np.testing.assert_allclose(budget.noise_density_dBm_Hz, -168.98, atol=0.01)


def test_users_share_only_with_the_same_beam_of_the_same_satellite_at_the_same_time():
    serving_satellite = np.array([[0, 0, 0], [0, 0, 1], [0, 1, 0], [-1, 0, 0]])
    serving_beam = np.array([[5, 5, 5], [5, 5, 5], [5, 5, 6], [-1, 5, 5]])
    SINR_dB = np.where(serving_beam < 0, np.nan, 0.0)
    shannon = dataclasses.replace(LINK, use_modified_shannon=False)

    # at 0 dB the Shannon limit is 1 bit/s/Hz, so each user gets its share of the 250 MHz
    result = kernels.throughput(shannon, SINR_dB, serving_satellite, serving_beam)
    np.testing.assert_array_equal(result.users_in_beam, [[3, 3, 2], [3, 3, 1], [3, 1, 1], [0, 3, 2]])
    np.testing.assert_allclose(
        result.throughput_bit_s,
        250e6 * np.array([[1 / 3, 1 / 3, 1 / 2], [1 / 3, 1 / 3, 1], [1 / 3, 1, 1], [0, 1 / 3, 1 / 2]]),
    )

    not_shared = dataclasses.replace(shannon, share_bandwidth=False)
    result = kernels.throughput(not_shared, SINR_dB, serving_satellite, serving_beam)
    np.testing.assert_allclose(result.throughput_bit_s, np.where(serving_beam < 0, 0, 250e6))


def test_modified_shannon():
    """At a SINR of 2 dB the effective SINR is 1, which gives 0.56 bit/s/Hz."""
    result = kernels.throughput(LINK, np.array([[2.0]]), np.array([[0]]), np.array([[0]]))
    np.testing.assert_allclose(result.throughput_bit_s, 0.56 * 250e6)


def test_arrays_of_different_shape_are_refused():
    grid = hexagonal_beams(23, ORBIT_HEIGHT_m, 20, -125, 3)
    with pytest.raises(ValueError, match="differ in shape"):
        kernels.beam_signals(grid, LINK, ORBIT_HEIGHT_m, np.zeros((2, 3)), np.zeros((3, 2)))
