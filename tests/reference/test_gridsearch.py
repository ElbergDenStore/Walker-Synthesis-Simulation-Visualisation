"""The three stages of the grid search against MATLAB, candidate by candidate at 1000 km."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from tests.reference import matlab_inputs
from walkersim.config.presets import load_preset
from walkersim.config.synthesis import EvenlySpaced, SynthesisConfig
from walkersim.config.toml_files import load_config
from walkersim.coverage import time_grid
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.stages import Stage, _samples, stages_of
from walkersim.users import DISTRIBUTIONS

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
        verification="sampled",
        user_layout="equal_area",
        moment_layout="even",
        earth_frame="iau_2006",
        start_time_utc=datetime.fromtimestamp(start_time_posix, UTC),
        start_time_window_s=0,
        num_start_times=1,
        target_num_candidates=1000,
    )


def ladder_stages(config: SynthesisConfig) -> tuple[Stage, Stage, Stage]:
    """Return MATLAB's stages: a coverage threshold for each, and the first turns the Earth differently.

    MATLAB asks for more than 99.999 % in the last stage, not for at least that. With its 2147 time steps no
    coverage lies between the two.
    """
    first, second, third = stages_of(config)
    return (
        replace(first, min_coverage_pct=99, earth_frame="equator_of_date"),
        replace(second, min_coverage_pct=99.9),
        replace(third, min_coverage_pct=99.999),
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


def matlabs_time_grid(duration_s: float, sample_time_s: float) -> np.ndarray:
    """Return MATLAB's time steps of a stage. The last two end with the stop time, the first does not."""
    first_duration_s = load_preset("regional_delta").ultrafast.duration_s
    grid = time_grid if duration_s == first_duration_s else matlab_inputs.time_grid
    return grid(duration_s, sample_time_s)


@pytest.fixture
def matlabs_samples(monkeypatch):
    """Give the stages MATLAB's users and time steps. The search keeps both, so what it kept is dropped."""
    equal_area = replace(DISTRIBUTIONS["equal_area"], place=matlab_inputs.equal_area_users)
    monkeypatch.setitem(DISTRIBUTIONS, "equal_area", equal_area)
    monkeypatch.setattr("walkersim.synthesis.stages.time_grid", matlabs_time_grid)
    _samples.cache_clear()
    yield
    _samples.cache_clear()


@pytest.mark.usefixtures("matlabs_samples")
@pytest.mark.parametrize("kind", ["delta", "star"])
def test_every_stage_gives_matlabs_coverage(matlab_reference, monkeypatch, kind: str) -> None:
    monkeypatch.setattr(
        "walkersim.exact_coverage.exact_check.walker_star_orbits", matlab_inputs.walker_star_orbits
    )
    monkeypatch.setattr("walkersim.synthesis.stages.create_propagator", matlab_inputs.create_propagator)
    ladder = matlab_reference("gridsearch_ladder")
    exported = getattr(ladder, kind)
    config = ladder_config(kind, ladder.start_time_posix)

    stages = ladder_stages(config)
    result = gridsearch(config, exported.orbit_height_km * 1000, stages)

    # NaN where a stage was not run, so equal NaNs mean the same candidates passed the stage before.
    expected_pct = np.column_stack(
        [exported.coverage_stage1, exported.coverage_stage2, exported.coverage_stage3]
    )
    np.testing.assert_array_equal(np.isnan(result.coverage_pct), np.isnan(expected_pct))
    for column, stage in enumerate(stages):
        num_time_steps = len(matlabs_time_grid(stage.duration_s, config.sample_time_s))
        one_sample_pct = 100 / num_time_steps  # 5.9, 0.36 and 0.047 percent
        difference_pct = np.abs(result.coverage_pct[:, column] - expected_pct[:, column])
        assert np.nanmax(difference_pct) <= one_sample_pct * (1 + 1e-9)
        np.testing.assert_array_equal(
            result.passed[:, column], expected_pct[:, column] >= stage.min_coverage_pct
        )


def test_the_example_file_has_the_thresholds_of_matlab() -> None:
    config = load_config(Path(__file__).parents[2] / "configs/delta_sweep_coverage_threshold.toml")
    assert [stage.min_coverage_pct for stage in config.stages()] == [99, 99.9, 99.999]
    assert (config.verification, config.user_layout) == ("sampled", "equal_area")
    assert (config.moment_layout, config.num_start_times) == ("even", 1)
    assert config.earth_frame == "iau_2006"
    preset = load_preset("regional_delta")
    assert (
        replace(
            config,
            verification=preset.verification,
            user_layout=preset.user_layout,
            moment_layout=preset.moment_layout,
            closer_look=preset.closer_look,
            num_start_times=preset.num_start_times,
            earth_frame=preset.earth_frame,
            ultrafast=preset.ultrafast,
            fast=preset.fast,
            detailed=preset.detailed,
        )
        == preset
    )
