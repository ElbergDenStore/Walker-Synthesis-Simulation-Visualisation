"""The simulation loop: the same result however the work is cut, and the summary numbers."""

import subprocess
import sys
from datetime import UTC, datetime

import numpy as np
import pytest

from walkersim import _core
from walkersim.coverage import (
    NO_SATELLITE,
    CoverageGap,
    find_first_gap,
    simulate_coverage,
    simulate_service,
    time_grid,
)
from walkersim.propagation import KeplerCpu, kepler_propagator, walker_delta_orbits
from walkersim.reference.visibility import first_gap, service_history
from walkersim.users import equal_area_users

EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)
USERS = equal_area_users((-60, 83), (-70, 33), 57)
TIMES_s = time_grid(duration_s=6 * 3600, sample_time_s=60)
MIN_ELEVATION_deg = 20.0


@pytest.fixture(scope="module")
def propagator() -> KeplerCpu:
    return kepler_propagator(walker_delta_orbits(1000e3, 75.0, 4, 13, 2), EPOCH)


@pytest.mark.parametrize("num_threads", [1, 2, 4])
@pytest.mark.parametrize("time_steps_per_block", [1, 50, 256, 10_000])
@pytest.mark.parametrize("simulate", [_core.simulate_coverage, _core.simulate_service])
def test_threads_and_blocks_do_not_change_a_bit(
    propagator: KeplerCpu, simulate, num_threads: int, time_steps_per_block: int
) -> None:
    problem = (propagator, USERS.latitude_deg, USERS.longitude_deg, TIMES_s, MIN_ELEVATION_deg)
    expected = simulate(*problem, num_threads=1, time_steps_per_block=len(TIMES_s))
    computed = simulate(*problem, num_threads=num_threads, time_steps_per_block=time_steps_per_block)
    for name, values in expected.items():
        np.testing.assert_array_equal(computed[name], values, err_msg=name)


def test_loop_equals_the_twin_on_the_same_positions(propagator: KeplerCpu) -> None:
    service = simulate_service(
        propagator, USERS.latitude_deg, USERS.longitude_deg, TIMES_s, MIN_ELEVATION_deg
    )
    twin = service_history(
        propagator.positions_ecef(TIMES_s), USERS.latitude_deg, USERS.longitude_deg, MIN_ELEVATION_deg
    )
    # Whole numbers are equal because rounding (nanometres) decides nothing here: no satellite is within
    # 0.0006 degrees of the limit, and no user has two nearest satellites less than 150 m apart in range.
    np.testing.assert_array_equal(service.num_visible, twin.num_visible)
    np.testing.assert_array_equal(service.serving_satellite, twin.serving_satellite)
    np.testing.assert_allclose(service.slant_range_m, twin.slant_range_m, rtol=1e-12)
    assert (
        0 < (service.serving_satellite == NO_SATELLITE).mean() < 1
    )  # cells with and without service are compared


def test_counting_gives_the_summary_of_the_full_result(propagator: KeplerCpu) -> None:
    problem = (propagator, USERS.latitude_deg, USERS.longitude_deg, TIMES_s, MIN_ELEVATION_deg)
    counted = simulate_coverage(*problem)
    service = simulate_service(*problem)
    summarised = service.coverage()
    np.testing.assert_array_equal(counted.coverage_probability_pct, summarised.coverage_probability_pct)
    np.testing.assert_array_equal(counted.min_visible_satellites, summarised.min_visible_satellites)
    np.testing.assert_array_equal(counted.mean_visible_satellites, summarised.mean_visible_satellites)
    np.testing.assert_array_equal(counted.num_uncovered_steps, summarised.num_uncovered_steps)
    np.testing.assert_array_equal(counted.num_gaps, summarised.num_gaps)
    np.testing.assert_array_equal(counted.longest_gap_steps, summarised.longest_gap_steps)

    share_covered = (service.num_visible > 0).mean(axis=1)
    np.testing.assert_allclose(counted.coverage_probability_pct, 100 * share_covered)
    np.testing.assert_allclose(counted.mean_visible_satellites, service.num_visible.mean(axis=1))
    assert counted.worst_coverage_pct == counted.coverage_probability_pct.min()


# In the north, a user of the constellation above loses its satellites only now and then.
NORTHERN_USERS = equal_area_users((54, 84), (-180, 180), 700)


@pytest.mark.parametrize("first_step", [0, 20, 31, 100, 333])
def test_the_first_gap_is_that_of_the_twin_for_any_threads_and_blocks(
    propagator: KeplerCpu, first_step: int
) -> None:
    times_s = TIMES_s[first_step:]
    problem = (propagator, NORTHERN_USERS.latitude_deg, NORTHERN_USERS.longitude_deg, times_s, 19.5)
    twin = first_gap(propagator.positions_ecef(times_s), *problem[1:3], 19.5)
    computed = find_first_gap(*problem)
    assert (computed.time_step, computed.ue) == (twin.time_step, twin.ue)
    assert computed.best_elevation_deg == pytest.approx(twin.best_elevation_deg, abs=1e-9)
    for num_threads in (1, 2, 4):
        for time_steps_per_block in (1, 7, 256):
            again = _core.find_first_gap(*problem, num_threads, time_steps_per_block)
            assert CoverageGap(*again) == computed


