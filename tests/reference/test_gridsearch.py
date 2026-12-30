"""The three stages of the grid search against MATLAB, candidate by candidate at 1000 km."""

from dataclasses import replace
from datetime import UTC, datetime

import numpy as np
import pytest

from tests.reference import matlab_inputs
from walkersim.config.presets import load_preset
from walkersim.config.synthesis import EvenlySpaced, SynthesisConfig
from walkersim.coverage import time_grid
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.stages import stages_of

LADDER_CONFIGS = {
    "delta": replace(
        load_preset("regional_delta"),
        num_planes_range=(4, 5),
        sats_per_plane_range=(12, 15),
        inclination_deg=EvenlySpaced(first=70, last=80, count=6),
    ),
    "star": replace(load_preset("star"), num_planes_range=(4, 6), sats_per_plane_range=(11, 15)),
}


def ladder_config(kind: str, start_time_posix: float) -> SynthesisConfig:
    """Return the exported search: every candidate is evaluated, and all start at the same time."""
    return replace(
        LADDER_CONFIGS[kind],
        start_time_utc=datetime.fromtimestamp(start_time_posix, UTC),
        start_time_window_s=0,
        target_num_candidates=1000,
    )


@pytest.mark.parametrize("kind", ["delta", "star"])
def test_candidates_are_in_matlabs_order(matlab_reference, kind: str) -> None:
    ladder = matlab_reference("gridsearch_ladder")
    grid = candidate_grid(ladder_config(kind, ladder.start_time_posix))
    assert ladder.columns == "Num_planes, Sats_per_plane, Inclination, Phasing, Total_sats"
    columns = ("num_planes", "sats_per_plane", "inclination_deg", "phasing", "num_sats")
    np.testing.assert_array_equal(
        np.column_stack([grid[name] for name in columns]), getattr(ladder, kind).grid
    )


@pytest.mark.parametrize("kind", ["delta", "star"])
def test_every_stage_gives_matlabs_coverage(matlab_reference, monkeypatch, kind: str) -> None:
    monkeypatch.setattr("walkersim.synthesis.stages.equal_area_users", matlab_inputs.equal_area_users)
    monkeypatch.setattr("walkersim.synthesis.stages.walker_star_orbits", matlab_inputs.walker_star_orbits)
    ladder = matlab_reference("gridsearch_ladder")
    exported = getattr(ladder, kind)
    config = ladder_config(kind, ladder.start_time_posix)

    # MATLAB's first stage used its own simple propagator, which has no time step at the stop time.
    first, second, third = stages_of(config)
    stages = (replace(first, earth_frame="sidereal_rotation", include_stop_time=False), second, third)
    result = gridsearch(config, exported.orbit_height_km * 1000, stages)

    # NaN where a stage was not run, so equal NaNs mean the same candidates passed the stage before.
    expected_pct = np.column_stack(
        [exported.coverage_stage1, exported.coverage_stage2, exported.coverage_stage3]
    )
    np.testing.assert_array_equal(np.isnan(result.coverage_pct), np.isnan(expected_pct))
    for column, stage in enumerate(stages):
        num_time_steps = len(time_grid(stage.duration_s, config.sample_time_s, stage.include_stop_time))
        one_sample_pct = 100 / num_time_steps  # 5.9, 0.36 and 0.047 percent
        difference_pct = np.abs(result.coverage_pct[:, column] - expected_pct[:, column])
        assert np.nanmax(difference_pct) <= one_sample_pct * (1 + 1e-9)
        np.testing.assert_array_equal(result.passed[:, column], stage.passes(expected_pct[:, column]))
