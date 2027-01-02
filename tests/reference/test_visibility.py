"""Visible satellites, coverage and serving satellite against MATLAB's Constellation_simulator.

MATLAB held positions in single precision, so its results are only as good as a position error of about 1 m.
"""

from datetime import UTC, datetime
from types import SimpleNamespace

import numpy as np
import pytest

from tests.reference import matlab_inputs
from tests.reference.matlab_inputs import create_propagator, walker_star_orbits
from walkersim import _core
from walkersim.coverage import Coverage, ServiceHistory, simulate_coverage, simulate_service, time_grid
from walkersim.propagation import walker_delta_orbits
from walkersim.reference.visibility import look_angles, service_history

# Tolerance table of PLAN.md
LIMIT_MARGIN_deg = 0.001
LARGEST_SHARE_OF_DIFFERENT_CELLS = 1e-5

# Single precision holds coordinates of 7e6 m in steps of 0.5 m. The satellite's and the user's three
# coordinates are each rounded by up to half a step.
SINGLE_PRECISION_POSITION_ERROR_m = 1.0

EARTH_FRAME_OF_BACKEND = {"fast": "equator_of_date", "toolbox": "iau_2006"}
"""For the fast backend with the angle and rate of MATLAB's code (`create_propagator` in matlab_inputs.py)."""
BACKENDS = list(EARTH_FRAME_OF_BACKEND)


def propagator_of(matlab_config: SimpleNamespace, backend: str) -> _core.Propagator:
    size = (
        matlab_config.Orbit_height,
        matlab_config.Inclination,
        int(matlab_config.Num_planes),
        int(matlab_config.Sats_per_plane),
    )
    if matlab_config.WalkerStar:
        # Without a region, the simulator closes the seam at the equator.
        min_latitude_deg = min(getattr(matlab_config, "Lat_range_deg", [0.0]))
        orbits = walker_star_orbits(*size, min_latitude_deg, matlab_config.Min_elevation_UE)
    else:
        orbits = walker_delta_orbits(*size, int(matlab_config.Phasing))
    epoch = datetime.fromtimestamp(matlab_config.StartTime, UTC)
    return create_propagator("kepler", orbits, epoch, EARTH_FRAME_OF_BACKEND[backend])


def problem_of(matlab_config: SimpleNamespace, backend: str) -> tuple:
    """Return the arguments that `simulate_coverage` and `simulate_service` share."""
    users = matlab_config.Flat_UE_array
    duration_s = matlab_config.StopTime - matlab_config.StartTime
    grid = matlab_inputs.time_grid if backend == "toolbox" else time_grid
    times_s = grid(duration_s, matlab_config.SampleTime)
    propagator = propagator_of(matlab_config, backend)
    return propagator, users.Lats, users.Lons, times_s, matlab_config.Min_elevation_UE


def twin_num_visible(problem: tuple) -> np.ndarray:
    """Return `[ue, time]` from the twin, a hundred time steps at a time to save memory."""
    propagator, latitude_deg, longitude_deg, times_s, min_elevation_deg = problem
    blocks = [
        service_history(
            propagator.positions_ecef(times_s[first : first + 100]),
            latitude_deg,
            longitude_deg,
            min_elevation_deg,
        ).num_visible
        for first in range(0, len(times_s), 100)
    ]
    return np.concatenate(blocks, axis=1)


def distance_to_limit_deg(problem: tuple, ue: int, time: int) -> float:
    """Return how close any satellite is to the elevation limit in one cell."""
    propagator, latitude_deg, longitude_deg, times_s, min_elevation_deg = problem
    satellites_m = propagator.positions_ecef(times_s[[time]])
    elevation_deg, _, _ = look_angles(satellites_m, latitude_deg[[ue]], longitude_deg[[ue]])
    return np.abs(elevation_deg - min_elevation_deg).min()


