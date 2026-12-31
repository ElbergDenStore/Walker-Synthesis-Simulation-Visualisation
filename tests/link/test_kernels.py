"""Link budget and throughput: the kernels against their twins on random inputs, and cases worked out by
hand."""

import dataclasses

import numpy as np
import pytest

from walkersim.config import BeamConfig, LinkConfig
from walkersim.coverage import NO_SATELLITE
from walkersim.link import kernels
from walkersim.link.beams import NO_BEAM
from walkersim.link.result_types import BeamSignals
from walkersim.reference import link_budget, throughput

SEEDS = range(10)

# Losses, densities and ratios are sums of a few numbers of about 200 dB, each rounded to 3e-14 dB.
TOLERANCE_dB = 1e-10
THROUGHPUT_TOLERANCE = 1e-12

LINK = LinkConfig(
    frequency_Hz=12e9,
    bandwidth_Hz=250e6,
    target_PFD_dBW_m2_MHz=-125,
    rx_gain_dBi=33,
    noise_figure_dB=5,
    rx_antenna="flat_array",
    resource_utilisation=1,
    share_bandwidth=True,
    use_modified_shannon=True,
    use_P618=False,
    fixed_atmospheric_loss_dB=1,
    beams=BeamConfig(layout="hexagonal", frequency_reuse_factor=1),
)


def assert_same_fields(kernel, twin, tolerance: dict) -> None:
    for field in dataclasses.fields(kernel):
        actual, expected = getattr(kernel, field.name), getattr(twin, field.name)
        assert actual.dtype == expected.dtype
        if actual.dtype == np.int32:
            np.testing.assert_array_equal(actual, expected, err_msg=field.name)
        else:
            np.testing.assert_allclose(actual, expected, **tolerance, err_msg=field.name)


def random_signals(random: np.random.Generator, shape: tuple[int, int]) -> BeamSignals:
    """Return signals with one cell in ten without a link, and one in ten without interference."""
    carrier_dBm_Hz = random.uniform(-40, 0, shape)
    interference_dBm_Hz = np.where(
        random.random(shape) < 0.1, -np.inf, carrier_dBm_Hz - random.uniform(0, 30, shape)
    )
    has_link = random.random(shape) >= 0.1
    return BeamSignals(
        serving_beam=np.where(has_link, random.integers(0, 50, shape), NO_BEAM).astype(np.int32),
        carrier_EIRP_density_dBm_Hz=np.where(has_link, carrier_dBm_Hz, np.nan),
        interference_EIRP_density_dBm_Hz=np.where(has_link, interference_dBm_Hz, np.nan),
    )


@pytest.mark.parametrize("seed", SEEDS)
def test_kernels_equal_twins(seed):
    random, shape = np.random.default_rng(seed), (20, 30)
    link = dataclasses.replace(
        LINK,
        rx_antenna="flat_array" if seed % 2 else "dish",
        use_modified_shannon=seed % 3 != 0,
        share_bandwidth=seed % 4 != 0,
        beams=BeamConfig(layout="hexagonal", frequency_reuse_factor=[1, 3, 7][seed % 3]),
    )
    signals = random_signals(random, shape)
    has_link = signals.serving_beam != NO_BEAM
    link_inputs = (
        link,
        signals,
        np.where(has_link, random.uniform(1e6, 3e6, shape), np.nan),
        np.where(has_link, random.uniform(5, 90, shape), np.nan),
        random.uniform(0, 5, shape),
        random.uniform(3, 290, shape),
    )
    budget = kernels.link_budget(*link_inputs)
    assert_same_fields(budget, link_budget.link_budget(*link_inputs), {"rtol": 0, "atol": TOLERANCE_dB})

    serving_satellite = np.where(has_link, random.integers(0, 3, shape), NO_SATELLITE)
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


def test_without_interference_the_SIR_is_infinite_and_the_SINR_is_the_SNR():
    one = np.ones((1, 1))
    signals = BeamSignals(np.zeros((1, 1), np.int32), -20 * one, -np.inf * one)
    budget = kernels.link_budget(LINK, signals, 1e6 * one, 90 * one, 0, 290)
    assert np.isposinf(budget.SIR_dB)
    np.testing.assert_allclose(budget.SINR_dB, budget.SNR_dB, rtol=1e-14)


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


def test_a_beam_has_one_channel_of_the_band():
    """With three channels each user gets a third of what it would get from the whole band."""
    reuse_3 = dataclasses.replace(LINK, beams=BeamConfig(layout="hexagonal", frequency_reuse_factor=3))
    assert reuse_3.beam_bandwidth_Hz == pytest.approx(250e6 / 3)
    cell = (np.array([[2.0]]), np.array([[0]]), np.array([[0]]))
    whole_band, one_channel = (kernels.throughput(link, *cell).throughput_bit_s for link in (LINK, reuse_3))
    np.testing.assert_allclose(one_channel, whole_band / 3)


def test_arrays_of_different_shape_are_refused():
    with pytest.raises(ValueError, match="differ in shape"):
        kernels.throughput(LINK, np.zeros((2, 3)), np.zeros((3, 2)), np.zeros((3, 2)))
