"""What `simulate` does with each part of a configuration, and what it stores.

`tests/reference/test_simulator.py` compares whole runs with MATLAB's.
"""

import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from walkersim.config import ExcludedBox, SimulationConfig, UserConfig, load_config, load_preset
from walkersim.coverage import NO_SATELLITE, Coverage
from walkersim.link.setup import link_setup
from walkersim.results import SimulationResult
from walkersim.simulate import orbits_from_config, propagator_from_config, simulate, users_from_config

REPOSITORY_ROOT = Path(__file__).parents[1]
DELTA = load_preset("default_walker_delta")
STAR = load_preset("default_walker_star")
SPARSE_DELTA = replace(DELTA, constellation=replace(DELTA.constellation, num_planes=3, sats_per_plane=4))


def without_link(config: SimulationConfig) -> SimulationConfig:
    return replace(config, link=None)


def arrays_of(result: SimulationResult) -> dict[str, np.ndarray]:
    """Return a few arrays that depend on everything before them."""
    return {
        "visible": result.service.num_visible,
        "SINR": result.link.budget.SINR_dB,
        "throughput": result.link.throughput.throughput_bit_s,
    }


def test_without_a_link_only_counts_are_kept() -> None:
    counted = simulate(without_link(SPARSE_DELTA))
    assert counted.service is None and counted.link is None
    stored = simulate(without_link(SPARSE_DELTA), store_service=True)
    assert stored.service.num_visible.shape == (len(stored.users), len(stored.times_s)) == (6, 60)
    assert counted.summary == stored.summary
    assert set(counted.summary) == {
        "worst_coverage_pct",
        "mean_coverage_pct",
        "min_visible_satellites",
        "mean_visible_satellites",
        "max_num_gaps",
        "longest_gap_s",
    }


MEASURE_MEMORY = """
from dataclasses import replace
from pathlib import Path
from walkersim.config import load_preset
from walkersim.simulate import simulate

def peak_memory_MB():
    line = next(line for line in Path("/proc/self/status").read_text().splitlines() if "VmHWM" in line)
    return int(line.split()[1]) / 1024

small = replace(load_preset("default_walker_delta"), link=None)
large = replace(small, duration_s=2145 * 60.0, users=replace(small.users, num_ues=2146))
simulate(small)
before_MB = peak_memory_MB()
result = simulate(large)
assert (len(result.users), len(result.times_s)) == (2146, 2146)
print(peak_memory_MB() - before_MB)
"""


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="reads the peak memory from /proc")
def test_a_coverage_run_does_not_store_a_matrix_of_users_and_times() -> None:
    """One byte for each of the 2146 users at 2146 times would already be 4.4 MB. Measured: 0.3 MB."""
    run = subprocess.run([sys.executable, "-c", MEASURE_MEMORY], capture_output=True, text=True, check=True)
    assert float(run.stdout) < 4


def test_users_without_a_satellite_count_with_no_throughput() -> None:
    result = simulate(SPARSE_DELTA)
    has_link = result.service.serving_satellite != NO_SATELLITE
    assert 0 < has_link.mean() < 1

    throughput_bit_s = result.link.throughput.throughput_bit_s
    assert (throughput_bit_s[~has_link] == 0).all()
    served_mean_bit_s = throughput_bit_s[has_link].mean()
    assert result.summary["mean_throughput_bit_s"] == pytest.approx(served_mean_bit_s * has_link.mean())
    assert result.summary["mean_SNR_dB"] == pytest.approx(result.link.budget.SNR_dB[has_link].mean())


def test_a_run_without_any_service_has_a_summary() -> None:
    nowhere_visible = simulate(replace(SPARSE_DELTA, min_elevation_deg=89.0)).summary
    assert nowhere_visible["worst_coverage_pct"] == 0
    assert nowhere_visible["mean_throughput_bit_s"] == 0
    assert np.isnan(nowhere_visible["mean_SINR_dB"])


def test_summary_takes_the_worst_and_the_mean_over_users() -> None:
    coverage = Coverage(
        coverage_probability_pct=np.array([100.0, 50.0]),
        min_visible_satellites=np.array([1, 0]),
        mean_visible_satellites=np.array([3.0, 1.0]),
        num_uncovered_steps=np.array([0, 5]),
        num_gaps=np.array([0, 2]),
        longest_gap_steps=np.array([0, 3]),
    )
    result = SimulationResult(None, np.arange(10) * 60.0, coverage, None, None, {}, 1)
    assert result.summary == {
        "worst_coverage_pct": 50.0,
        "mean_coverage_pct": 75.0,
        "min_visible_satellites": 0,
        "mean_visible_satellites": 2.0,
        "max_num_gaps": 2,
        "longest_gap_s": 180.0,
    }


@pytest.mark.parametrize("num_threads", [1, 2, 4])
def test_the_number_of_threads_changes_nothing(num_threads: int) -> None:
    expected = arrays_of(simulate(DELTA))
    result = simulate(DELTA, num_threads=num_threads)
    assert result.num_threads == num_threads
    for name, values in arrays_of(result).items():
        np.testing.assert_array_equal(values, expected[name], err_msg=name)


def test_own_link_setup_replaces_the_one_from_the_configuration() -> None:
    setup = link_setup(DELTA.link, DELTA.constellation.orbit_height_m, DELTA.min_elevation_deg)
    usual = simulate(DELTA)
    same = simulate(DELTA, link_setup=setup)
    assert usual.link.setup_is_from_config and not same.link.setup_is_from_config
    np.testing.assert_array_equal(same.link.budget.SNR_dB, usual.link.budget.SNR_dB)

    louder_beams = replace(setup.beam_grid, EIRP_density_dBm_Hz=setup.beam_grid.EIRP_density_dBm_Hz + 10)
    louder = simulate(DELTA, link_setup=replace(setup, beam_grid=louder_beams))
    np.testing.assert_allclose(louder.link.budget.SNR_dB, usual.link.budget.SNR_dB + 10)

    with pytest.raises(ValueError, match="needs a configuration with a link"):
        simulate(without_link(DELTA), link_setup=setup)