@pytest.mark.parametrize("implementation", ["numpy twin", "C++ kernel"])
@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("duration", ["3h", "24h"])
@pytest.mark.parametrize("design", ["star", "delta"])
def test_visible_satellites_match(matlab_reference, design, duration, backend, implementation) -> None:
    exported = getattr(matlab_reference("simulator_geometry"), f"{design}_{duration}_{backend}")
    problem = problem_of(exported.Cfg, backend)
    if implementation == "numpy twin":
        num_visible = twin_num_visible(problem)
    else:
        num_visible = simulate_service(*problem).num_visible

    assert num_visible.shape == exported.Num_visible.shape
    different_cells = np.argwhere(num_visible != exported.Num_visible)
    distances_deg = [distance_to_limit_deg(problem, ue, time) for ue, time in different_cells]
    assert all(distance < LIMIT_MARGIN_deg for distance in distances_deg), distances_deg
    assert len(different_cells) <= LARGEST_SHARE_OF_DIFFERENT_CELLS * num_visible.size


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("duration", ["3h", "24h"])
@pytest.mark.parametrize("design", ["star", "delta"])
def test_coverage_summary_is_matlabs_formula(matlab_reference, design, duration, backend) -> None:
    """The formulas, on MATLAB's own counts; then the counts-only path, which may differ in a few cells."""
    exported = getattr(matlab_reference("simulator_geometry"), f"{design}_{duration}_{backend}")
    only_counts = ServiceHistory(exported.Num_visible, *[np.empty(0)] * 4)
    assert_same_coverage(only_counts.coverage(), exported, num_different_cells=0)

    problem = problem_of(exported.Cfg, backend)
    num_different_cells = np.count_nonzero(simulate_service(*problem).num_visible != exported.Num_visible)
    assert_same_coverage(simulate_coverage(*problem), exported, num_different_cells)


def assert_same_coverage(coverage: Coverage, exported: SimpleNamespace, num_different_cells: int) -> None:
    """Compare the summaries, allowing what `num_different_cells` cells with one satellite more or less do."""
    one_cell = 1 / exported.Num_visible.shape[1]
    tolerance = num_different_cells * one_cell + 1e-12
    assert np.abs(coverage.coverage_probability_pct - exported.prob_coverage).max() <= 100 * tolerance
    assert abs(coverage.worst_coverage_pct - exported.worst_coverage_percent) <= 100 * tolerance
    assert np.abs(coverage.mean_visible_satellites - exported.meanNumberSatellites).max() <= tolerance
    fewest_differ = coverage.min_visible_satellites != exported.minNumberSatellites
    assert np.count_nonzero(fewest_differ) <= num_different_cells


@pytest.mark.parametrize(
    ("run", "backend"),
    [
        ("example_star_fast", "fast"),
        ("example_star_toolbox", "toolbox"),
        ("default_walkerdelta_ku_fast", "fast"),
        ("default_walkerstar_ku_fast", "fast"),
    ],
)
def test_serving_satellite_and_its_direction_match(matlab_reference, run: str, backend: str) -> None:
    exported = getattr(matlab_reference("simulator_link"), run)
    problem = problem_of(exported.Cfg, backend)
    service = simulate_service(*problem)
    np.testing.assert_array_equal(service.num_visible, exported.Num_visible)

    # The nearest satellite is at the same distance even where two are equally near and MATLAB took the other.
    range_error_m = np.abs(service.slant_range_m - exported.Range)
    assert range_error_m.max() < SINGLE_PRECISION_POSITION_ERROR_m
    is_same_satellite = service.serving_satellite == exported.SatID - 1  # MATLAB counts from 1
    assert np.count_nonzero(~is_same_satellite) <= 1

    # The position error seen from the user, plus rounding in single precision. Near the zenith both turn
    # into larger angles.
    epsilon = np.finfo(np.float32).eps
    direction_error_rad = SINGLE_PRECISION_POSITION_ERROR_m / service.slant_range_m + 2 * epsilon
    tolerance_deg = np.rad2deg(direction_error_rad) / np.cos(np.deg2rad(service.elevation_deg))
    elevation_error_deg = np.abs(service.elevation_deg - exported.Elevation_deg)
    azimuth_error_deg = np.abs((service.azimuth_deg - exported.Azimuth_deg + 180) % 360 - 180)
    assert (elevation_error_deg < tolerance_deg)[is_same_satellite].all()
    assert (azimuth_error_deg < tolerance_deg + 360 * epsilon)[is_same_satellite].all()