def test_the_first_gap_is_not_always_at_the_first_time_step(propagator: KeplerCpu) -> None:
    """Otherwise the test above would not compare the search through time."""
    problem = (propagator, NORTHERN_USERS.latitude_deg, NORTHERN_USERS.longitude_deg)
    first_steps = {find_first_gap(*problem, TIMES_s[start:], 19.5).time_step for start in range(0, 340, 5)}
    assert len(first_steps) > 3


def test_there_is_a_gap_exactly_if_the_coverage_is_below_100_percent(propagator: KeplerCpu) -> None:
    users = (NORTHERN_USERS.latitude_deg, NORTHERN_USERS.longitude_deg)
    has_gap = []
    for min_elevation_deg in np.arange(10, 25, 0.5):
        coverage = simulate_coverage(propagator, *users, TIMES_s, min_elevation_deg)
        gap = find_first_gap(propagator, *users, TIMES_s, min_elevation_deg)
        assert (gap is not None) == (coverage.worst_coverage_pct < 100)
        assert gap is None or gap.best_elevation_deg < min_elevation_deg
        has_gap.append(gap is not None)
    assert 0 < sum(has_gap) < len(has_gap)


def test_gaps_are_counted_across_blocks(propagator: KeplerCpu) -> None:
    problem = (propagator, USERS.latitude_deg, USERS.longitude_deg, TIMES_s, MIN_ELEVATION_deg)
    is_uncovered = simulate_service(*problem).num_visible == 0
    counted = simulate_coverage(*problem)
    for ue, row in enumerate(is_uncovered):
        gap_lengths = [len(run) for run in "".join("x" if gap else " " for gap in row).split()]
        assert counted.num_gaps[ue] == len(gap_lengths)
        assert counted.longest_gap_steps[ue] == max(gap_lengths, default=0)
        assert counted.num_uncovered_steps[ue] == sum(gap_lengths)
    assert counted.num_gaps.max() > 1


MEASURE_MEMORY = """
import numpy as np
from datetime import UTC, datetime
from pathlib import Path
from walkersim.coverage import simulate_coverage
from walkersim.propagation import kepler_propagator, walker_delta_orbits

def peak_memory_MB():
    line = next(line for line in Path("/proc/self/status").read_text().splitlines() if "VmHWM" in line)
    return int(line.split()[1]) / 1024

propagator = kepler_propagator(walker_delta_orbits(1000e3, 75.0, 1, 1, 0), datetime(2025, 6, 1, tzinfo=UTC))
latitude_deg, times_s = np.linspace(-80, 80, 1000), np.arange(50_000) * 60.0
before_MB = peak_memory_MB()
simulate_coverage(propagator, latitude_deg, latitude_deg, times_s, 20.0, num_threads=4)
print(peak_memory_MB() - before_MB)
"""


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="reads the peak memory from /proc")
def test_counting_does_not_store_a_matrix_of_users_and_times() -> None:
    """One byte for each of the 1000 users at 50 000 times would already be 50 MB."""
    run = subprocess.run([sys.executable, "-c", MEASURE_MEMORY], capture_output=True, text=True, check=True)
    assert float(run.stdout) < 25


@pytest.mark.parametrize(
    ("duration_s", "sample_time_s", "expected"),
    [
        (180, 60, [0, 60, 120, 180]),
        (179, 60, [0, 60, 120]),
        (0, 60, [0]),
        (0.3, 0.1, [0, 0.1, 0.2, 0.3]),
    ],
)
def test_time_grid_ends_at_or_before_the_duration(
    duration_s: float, sample_time_s: float, expected: list[float]
) -> None:
    np.testing.assert_allclose(time_grid(duration_s, sample_time_s), expected)


def test_time_grid_can_add_the_stop_time_like_the_toolbox() -> None:
    np.testing.assert_array_equal(time_grid(179, 60, include_stop_time=True), [0, 60, 120, 179])
    np.testing.assert_array_equal(time_grid(180, 60, include_stop_time=True), [0, 60, 120, 180])


def test_wrong_input_is_refused(propagator: KeplerCpu) -> None:
    with pytest.raises(ValueError, match="at least one user"):
        simulate_coverage(propagator, np.array([]), np.array([]), TIMES_s, MIN_ELEVATION_deg)
    with pytest.raises(ValueError, match="same length"):
        simulate_coverage(propagator, np.zeros(3), np.zeros(4), TIMES_s, MIN_ELEVATION_deg)
