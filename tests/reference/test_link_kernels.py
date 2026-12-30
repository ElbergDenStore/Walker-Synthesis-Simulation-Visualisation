"""The link kernels and their twins against beam_gain_and_interference, link_calc_matrix and
calculate_throughput_matrix, fed with the inputs stored next to MATLAB's results."""

from types import SimpleNamespace

import numpy as np
import pytest

from tests.reference.link_kernel_inputs import (
    beam_grid_from_matlab,
    index_from_matlab,
    link_config_from_matlab,
)
from walkersim.link import kernels
from walkersim.reference import beam_gain, link_budget, throughput

TOLERANCE_dB = 1e-6
THROUGHPUT_TOLERANCE = 1e-9

# simulator_link.mat: MATLAB calculated in single precision there, which holds 180 dB to 1.5e-5 dB
SINGLE_PRECISION_TOLERANCE_dB = 1e-3
SINGLE_PRECISION_THROUGHPUT_TOLERANCE = 1e-4

KERNEL = SimpleNamespace(
    beam_signals=kernels.beam_signals, link_budget=kernels.link_budget, throughput=kernels.throughput
)
TWIN = SimpleNamespace(
    beam_signals=beam_gain.beam_signals,
    link_budget=link_budget.link_budget,
    throughput=throughput.throughput,
)
both_implementations = pytest.mark.parametrize("implementation", [KERNEL, TWIN], ids=["kernel", "twin"])

LINK_CASES = {
    "link_static": {},
    "link_static_RU_half": {"resource_utilisation": 0.5},
    "link_no_interference": {"ignore_interference": True},
    "link_p618": {},
}
THROUGHPUT_CASES = {
    "throughput_shared_modified": {},
    "throughput_shared_shannon": {"use_modified_shannon": False},
    "throughput_unshared_modified": {"share_bandwidth": False},
}
SIMULATOR_RUNS = [
    "example_star_toolbox",
    "example_star_fast",
    *(f"default_walker{kind}_{band}_fast" for band in ("ku", "ka", "fr1") for kind in ("delta", "star")),
]

# our field: MATLAB's field
LINK_FIELDS = {
    "path_loss_dB": "FSPL",
    "rx_steering_loss_dB": "Rx_steering_loss",
    "total_loss_dB": "Total_loss",
    "carrier_density_dBm_Hz": "Carrier_density_dBmHz",
    "interference_density_dBm_Hz": "Interference_density_dBmHz",
    "noise_density_dBm_Hz": "Noise_density_dBmHz",
    "SNR_dB": "SNR",
    "SIR_dB": "SIR",
    "SINR_dB": "SINR",
}


def assert_same_link_budget(signals, budget, stored: SimpleNamespace, tolerance_dB: float) -> None:
    """Compare every field that MATLAB stored. NaN and infinity must be in the same places."""

    def assert_close(actual, expected, name):
        np.testing.assert_allclose(actual, expected, rtol=0, atol=tolerance_dB, err_msg=name)

    np.testing.assert_array_equal(signals.serving_beam, index_from_matlab(stored.serving_beam_idx))
    # not linear in MATLAB either, despite the name
    assert_close(signals.carrier_EIRP_density_dBm_Hz, stored.serving_beam_signal_lin, "carrier EIRP")
    for ours, matlab in LINK_FIELDS.items():
        if hasattr(stored, matlab):
            assert_close(getattr(budget, ours), getattr(stored, matlab), matlab)

    # link_calc_matrix.m subtracts 10 log10(1e6) = 60 dB where it should add them (docs/deviations.md)
    assert_close(budget.PFD_dBW_m2_MHz - 120, stored.PFD_W_MHz, "PFD_W_MHz")
    # a power, so its tolerance is relative: a small change of x dB is a factor of 1 + x ln(10) / 10
    np.testing.assert_allclose(
        10 ** (budget.interference_density_dBm_Hz / 10),
        stored.interference_lin,
        rtol=tolerance_dB * np.log(10) / 10,
    )


