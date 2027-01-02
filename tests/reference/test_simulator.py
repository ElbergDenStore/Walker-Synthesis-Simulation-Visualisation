"""Whole runs, from a configuration to the results, against runs of Constellation_simulator.m.

Nothing is taken from MATLAB but the expected results: users, orbits, beams and powers all come from the
configuration. The link is put together as MATLAB does it (matlab_link.py), because the simulator itself no
longer makes MATLAB's mistakes.
"""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from tests.reference import matlab_inputs
from tests.reference.link_kernel_inputs import index_from_matlab
from tests.reference.matlab_inputs import with_matlab_seam
from tests.reference.matlab_link import (
    link_result_of_matlab,
    link_setup_of_default_config,
    link_setup_of_matlab,
    simulate_as_matlab,
    with_whole_band_per_beam,
)
from tests.reference.single_precision import service_in_single_precision
from tests.reference.test_link_kernels import (
    SINGLE_PRECISION_THROUGHPUT_TOLERANCE,
    SINGLE_PRECISION_TOLERANCE_dB,
    assert_same_link_budget,
)
from tests.reference.test_visibility import (
    LARGEST_SHARE_OF_DIFFERENT_CELLS,
    LIMIT_MARGIN_deg,
    SINGLE_PRECISION_POSITION_ERROR_m,
    assert_same_coverage,
    distance_to_limit_deg,
)
from walkersim.config import (
    ConstellationConfig,
    SimulationConfig,
    UserConfig,
    load_config,
    load_preset,
)
from walkersim.coverage import ServiceHistory
from walkersim.link.kernels import throughput
from walkersim.results import SimulationResult, load_run, save_run
from walkersim.simulate import propagator_from_config, simulate
from walkersim.users import DISTRIBUTIONS

EXAMPLE_CONFIG = Path(__file__).parents[2] / "configs/walker_star_ku_example.toml"
DEFAULT_RUNS = [(kind, band) for band in ("ku", "ka", "fr1") for kind in ("delta", "star")]

# For these runs one cell of 4140 misses a tolerance of PLAN.md, because MATLAB rounded the positions.
KA_REASONS = {
    ("delta", "ka"): "single precision in MATLAB: levels in one cell are off by 1.12e-3 dB instead of 1e-3",
    ("star", "ka"): "single precision in MATLAB: throughput in one cell is off by 1.06e-4 instead of 1e-4",
}

DESIGNS = {
    "delta": ConstellationConfig(
        kind="delta", orbit_height_m=1e6, inclination_deg=75, num_planes=4, sats_per_plane=13, phasing=2
    ),
    "star": ConstellationConfig(
        kind="star", orbit_height_m=510e3, inclination_deg=90, num_planes=7, sats_per_plane=22
    ),
}