def test_stop_time_is_a_step_only_on_the_grid_or_when_asked_for() -> None:
    config = without_link(replace(DELTA, duration_s=179.0))
    assert simulate(config).times_s.tolist() == [0, 60, 120]
    assert simulate(replace(config, include_stop_time=True)).times_s.tolist() == [0, 60, 120, 179]
    assert simulate(replace(config, duration_s=180.0)).times_s.tolist() == [0, 60, 120, 180]


def nodes_rad(config: SimulationConfig) -> list[float]:
    return [orbit.ascending_node_rad for orbit in orbits_from_config(config)]


def test_seam_of_a_northern_star_closes_at_the_southern_limit_unless_given() -> None:
    def with_seam(latitude_deg: float) -> SimulationConfig:
        return replace(STAR, constellation=replace(STAR.constellation, seam_latitude_deg=latitude_deg))

    assert nodes_rad(STAR) == nodes_rad(with_seam(STAR.latitude_range_deg[0]))
    assert nodes_rad(STAR) != nodes_rad(with_seam(0.0))


@pytest.mark.parametrize(
    ("latitude_range_deg", "seam_latitude_deg"),
    [((-80.0, -54.0), 54.0), ((-60.0, 80.0), 0.0), ((-30.0, 0.0), 0.0)],
)
def test_seam_of_a_star_closes_at_the_latitude_nearest_the_equator(
    latitude_range_deg: tuple[float, float], seam_latitude_deg: float
) -> None:
    given = replace(STAR, constellation=replace(STAR.constellation, seam_latitude_deg=seam_latitude_deg))
    assert nodes_rad(replace(STAR, latitude_range_deg=latitude_range_deg)) == nodes_rad(given)


def test_a_known_seam_ratio_replaces_the_designed_one() -> None:
    """Iridium: 6 planes, 31.6 degrees apart, and 22 at the seam."""
    iridium = replace(
        STAR.constellation, inclination_deg=86.4, num_planes=6, sats_per_plane=11, seam_ratio=22 / 31.6
    )
    nodes_deg = np.degrees(nodes_rad(replace(STAR, constellation=iridium)))[::11]
    np.testing.assert_allclose(nodes_deg, 31.6 * np.arange(6), atol=0.01)
    with pytest.raises(ValueError, match="seam_latitude_deg is 0.0, expected none"):
        replace(iridium, seam_latitude_deg=0.0)


def test_sgp4_runs_and_refuses_the_frame_it_does_not_have() -> None:
    sgp4 = without_link(replace(DELTA, propagator="sgp4"))
    assert type(propagator_from_config(sgp4)).__name__ == "Sgp4Cpu"
    assert simulate(sgp4).summary["mean_visible_satellites"] > 1
    with pytest.raises(
        ValueError, match="'sgp4' has its own Earth frame and cannot use earth_frame 'sidereal_rotation'"
    ):
        simulate(replace(sgp4, earth_frame="sidereal_rotation"))


def test_random_users_follow_the_seed() -> None:
    def users_with_seed(seed: int):
        users = UserConfig(kind="random", longitude_range_deg=(-60, 30), num_ues=20, seed=seed)
        return users_from_config(replace(DELTA, users=users))

    np.testing.assert_array_equal(users_with_seed(1).latitude_deg, users_with_seed(1).latitude_deg)
    assert (users_with_seed(1).latitude_deg != users_with_seed(2).latitude_deg).all()


@pytest.mark.parametrize("kind", ["equal_area", "random"])
def test_nobody_stands_in_an_excluded_box(kind: str) -> None:
    box = ExcludedBox(latitude_range_deg=(50, 75), longitude_range_deg=(-180, -40))
    everyone = UserConfig(kind=kind, longitude_range_deg=(-60, 30), num_ues=200)
    kept = users_from_config(replace(DELTA, users=replace(everyone, excluded_boxes=(box,))))
    is_inside = (kept.latitude_deg < 75) & (kept.longitude_deg < -40)
    assert 100 < len(kept) < 200 and not is_inside.any()


def test_atmosphere_from_a_P618_table() -> None:
    ka = replace(load_config(REPOSITORY_ROOT / "configs/walker_star_ka_12h.toml"), duration_s=3599.0)
    result = simulate(replace(ka, link=replace(ka.link, use_P618=True)))
    named_file = str(REPOSITORY_ROOT / "data/p618/arctic_20.0GHz.h5")
    named = simulate(replace(ka, link=replace(ka.link, use_P618=True, P618_table_file=named_file)))
    np.testing.assert_array_equal(result.link.atmospheric_loss_dB, named.link.atmospheric_loss_dB)
    assert 0 < result.link.atmospheric_loss_dB.min() < result.link.atmospheric_loss_dB.max()
    # path loss + atmospheric loss + steering loss
    budget = result.link.budget
    np.testing.assert_allclose(
        budget.total_loss_dB - budget.path_loss_dB - budget.rx_steering_loss_dB,
        result.link.atmospheric_loss_dB,
        atol=1e-9,
    )


def test_a_frequency_without_a_P618_table_is_an_error() -> None:
    with pytest.raises(LookupError, match="no P.618 table for 12 GHz"):
        simulate(replace(DELTA, link=replace(DELTA.link, use_P618=True)))