@both_implementations
def test_beam_signals(matlab_reference, implementation):
    stored = matlab_reference("link_kernels")
    link = link_config_from_matlab(stored.Cfg, stored.link_cfg)
    signals = implementation.beam_signals(
        beam_grid_from_matlab(stored.link_cfg.BeamGrid),
        link,
        stored.Cfg.Orbit_height,
        stored.el_mat,
        stored.az_mat,
    )
    np.testing.assert_array_equal(signals.serving_beam, index_from_matlab(stored.serving_beam_idx))
    for actual, expected in [
        (signals.carrier_EIRP_density_dBm_Hz, stored.carrier_density_dBmHz),
        (signals.carrier_EIRP_density_dBm_Hz, stored.serving_signal_density_dBmHz),
        (signals.interference_EIRP_density_dBm_Hz, stored.interference_density_dBmHz),
    ]:
        np.testing.assert_allclose(actual, expected, rtol=0, atol=TOLERANCE_dB)


@both_implementations
@pytest.mark.parametrize("case", LINK_CASES)
def test_link_budget(matlab_reference, implementation, case):
    """The atmospheric loss and sky temperature are MATLAB's own, also for P.618: the lookup is not tested
    here."""
    reference = matlab_reference("link_kernels")
    stored = getattr(reference, case)
    link = link_config_from_matlab(reference.Cfg, reference.link_cfg, **LINK_CASES[case])
    signals = implementation.beam_signals(
        beam_grid_from_matlab(reference.link_cfg.BeamGrid),
        link,
        reference.Cfg.Orbit_height,
        reference.el_mat,
        reference.az_mat,
    )
    budget = implementation.link_budget(
        link, signals, reference.range_mat, reference.el_mat, stored.Absorption_At, stored.T_antenna
    )
    assert_same_link_budget(signals, budget, stored, TOLERANCE_dB)


@both_implementations
@pytest.mark.parametrize("case", THROUGHPUT_CASES)
def test_throughput(matlab_reference, implementation, case):
    """No two users share a beam in these cases; `test_simulator_runs` covers that."""
    reference = matlab_reference("link_kernels")
    link = link_config_from_matlab(reference.Cfg, reference.link_cfg, **THROUGHPUT_CASES[case])
    result = implementation.throughput(
        link,
        reference.link_static.SINR,
        index_from_matlab(reference.sat_id_mat),
        index_from_matlab(reference.serving_beam_idx),
    )
    np.testing.assert_allclose(
        result.throughput_bit_s, getattr(reference, case), rtol=THROUGHPUT_TOLERANCE, atol=0
    )


@both_implementations
@pytest.mark.parametrize("run", SIMULATOR_RUNS)
def test_simulator_runs(matlab_reference, implementation, run):
    """The kernels alone, on the geometry that MATLAB's simulator stored. Here users do share beams.

    The `default_*` runs have beams that are 111 dB too strong (docs/deviations.md). Those beams are stored,
    so the calculation can still be compared.
    """
    stored = getattr(matlab_reference("simulator_link"), run)
    link = link_config_from_matlab(
        stored.Cfg,
        stored.Cfg.DL,
        share_bandwidth=stored.Cfg.Share_bandwidth,
        use_modified_shannon=stored.Cfg.Modified_shannon,
    )
    signals = implementation.beam_signals(
        beam_grid_from_matlab(stored.Cfg.DL.BeamGrid),
        link,
        stored.Cfg.Orbit_height,
        stored.Elevation_deg,
        stored.Azimuth_deg,
    )
    # These runs use the fixed loss, for which link_calc_matrix.m sets a sky of 290 K.
    assert not stored.Cfg.Use_P618
    sky_temperature_K = np.full_like(stored.Range, 290)
    budget = implementation.link_budget(
        link, signals, stored.Range, stored.Elevation_deg, stored.Absorption_At, sky_temperature_K
    )
    assert_same_link_budget(signals, budget, stored, SINGLE_PRECISION_TOLERANCE_dB)

    serving_satellite = index_from_matlab(stored.SatID)
    result = implementation.throughput(link, budget.SINR_dB, serving_satellite, signals.serving_beam)
    np.testing.assert_allclose(
        result.throughput_bit_s, stored.Throughput, rtol=SINGLE_PRECISION_THROUGHPUT_TOLERANCE, atol=0
    )


@pytest.mark.parametrize("run, num_shared_cells", [("example_star_toolbox", 31), ("example_star_fast", 35)])
def test_the_simulator_runs_do_have_shared_beams(matlab_reference, run, num_shared_cells):
    """Without shared beams, `test_simulator_runs` would say nothing about sharing."""
    stored = getattr(matlab_reference("simulator_link"), run)
    users = throughput.users_in_beam(
        index_from_matlab(stored.SatID), index_from_matlab(stored.serving_beam_idx)
    )
    assert np.count_nonzero(users > 1) == num_shared_cells