@pytest.fixture(autouse=True)
def earth_turned_as_in_matlab(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hand every simulation in this file the two numbers of MATLAB's fast code (matlab_inputs.py)."""
    monkeypatch.setattr("walkersim.simulate.create_propagator", matlab_inputs.create_propagator)


def with_backend(config: SimulationConfig, backend: str) -> SimulationConfig:
    """Return `config` with the Earth frame of MATLAB's backend `fast` or `toolbox`."""
    return replace(config, earth_frame={"fast": "equator_of_date", "toolbox": "iau_2006"}[backend])


def example_config(backend: str) -> SimulationConfig:
    """Return the example, with the plane spacing for latitude 0 that MATLAB used without a stored range."""
    config = load_config(EXAMPLE_CONFIG)
    return with_backend(with_matlab_seam(config, seam_latitude_deg=0.0), backend)


def default_config(kind: str, band: str) -> SimulationConfig:
    return with_backend(matlab_inputs.default_config(kind, band), "fast")


def orbit_of(config: SimulationConfig) -> tuple[float, float]:
    """Return orbit height and minimum elevation, which the link set-up depends on."""
    return config.constellation.orbit_height_m, config.min_elevation_deg


def simulate_default_run(config: SimulationConfig) -> SimulationResult:
    """Return the run with the set-up of default_config.m, whose beams are about 111 dB too strong."""
    return simulate_as_matlab(config, link_setup_of_default_config(config.link, *orbit_of(config)))


def assert_same_run(result: SimulationResult, stored: SimpleNamespace, config: SimulationConfig) -> None:
    """Compare every array and every summary number that MATLAB stored."""
    np.testing.assert_array_equal(result.users.latitude_deg, stored.Cfg.Flat_UE_array.Lats)
    np.testing.assert_array_equal(result.users.longitude_deg, stored.Cfg.Flat_UE_array.Lons)
    # Unix times: a double holds them to 2e-7 s
    times_posix = config.start_time_utc.timestamp() + result.times_s
    np.testing.assert_allclose(times_posix, stored.time_posix, rtol=0, atol=1e-6)
    np.testing.assert_allclose(result.coverage.coverage_probability_pct, stored.prob_coverage, rtol=1e-14)

    is_same_satellite = assert_same_service(result.service, stored)
    if not is_same_satellite.all():
        result = with_satellites_of_matlab(result, stored, config)
    link = result.link
    np.testing.assert_array_equal(link.atmospheric_loss_dB, stored.Absorption_At)
    assert_same_link_budget(link.signals, link.budget, stored, SINGLE_PRECISION_TOLERANCE_dB)
    np.testing.assert_allclose(
        link.throughput.throughput_bit_s,
        stored.Throughput,
        rtol=SINGLE_PRECISION_THROUGHPUT_TOLERANCE,
        atol=0,
    )
    assert_same_summary(result.summary, stored)


def assert_same_service(service: ServiceHistory, stored: SimpleNamespace) -> np.ndarray:
    """Compare the geometry, and return in which cells the serving satellite is the same.

    In one cell a user may have two satellites at the same distance, and MATLAB took the other. The slant
    range is compared there too, which shows that they are.
    """
    np.testing.assert_array_equal(service.num_visible, stored.Num_visible)
    range_error_m = np.abs(service.slant_range_m - stored.Range)
    assert range_error_m.max() < SINGLE_PRECISION_POSITION_ERROR_m
    is_same_satellite = service.serving_satellite == index_from_matlab(stored.SatID)
    assert np.count_nonzero(~is_same_satellite) <= 1

    # The position error seen from the user, plus rounding in single precision. Near the zenith both turn
    # into larger angles.
    epsilon = np.finfo(np.float32).eps
    direction_error_rad = SINGLE_PRECISION_POSITION_ERROR_m / service.slant_range_m + 2 * epsilon
    tolerance_deg = np.rad2deg(direction_error_rad) / np.cos(np.deg2rad(service.elevation_deg))
    elevation_error_deg = np.abs(service.elevation_deg - stored.Elevation_deg)
    azimuth_error_deg = np.abs((service.azimuth_deg - stored.Azimuth_deg + 180) % 360 - 180)
    assert (elevation_error_deg < tolerance_deg)[is_same_satellite].all()
    assert (azimuth_error_deg < tolerance_deg + 360 * epsilon)[is_same_satellite].all()
    return is_same_satellite


def with_satellites_of_matlab(
    result: SimulationResult, stored: SimpleNamespace, config: SimulationConfig
) -> SimulationResult:
    """Return the result with the bandwidth shared as if MATLAB's choice of satellites had been made.

    Which of two equally near satellites serves a user decides with whom it shares a beam, so the choice
    also changes the throughput of those others.
    """
    link = result.link
    shared = throughput(
        with_whole_band_per_beam(config.link),
        link.budget.SINR_dB,
        index_from_matlab(stored.SatID),
        link.signals.serving_beam,
    )
    return replace(result, link=replace(link, throughput=shared))


def assert_same_summary(summary: dict[str, float], stored: SimpleNamespace) -> None:
    assert summary["worst_coverage_pct"] == pytest.approx(stored.worst_coverage_percent, rel=1e-14)
    for ours, matlab in [
        ("mean_throughput_bit_s", stored.throughput_mean),
        ("percentile_10_throughput_bit_s", stored.throughput_10pct),
    ]:
        assert summary[ours] == pytest.approx(matlab, rel=SINGLE_PRECISION_THROUGHPUT_TOLERANCE)
    # plot_simulation.m calculates these from the stored arrays
    for name, matlab in (("SNR_dB", stored.SNR), ("SIR_dB", stored.SIR), ("SINR_dB", stored.SINR)):
        for statistic in ("mean", "min", "max"):
            expected_dB = getattr(np, statistic)(matlab.astype(float))
            assert abs(summary[f"{statistic}_{name}"] - expected_dB) < SINGLE_PRECISION_TOLERANCE_dB


@pytest.mark.parametrize("backend", ["fast", "toolbox"])
def test_example_run_with_link(matlab_reference, monkeypatch, backend: str, tmp_path: Path) -> None:
    """The run equals MATLAB's, and still does after it was written to disk and read back."""
    if backend == "toolbox":  # 2 h 59 min 59 s, whose last second is a time step only there
        monkeypatch.setattr("walkersim.simulate.time_grid", matlab_inputs.time_grid)
    stored = getattr(matlab_reference("simulator_link"), f"example_star_{backend}")
    config = example_config(backend)
    result = simulate_as_matlab(config, link_setup_of_matlab(config.link, *orbit_of(config)))
    assert_same_run(result, stored, config)

    run = load_run(save_run(result, config, tmp_path / "run"))
    assert run.config == config
    assert_same_run(run.result, stored, config)


@pytest.mark.parametrize(
    ("kind", "band"),
    [
        pytest.param(*run, marks=pytest.mark.xfail(strict=True, reason=KA_REASONS[run]))
        if run in KA_REASONS
        else run
        for run in DEFAULT_RUNS
    ],
)
def test_default_run_with_the_beams_of_default_config(matlab_reference, kind: str, band: str) -> None:
    stored = getattr(matlab_reference("simulator_link"), f"default_walker{kind}_{band}_fast")
    config = default_config(kind, band)
    result = simulate_default_run(config)
    assert_same_run(result, stored, config)
    assert result.summary["mean_SNR_dB"] > 90


@pytest.mark.parametrize(
    ("kind", "level_misses", "throughput_misses"), [("delta", [[28, 42]], []), ("star", [], [[18, 27]])]
)
def test_ka_run_misses_the_tolerance_in_one_cell_only(
    matlab_reference, kind: str, level_misses: list, throughput_misses: list
) -> None:
    """In both cells the satellite is within one degree of the zenith, where its azimuth, and with it
    the direction in the narrow beam, reacts most to the rounding."""
    stored = getattr(matlab_reference("simulator_link"), f"default_walker{kind}_ka_fast")
    config = default_config(kind, "ka")
    result = simulate_default_run(config)
    assert_same_service(result.service, stored)
    result = with_satellites_of_matlab(result, stored, config)

    budget = result.link.budget
    level_error_dB = np.max(
        [
            np.abs(budget.SNR_dB - stored.SNR),
            np.abs(budget.SIR_dB - stored.SIR),
            np.abs(budget.SINR_dB - stored.SINR),
        ],
        axis=0,
    )
    assert np.argwhere(level_error_dB > SINGLE_PRECISION_TOLERANCE_dB).tolist() == level_misses
    assert level_error_dB.max() < 1.2 * SINGLE_PRECISION_TOLERANCE_dB

    throughput_error = np.abs(result.link.throughput.throughput_bit_s / stored.Throughput - 1)
    misses = np.argwhere(throughput_error > SINGLE_PRECISION_THROUGHPUT_TOLERANCE).tolist()
    assert misses == throughput_misses
    assert throughput_error.max() < 1.2 * SINGLE_PRECISION_THROUGHPUT_TOLERANCE
    assert_same_summary(result.summary, stored)


@pytest.mark.parametrize(("kind", "band"), DEFAULT_RUNS)
def test_default_run_with_matlabs_rounding_has_no_exceptions(matlab_reference, kind: str, band: str) -> None:
    """With positions in single precision the link matches everywhere: the same satellite in every cell, and
    both Ka-band runs within the tolerances. So all exceptions above are MATLAB's rounding."""
    stored = getattr(matlab_reference("simulator_link"), f"default_walker{kind}_{band}_fast")
    config = default_config(kind, band)
    in_double = simulate_default_run(config)
    service = service_in_single_precision(config, in_double.users, in_double.times_s)
    np.testing.assert_array_equal(service.serving_satellite, index_from_matlab(stored.SatID))

    link = link_result_of_matlab(config, in_double.link.setup, service)
    assert_same_link_budget(link.signals, link.budget, stored, SINGLE_PRECISION_TOLERANCE_dB)
    np.testing.assert_allclose(
        link.throughput.throughput_bit_s, stored.Throughput, rtol=SINGLE_PRECISION_THROUGHPUT_TOLERANCE
    )


@pytest.mark.parametrize(("kind", "band"), DEFAULT_RUNS)
def test_default_run_with_the_correct_beams_has_about_111_dB_less(kind: str, band: str) -> None:
    config = default_config(kind, band)
    correct = simulate_as_matlab(config, link_setup_of_matlab(config.link, *orbit_of(config))).summary
    bugged = simulate_default_run(config).summary
    assert 105 < bugged["mean_SNR_dB"] - correct["mean_SNR_dB"] < 117
    assert bugged["mean_SIR_dB"] == pytest.approx(correct["mean_SIR_dB"], abs=1e-9)
    assert correct["mean_throughput_bit_s"] < bugged["mean_throughput_bit_s"]


@pytest.mark.parametrize("backend", ["fast", "toolbox"])
@pytest.mark.parametrize("hours", [3, 24])
@pytest.mark.parametrize("kind", ["delta", "star"])
def test_coverage_run(matlab_reference, monkeypatch, kind: str, hours: int, backend: str) -> None:
    equal_area = replace(DISTRIBUTIONS["equal_area"], place=matlab_inputs.equal_area_users)
    monkeypatch.setitem(DISTRIBUTIONS, "equal_area", equal_area)
    stored = getattr(matlab_reference("simulator_geometry"), f"{kind}_{hours}h_{backend}")
    default = load_preset("default_walker_delta")
    config = with_backend(
        SimulationConfig(
            start_time_utc=default.start_time_utc,
            duration_s=hours * 3600,
            sample_time_s=60,
            min_elevation_deg=20,
            latitude_range_deg=default.latitude_range_deg,
            constellation=DESIGNS[kind],
            users=UserConfig(kind="equal_area", longitude_range_deg=(-180, 180), num_ues=200),
        ),
        backend,
    )
    config = with_matlab_seam(config, default.latitude_range_deg[0])
    full = simulate(config, store_service=True)
    different_cells = np.argwhere(full.service.num_visible != stored.Num_visible)
    users = full.users
    problem = (
        propagator_from_config(config),
        users.latitude_deg,
        users.longitude_deg,
        full.times_s,
        config.min_elevation_deg,
    )
    for ue, time in different_cells:
        assert distance_to_limit_deg(problem, ue, time) < LIMIT_MARGIN_deg
    assert len(different_cells) <= LARGEST_SHARE_OF_DIFFERENT_CELLS * stored.Num_visible.size

    counted = simulate(config)
    assert counted.service is None
    assert_same_coverage(counted.coverage, stored, len(different_cells))
